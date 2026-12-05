#!/usr/bin/env bash
set -euo pipefail
root="$1"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export JAVA_OPTS=-Xmx1g
kotlinc "$root"/app/src/main/java/app/remix/player/{GenrePhrase,GenrePhraseWeights,NeuralTone,NeuralInstrumental,NeuralDrums,PhraseWeights,Harmony,AdaptiveGroove,RhythmMap,StemCore,GenreEngine,GenreMix,Arrangement,LeadSynth,VocalSpace,GenreDynamics,Tempo,MusicAnalysis,SoundProfile,SectionMap,StructureCore,RemixAdvisor,MusicalIntelligence,TimeStretch,AudioCore,Mastering}.kt patches/StudioUpgradeTest.kt patches/LeadColorTest.kt patches/GenreKickTest.kt patches/AudioPerformanceTest.kt patches/ExtendedPhraseTest.kt -include-runtime -d "$tmp/studio.jar"
java -cp "$tmp/studio.jar" app.remix.player.StudioUpgradeTestKt
java -cp "$tmp/studio.jar" app.remix.player.LeadColorTestKt
java -cp "$tmp/studio.jar" app.remix.player.GenreKickTestKt
java -cp "$tmp/studio.jar" app.remix.player.AudioPerformanceTestKt
java -cp "$tmp/studio.jar" app.remix.player.ExtendedPhraseTestKt

python3 patches/qa-smooth-eq/run-eq.py "$root"

kotlinc patches/WidgetPolicy.kt patches/qa-smooth-eq/ProviderTest.kt -include-runtime -d "$tmp/widget-provider.jar"
java -jar "$tmp/widget-provider.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{WaveBins,AppPalette}.kt patches/qa-wave-integrity/WaveIntegrityTest.kt -include-runtime -d "$tmp/wave-integrity.jar"
java -jar "$tmp/wave-integrity.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{BookmarkQueueWindow,QueueSnapshot,LibraryCore,TimeStretch,StemCore,AudioCore}.kt patches/qa-bookmark-window/BookmarkWindowTest.kt -include-runtime -d "$tmp/bookmark-window.jar"
java -jar "$tmp/bookmark-window.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{PlayerExtras,AudioPassPolicy,SmoothEqualizer}.kt patches/qa-effective-eq/{EqFrequencyTest,EqSmoothFrequencyTest}.kt -include-runtime -d "$tmp/eq-bands.jar"
java -cp "$tmp/eq-bands.jar" app.remix.player.EqFrequencyTestKt
java -cp "$tmp/eq-bands.jar" app.remix.player.EqSmoothFrequencyTestKt

kotlinc "$root"/app/src/main/java/app/remix/player/WaveDiskCache.kt patches/qa-wave-cache-race/{Context,Uri,Provider,WaveReader,RaceTest}.kt -include-runtime -d "$tmp/wave-cache-race.jar"
java -jar "$tmp/wave-cache-race.jar"

python3 patches/qa-wave-ui-cache/run-ui-cache.py "$root"

kotlinc "$root"/app/src/main/java/app/remix/player/WaveBins.kt patches/qa-wave-integrity/OverlapBinsTest.kt -include-runtime -d "$tmp/wave-overlap.jar"
java -jar "$tmp/wave-overlap.jar"

python3 patches/qa-audible-handoff/run-initial.py "$root"

