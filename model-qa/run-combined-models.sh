#!/usr/bin/env bash
set -euo pipefail
mkdir -p model-results
trap 'adb logcat -d > model-results/logcat.txt || true; adb shell dumpsys meminfo app.remix.player > model-results/meminfo.txt || true' EXIT
adb install -r apk/app-debug.apk
adb install -r test-apk/app-debug-androidTest.apk
adb shell am force-stop app.remix.player
adb shell run-as app.remix.player mkdir -p files/mixes
adb push model-fixtures/qa-whisper.wav /data/local/tmp/remix-qa-whisper.wav
adb push model-fixtures/qa-whisper-ru.wav /data/local/tmp/remix-qa-whisper-ru.wav
adb push model-fixtures/qa-whisper-ru-holdout.wav /data/local/tmp/remix-qa-whisper-ru-holdout.wav
adb push model-fixtures/qa-whisper-tiny.bin /data/local/tmp/remix-qa-whisper-tiny.bin
adb shell run-as app.remix.player cp /data/local/tmp/remix-qa-whisper.wav files/mixes/qa-whisper.wav
adb shell run-as app.remix.player cp /data/local/tmp/remix-qa-whisper-ru.wav files/mixes/qa-whisper-ru.wav
adb shell run-as app.remix.player cp /data/local/tmp/remix-qa-whisper-ru-holdout.wav files/mixes/qa-whisper-ru-holdout.wav
adb shell run-as app.remix.player cp /data/local/tmp/remix-qa-whisper-tiny.bin files/mixes/qa-whisper-tiny.bin
for fixture in qa-whisper-ru qa-whisper-ru-holdout qa-whisper-ru-validation-a qa-whisper-ru-validation-b; do
  adb push "model-fixtures/$fixture-16k.wav" "/data/local/tmp/remix-$fixture-16k.wav"
  adb shell run-as app.remix.player cp "/data/local/tmp/remix-$fixture-16k.wav" "files/mixes/$fixture-16k.wav"
done
adb logcat -c
# Run each independently so a model failure cannot hide the other results.
status=0
scope="${REMIX_MODEL_SCOPE:-full}"
[[ "$scope" == full || "$scope" == weak ]] || exit 2
python3 model-qa/verify_benchmark.py --selftest
if [[ "$scope" == full ]]; then
for test in actualFourStemDemucs actualSixStemDemucs actualAstClassifier actualWhisperTinySpeech; do
  log="model-results/$test.txt"
  # Retry only an isolated DNS failure; preserve the failed log and require
  # the unchanged full instrumentation gate on the subsequent attempt.
  passed=0
  for attempt in 1 2 3; do
    run_status=0
    timeout 720 adb shell am instrument -w -r -e class "app.remix.player.RealModelAcceptanceTest#$test" app.remix.player.test/androidx.test.runner.AndroidJUnitRunner | tee "$log" || run_status=$?
    if [[ "$run_status" == 0 ]] && python3 model-qa/verify_model_log.py "$log" "$test"; then
      passed=1
      break
    fi
    cp "$log" "model-results/$test-attempt-$attempt-failed.txt"
    if [[ "$attempt" == 3 || "$run_status" == 124 || "$run_status" == 137 ]] ||
       ! grep -Fq 'java.net.UnknownHostException: Unable to resolve host "huggingface.co"' "$log" ||
       ! grep -Fq 'There was 1 failure:' "$log" ||
       ! grep -Fq "Error in $test(app.remix.player.RealModelAcceptanceTest)" "$log"; then
      break
    fi
    printf 'Transient model DNS failure in %s (attempt %s); retrying after backoff\n' "$test" "$attempt" | tee -a model-results/network-retries.txt
    adb shell am force-stop app.remix.player
    sleep "$((attempt * 10))"
  done
  if [[ "$passed" != 1 ]]; then status=1; fi
