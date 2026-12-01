# QA81 — isolated Russian ASR lab

Based on QA80 commit 531366ef7cae26a676b24ee369d281b2690c4192. No production or APK changes. Runs two pinned ONNX models on CPU using 8 synthetic speech samples, 5 signal conditions and 3 negative controls per model (43). The first 4 match QA80 speech fixtures. The remaining 4 are new independent phrases; reference text is never supplied to the recognizer. All scores, raw transcripts, input hashes, real-time factor and peak RSS are recorded. CPU latency cannot be compared directly to Android emulator latency.

The original 3-edit primary acceptance threshold is retained. A candidate is only eligible for Android trials if primary passes, new clean corpus WER <= 30%, and negative controls contain no words. Diagnostic eligibility does not establish singing accuracy or justify automatic shipping.

Sources: upstream GigaAM-v3 MIT model card https://huggingface.co/ai-sage/GigaAM-v3 and pinned Sherpa ONNX exports from csukuangfj. Model weights are not included or redistributed in this repository. Zipformer is evaluated only; verify its complete licensing before distribution. GigaAM uses 64 mel features, not 80. The synthetic accompaniment is not a real singing test.