kotlinc "$root"/app/src/main/java/app/remix/player/ReplayGainCore.kt patches/qa-replaygain/ReplayGainCoreTest.kt -include-runtime -d "$tmp/replaygain-core.jar"
java -jar "$tmp/replaygain-core.jar"
kotlinc "$root"/app/src/main/java/app/remix/player/{ReplayGainCore,ReplayGainSink}.kt patches/qa-replaygain/{Common,UnstableApi,AudioSink,Id3,Vorbis,SinkHostTest}.kt -include-runtime -d "$tmp/replaygain-sink.jar"
java -jar "$tmp/replaygain-sink.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/WhisperModelSpec.kt patches/qa-music-comparison/MusicComparisonTest.kt -include-runtime -d "$tmp/music-comparison.jar"
java -jar "$tmp/music-comparison.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/PlaybackRecovery.kt patches/qa-phone-recovery/{Player,UnstableApi,RecoveryTest}.kt -include-runtime -d "$tmp/phone-recovery.jar"
java -jar "$tmp/phone-recovery.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{SubtitlePreparation,SubtitleModelPolicy,WhisperModelSpec}.kt patches/qa-phone-recovery/SubtitlePreparationTest.kt -include-runtime -d "$tmp/phone-memory.jar"
java -jar "$tmp/phone-memory.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/PlayerUiSafety.kt patches/qa-player-focus/PlayerFocusTest.kt -include-runtime -d "$tmp/player-focus.jar"
java -jar "$tmp/player-focus.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{LyricsMatch,AudioCore,WordLyrics,LyricDocument,LibraryLyricsPlan}.kt patches/qa-batch-lyrics/LibraryLyricsPlanTest.kt -include-runtime -d "$tmp/library-lyrics-plan.jar"
java -jar "$tmp/library-lyrics-plan.jar"
kotlinc "$root"/app/src/main/java/app/remix/player/LyricsMatch.kt patches/qa-batch-lyrics/SearchFallbackTest.kt -include-runtime -d "$tmp/bilingual-manual-search.jar"
java -jar "$tmp/bilingual-manual-search.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{LyricRetiming,LyricSync,LyricBlockTiming}.kt patches/qa-block-timing/BlockTest.kt -include-runtime -d "$tmp/block-timing.jar"
java -jar "$tmp/block-timing.jar"
kotlinc "$root"/app/src/main/java/app/remix/player/MusicPortal.kt patches/qa-block-timing/PortalTest.kt -include-runtime -d "$tmp/expanded-portal.jar"
java -jar "$tmp/expanded-portal.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{AudioCore,WordLyrics,LyricSync,SubtitleFileImport}.kt patches/qa-subtitle-import/ImportTest.kt -include-runtime -d "$tmp/subtitle-import.jar"
java -jar "$tmp/subtitle-import.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/PlayerUiSafety.kt patches/qa-player-focus/TransportHeightTest.kt -include-runtime -d "$tmp/transport-height.jar"
java -jar "$tmp/transport-height.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{LyricRetiming,LyricSync,LyricBlockTiming}.kt patches/qa-block-timing/PrecisionTest.kt -include-runtime -d "$tmp/block-precision.jar"
java -jar "$tmp/block-precision.jar"

kotlinc "$root"/app/src/main/java/app/remix/player/{AudioCore,WordLyrics,LyricSync,CatalogueWordLyrics}.kt patches/qa-catalogue-words/CatalogueWordLyricsTest.kt -include-runtime -d "$tmp/catalogue-words.jar"
java -jar "$tmp/catalogue-words.jar"

# Compare the bounded long-transcript index with the exact preceding implementation.
kotlinc "$root"/app/src/main/java/app/remix/player/{WhisperSegments,SubtitleCore,StemCore,AnalysisMono}.kt "$root/tests/WhisperSegmentsBeforeIndex.kt" "$root/tests/WhisperMergeIndexTest.kt" -include-runtime -d "$tmp/whisper-index.jar"
java -jar "$tmp/whisper-index.jar"

# Keep transcript reuse and translated-title language policy in the permanent host regression suite.
kotlinc "$root"/app/src/main/java/app/remix/player/{LyricsMatch,AudioCore,WordLyrics,LyricDocument,LibraryLyricsPlan,TranscriptReuse}.kt patches/TranscriptReuseTest.kt -include-runtime -d "$tmp/transcript-reuse.jar"
java -jar "$tmp/transcript-reuse.jar"
