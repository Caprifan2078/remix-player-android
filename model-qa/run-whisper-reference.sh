#!/usr/bin/env bash
# Independent CPU upstream reference. Keep all existing Android accuracy gates intact.
set -euo pipefail
mkdir -p reference-results
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
git clone --depth 1 --branch v1.7.6 https://github.com/ggml-org/whisper.cpp.git "$work/whisper"
git -C "$work/whisper" rev-parse HEAD | tee reference-results/upstream-commit.txt
cmake -S "$work/whisper" -B "$work/build" -DCMAKE_BUILD_TYPE=Release -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=ON -DGGML_NATIVE=OFF
cmake --build "$work/build" --target whisper-cli --parallel 2
cli="$work/build/bin/whisper-cli"
espeak-ng -v ru -s 135 -w "$work/primary.wav" 'Музыка играет. Послушай песню сегодня. Это тест.'
espeak-ng -v ru -s 150 -p 42 -w "$work/holdout.wav" 'Утром за окном светит солнце. Мы идём гулять в парк.'
for fixture in primary holdout; do
  ffmpeg -nostdin -v error -i "$work/$fixture.wav" -ac 1 -ar 16000 -c:a pcm_s16le "$work/$fixture-16k.wav"
  sha256sum "$work/$fixture-16k.wav" >> reference-results/fixtures.sha256
done
python3 model-qa/war_peace_bench.py selftest
python3 model-qa/war_peace_bench.py prepare "$work" reference-results/war-peace
for id in tiny base-q5_1 base small-q5_1; do
  case "$id" in
    tiny) revision=main; size=77691713; sha=be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21;;
    base-q5_1) revision=f281eb45af861ab5e5297d23694b7d46e090c02c; size=59707625; sha=422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898;;
    base) revision=main; size=147951465; sha=60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe;;
    small-q5_1) revision=c521a4b02f422512d734391fdf08bb08c0862f68; size=190085487; sha=ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb;;
  esac
  weights="$work/ggml-$id.bin"
  curl --fail --location --retry 2 --max-time 300 --proto '=https' --proto-redir '=https' --max-filesize "$size" -o "$weights" "https://huggingface.co/ggerganov/whisper.cpp/resolve/$revision/ggml-$id.bin"
  test "$(stat -c %s "$weights")" = "$size"
  printf '%s  %s\n' "$sha" "$weights" | sha256sum -c -
  for fixture in primary holdout; do
    for mode in upstream fixed; do
      flags=()
      if [[ "$mode" == fixed ]]; then flags=(-nf); fi
      out="reference-results/$id-$fixture-$mode"
      timeout 300 "$cli" -m "$weights" -f "$work/$fixture-16k.wav" -l ru -t 4 -ng -otxt -of "$out" "${flags[@]}" > "$out.log" 2>&1
      test -s "$out.txt"
    done
  done
  # QA47: bounded factorial diagnostic for the two failing models. No transcript is passed to the decoder.
  # Development phrases select a single profile; two untouched phrases validate it.
  if [[ "$id" == tiny || "$id" == base-q5_1 ]]; then
    mkdir -p "reference-results/recovery/$id"
    espeak-ng -v ru -s 120 -p 55 -w "$work/validation-a.wav" 'Вечером друзья встретились возле дома и долго разговаривали.'
    espeak-ng -v ru -s 165 -p 38 -w "$work/validation-b.wav" 'На станции объявили прибытие поезда с большим опозданием.'
    for fixture in primary holdout validation-a validation-b; do
      for filter in plain speech tempo; do
        case "$filter" in
          plain) af=anull;;
          speech) af=highpass=f=90,lowpass=f=7200,loudnorm=I=-20:TP=-2:LRA=11;;
          tempo) af=atempo=0.88;;
        esac
        ffmpeg -nostdin -y -v error -i "$work/$fixture.wav" -af "$af" -ac 1 -ar 16000 -c:a pcm_s16le "$work/$fixture-$filter.wav"
        for beam in 1 5; do
          out="reference-results/recovery/$id/$fixture-$filter-b$beam"
          timeout 180 "$cli" -m "$weights" -f "$work/$fixture-$filter.wav" -l ru -t 4 -ng -nf -bs "$beam" -otxt -of "$out" > "$out.log" 2>&1 || { printf 'decode failure: %s\n' "$out" >&2; continue; }
        done
      done
    done
  fi
  # Keep the existing short-fixture diagnostics and acceptance gates intact.
  python3 model-qa/war_peace_bench.py decode "$cli" "$weights" "$id" "$work" reference-results/war-peace
  rm "$weights"
