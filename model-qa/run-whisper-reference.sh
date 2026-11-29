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
  rm "$weights"
done
python3 model-qa/verify_reference.py reference-results | tee reference-results/summary.txt
