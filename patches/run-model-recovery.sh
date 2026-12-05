#!/usr/bin/env bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
kotlinc "$1"/app/src/main/java/app/remix/player/{ModelMemoryBudget,ModelCatalog,WhisperModelSpec,WhisperDownload,VerifiedDownload,WorkProgress,ModelTransferRetry}.kt patches/ModelRecoveryTest.kt -include-runtime -d "$tmp/test.jar"
java -jar "$tmp/test.jar"
kotlinc "$1"/app/src/main/java/app/remix/player/WhisperPcmWave.kt patches/WhisperPcmWaveTest.kt -include-runtime -d "$tmp/pcm.jar"
java -jar "$tmp/pcm.jar"

kotlinc "$1"/app/src/main/java/app/remix/player/ModelTransferRetry.kt patches/TransferRetryTest.kt -include-runtime -d "$tmp/transfer-retry.jar"
java -jar "$tmp/transfer-retry.jar"

kotlinc "$1"/app/src/main/java/app/remix/player/{ModelMemoryBudget,ModelCatalog,WhisperModelSpec,WhisperDownload,VerifiedDownload,WorkProgress,ModelTransferRetry}.kt patches/WhisperResumeTest.kt -include-runtime -d "$tmp/whisper-resume.jar"
java -jar "$tmp/whisper-resume.jar"
