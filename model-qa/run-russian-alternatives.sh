#!/usr/bin/env bash
# Independent offline CPU diagnostic; not an Android or singing quality gate.
set -euo pipefail
export OMP_NUM_THREADS=2
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/model" "$work/plain" "$work/fast" "$work/noise" asr-alternatives
base="https://huggingface.co/csukuangfj/sherpa-onnx-nemo-transducer-giga-am-v3-russian-2025-12-16/resolve/0424d62637b37d8b7b1eb0f75a04d78dec55fdcc"
cat > "$work/pins.json" <<'JSON'
{
  "encoder.int8.onnx": "0ec54e5f130a91c0f228d21795ede10b31c992a1f73e45dcd827e843a71a9b50",
  "decoder.onnx": "5d1cfef155d8e07f213bd2f3229b5f6c5c29355c7fa5c1b9eb62cb1925725254",
  "joiner.onnx": "fd1d02f45c2ad3d6b67cc149811ad794ab4b020ed49a0a9e2790a8619d1cddd8",
  "tokens.txt": "17cc514451bcceac9c280068c71502f8448f99e9fb1456b8d0761651fd0392f2"
}
JSON
# Weight hashes are from publisher LFS pointers. Token pin is reconstructed
# from the published 196-byte token table; fail closed if bytes differ.
for file in encoder.int8.onnx decoder.onnx joiner.onnx tokens.txt LICENSE; do
  curl --fail --location --retry 2 --max-time 300 --proto '=https' --proto-redir '=https' --max-filesize 240000000 -o "$work/model/$file" "$base/$file"
done
cp "$work/model/LICENSE" asr-alternatives/model-LICENSE.txt
cp "$work/pins.json" asr-alternatives/model-pins.json
python3 - "$work" <<'PY'
import json, pathlib, hashlib, subprocess, sys
w=pathlib.Path(sys.argv[1])
pins=json.loads((w/"pins.json").read_text())
for name,sha in pins.items():
    p=w/"model"/name
    if hashlib.file_digest(p.open("rb"),"sha256").hexdigest()!=sha:
        raise SystemExit("Pin mismatch: "+name)
if "MIT License" not in (w/"model"/"LICENSE").read_text():
    raise SystemExit("Model license requires review")
cases=[
 ("qa-whisper-ru",135,50,"Музыка играет. Послушай песню сегодня. Это тест."),
 ("qa-whisper-ru-holdout",150,42,"Утром за окном светит солнце. Мы идём гулять в парк."),
 ("qa-whisper-ru-validation-a",120,55,"Вечером друзья встретились возле дома и долго разговаривали."),
 ("qa-whisper-ru-validation-b",165,38,"На станции объявили прибытие поезда с большим опозданием."),
]
for name,speed,pitch,reference in cases:
    raw=w/(name+".wav")
    subprocess.run(["espeak-ng","-v","ru","-s",str(speed),"-p",str(pitch),"-w",str(raw),reference],check=True)
    for condition in ("plain","fast","noise"):
        dest=w/condition/(name+"-16k.wav")
        common=["ffmpeg","-nostdin","-v","error","-y","-i",str(raw)]
        if condition=="noise":
            args=["-f","lavfi","-i","anoisesrc=color=pink:amplitude=0.035:seed=74","-filter_complex","[0:a][1:a]amix=inputs=2:duration=first:normalize=0"]
        else:
            args=["-af","atempo=1.35"] if condition=="fast" else []
        subprocess.run(common+args+["-ac","1","-ar","16000","-c:a","pcm_s16le",str(dest)],check=True)
PY
python3 model-qa/compare-russian-alternatives.py --self-test
# Correct model-specific frontend, with the old 80-bin configuration retained
# only as a control. Same weights, fixtures and decoding parameters.
# https://github.com/k2-fsa/sherpa-onnx/issues/3619
for dim in 64 80; do
  for condition in plain fast noise; do
    python3 model-qa/compare-russian-alternatives.py --model gigaam-v3-rnnt --feature-dim "$dim" --model-dir "$work/model" --sha256-json "$work/pins.json" --fixtures "$work/$condition" --output "asr-alternatives/gigaam-$dim-$condition.json"
  done
done
python3 - <<'PY'
import pathlib,json
root=pathlib.Path("asr-alternatives")
for name in ("plain","fast","noise"):
    old=json.loads((root/f"gigaam-80-{name}.json").read_text())
    fixed=json.loads((root/f"gigaam-64-{name}.json").read_text())
    assert old["featureDim"]==80 and fixed["featureDim"]==64
    assert old["modelHashes"]==fixed["modelHashes"]
    assert [r["audioSha256"] for r in old["experiments"]]==[r["audioSha256"] for r in fixed["experiments"]]
    print(name, "80-bin baseline WER", old["independentWer"], "64-bin corrected WER", fixed["independentWer"], "64-bin silence hallucination",fixed["silenceHallucination"])
PY