done
fi
# Run direct download last; the preceding test cleans up the active model.
tests=(downloadActivateAndTranscribeOnDevice quantizedBaseSpeech)
if [[ "$scope" == full ]]; then tests+=(fullBaseSpeech quantizedSmallSpeech fullSmallSpeech quantizedMediumSpeech turboSpeech fullLargeV3Speech); fi
for test in "${tests[@]}"; do
  log="model-results/$test.txt"
  adb shell am force-stop app.remix.player
  adb shell run-as app.remix.player rm -f files/whisper-tiny.bin || true
  timeout 2400 adb shell am instrument -w -r -e class "app.remix.player.DirectWhisperDownloadTest#$test" app.remix.player.test/androidx.test.runner.AndroidJUnitRunner | tee "$log" || status=1
  python3 model-qa/verify_model_log.py "$log" "$test" || status=1
  case "$test" in
    downloadActivateAndTranscribeOnDevice) id=tiny;;
    quantizedBaseSpeech) id=base-q5_1;;
    fullBaseSpeech) id=base;;
    quantizedSmallSpeech) id=small-q5_1;;
    fullSmallSpeech) id=small;;
    quantizedMediumSpeech) id=medium-q5_0;;
    turboSpeech) id=large-v3-turbo-q5_0;;
    fullLargeV3Speech) id=large-v3-q5_0;;
    *) exit 1;;
  esac
  report="model-results/whisper-$id.json"
  adb exec-out run-as app.remix.player cat "files/qa-whisper-$id.json" > "$report" || status=1
  if ! python3 model-qa/verify_benchmark.py "$report" "$id" en 2>&1 | tee -a model-results/whisper-benchmark.txt; then
    printf 'FAIL accuracy/benchmark gate: %s (%s); see %s\n' "$id" "en" "$report" | tee -a model-results/whisper-benchmark.txt
    status=1
  fi
  report="model-results/whisper-$id-ru.json"
  adb exec-out run-as app.remix.player cat "files/qa-whisper-$id-ru.json" > "$report" || status=1
  if ! python3 model-qa/verify_benchmark.py "$report" "$id" ru 2>&1 | tee -a model-results/whisper-benchmark.txt; then
    printf 'FAIL accuracy/benchmark gate: %s (%s); see %s\n' "$id" "ru" "$report" | tee -a model-results/whisper-benchmark.txt
    status=1
  fi
  case "$id" in
    tiny|base-q5_1|base)
      adb exec-out run-as app.remix.player cat "files/qa-quality-retry-$id.json" > "model-results/quality-retry-$id.json" || status=1
      python3 model-qa/verify_quality_retry.py "model-results/quality-retry-$id.json" "$id" || status=1
      adb exec-out run-as app.remix.player cat "files/qa-holdout-$id.json" > "model-results/holdout-$id.json" || status=1
      adb exec-out run-as app.remix.player cat "files/qa-temperature-$id.json" > "model-results/temperature-$id.json" || status=1
      adb exec-out run-as app.remix.player cat "files/qa-emphasis-$id.json" > "model-results/emphasis-$id.json" || status=1
      adb exec-out run-as app.remix.player cat "files/qa-direct-pcm-$id.json" > "model-results/direct-pcm-$id.json" || status=1
      ;;
  esac
  case "$id" in
    tiny|base-q5_1)
      adb exec-out run-as app.remix.player cat "files/qa-recovery-$id.json" > "model-results/recovery-$id.json" || status=1
      ;;
  esac
  case "$id" in
    tiny|base-q5_1|base|small-q5_1|small)
      adb exec-out run-as app.remix.player cat "files/qa-ablation-$id.json" > "model-results/ablation-$id.json" || status=1
      ;;
  esac
done
if [[ "$scope" == full ]]; then
python3 model-qa/verify_holdout.py model-results > model-results/holdout-summary.txt || status=1
python3 model-qa/verify_ablation.py model-results > model-results/ablation-summary.txt || status=1
python3 model-qa/compare_qa30.py model-results > model-results/qa30-comparison.txt || status=1
python3 model-qa/verify_temperature.py model-results | tee model-results/temperature-summary.txt || status=1
python3 model-qa/verify_emphasis.py model-results | tee model-results/emphasis-summary.txt || status=1
python3 model-qa/verify_direct_pcm.py model-results | tee model-results/direct-pcm-summary.txt || status=1
fi
# Strict diagnostic evidence: compare the candidate with the baseline on both held-out samples.
python3 - <<'PY' | tee model-results/recovery-summary.txt || status=1
import json,pathlib
for model in ("tiny","base-q5_1"):
    data=json.loads(pathlib.Path(f"model-results/recovery-{model}.json").read_text())
    assert data["id"]==model and data["productionChanged"] is False
    rows=data["experiments"]
    assert len(rows)==8
    by={(r["fixture"],r["beam"]):r for r in rows}
    names=["qa-whisper-ru-16k.wav","qa-whisper-ru-holdout-16k.wav","qa-whisper-ru-validation-a-16k.wav","qa-whisper-ru-validation-b-16k.wav"]
    assert set(by)=={(f,b) for f in names for b in (1,5)}
    for f in names:
        a,b=(by[f,k] for k in (1,5))
        assert a["words"]==b["words"] and a["words"]>0
        assert all(r["inferenceMs"]>0 and r["edits"]>=0 and isinstance(r["transcript"],str) and r["empty"]==(not bool(r["transcript"])) for r in (a,b))
        print(f"{model} {f}: beam1 {a['edits']}/{a['words']} -> beam5 {b['edits']}/{b['words']}; {a['inferenceMs']} -> {b['inferenceMs']} ms")
    dev=names[:2]; holdout=names[2:]
    wins=lambda group: all(by[f,5]["edits"]<=by[f,1]["edits"] for f in group) and sum(by[f,5]["edits"] for f in group)<sum(by[f,1]["edits"] for f in group)
    print(f"{model}: development improvement={wins(dev)}; independent improvement={wins(holdout)}; production unchanged")
PY
if [[ "$scope" == weak ]]; then printf 'Isolated weak-model diagnostic only; not release acceptance\n' | tee model-results/scope.txt; fi
exit "$status"