done
python3 model-qa/verify_reference.py reference-results | tee reference-results/summary.txt

# Score all profiles; holdouts never select the winner. Missing/empty decode is a failure, not a free pass.
python3 - <<'PY' | tee reference-results/recovery-summary.txt
import sys,pathlib,re,json
sys.path.insert(0,"model-qa")
from verify_benchmark import distance
refs={
 "primary":"музыка играет послушай песню сегодня это тест",
 "holdout":"утром за окном светит солнце мы идём гулять в парк",
 "validation-a":"вечером друзья встретились возле дома и долго разговаривали",
 "validation-b":"на станции объявили прибытие поезда с большим опозданием",
}
root=pathlib.Path("reference-results/recovery")
for model in ("tiny","base-q5_1"):
 rows=[]
 for filt in ("plain","speech","tempo"):
  for beam in (1,5):
   profile=f"{filt}-b{beam}"
   scores={}
   for name,ref in refs.items():
    p=root/model/f"{name}-{profile}.txt"
    words=re.findall(r"[^\W\d_]+",p.read_text(encoding="utf-8").lower(),re.UNICODE) if p.is_file() else []
    scores[name]=distance(ref.split(),words) if words else None
   rows.append({"profile":profile,"edits":scores})
 eligible=[x for x in rows if all(x["edits"][k] is not None for k in ("primary","holdout"))]
 winner=min(eligible,key=lambda x:(x["edits"]["primary"]+x["edits"]["holdout"],x["profile"])) if eligible else None
 baseline=next(x for x in rows if x["profile"]=="plain-b1")
 independent=("validation-a","validation-b")
 validated=bool(winner and all(winner["edits"][k] is not None and baseline["edits"][k] is not None and winner["edits"][k]<=baseline["edits"][k] for k in independent) and sum(winner["edits"][k] for k in independent)<sum(baseline["edits"][k] for k in independent))
 report={"model":model,"profiles":rows,"selected_on_development_only":winner,"independent_improvement":validated,"production_changed":False}
 print(json.dumps(report,ensure_ascii=False))
 (root/model/"summary.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
PY

# QA153: literary-only extension, without changing short-fixture gates.
# Each additional model is already pinned in the Android catalogue.
for id in small medium-q5_0 large-v3-turbo-q5_0 large-v3-q5_0; do
  case "$id" in
    small) revision=main; size=487601967; sha=1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b;;
    medium-q5_0) revision=0b364b566045a405be7225ee1e415a073e04da77; size=539212467; sha=19fea4b380c3a618ec4723c3eef2eb785ffba0d0538cf43f8f235e7b3b34220f;;
    large-v3-turbo-q5_0) revision=0b364b566045a405be7225ee1e415a073e04da77; size=574041195; sha=394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2;;
    large-v3-q5_0) revision=fb5ed9369c26eaf08392504d8446da431e0fffb9; size=1081140203; sha=d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1;;
  esac
  weights="$work/ggml-$id.bin"
  curl --fail --location --retry 2 --max-time 300 --proto '=https' --proto-redir '=https' --max-filesize "$size" -o "$weights" "https://huggingface.co/ggerganov/whisper.cpp/resolve/$revision/ggml-$id.bin"
  test "$(stat -c %s "$weights")" = "$size"
  printf '%s  %s\n' "$sha" "$weights" | sha256sum -c -
  python3 model-qa/war_peace_bench.py decode "$cli" "$weights" "$id" "$work" reference-results/war-peace
  rm "$weights"
done
