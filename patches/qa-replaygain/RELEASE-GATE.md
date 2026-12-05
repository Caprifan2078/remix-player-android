# Consolidated candidate — December 5, 2026

This is a candidate for automated verification, NOT a stable release or a request for manual testing. Base c369261 / PR134 passed seven of eight CI jobs including both Android emulators; the real-model job remains unresolved. It incorporates the preview invalidation commit 356cc82 and the production ReplayGain implementation in this patch.

ReplayGain is opt-in (OFF by default), using existing ID3 TXXX / Vorbis gain and peak metadata, not a loudness scanner. It processes supported little-endian 16/24/32-bit integer and float PCM in a per-decoder forwarding sink on pinned Media3 1.5.1. No modification of original audio files. Missing gain and unsupported/passthrough PCM retain identity; missing peak prevents boost. Real sample peaks cap the gain per buffer to approximately -1 dBFS (quantization tolerance); this is not true peak or a guarantee about combined crossfade output. Mixer, exports and portable backup format are intentionally unchanged. Persisted mode is in play_options. The two players retain their existing volume/fade controls.

Host evidence: 100000 gain-limit checks, 5000 randomized PCM chunks, 700626 sample comparisons and 110657 partial writes. Actual adapter passed boundary-stub tests for independent decoders, changes of mode mid-buffer, no tag carryover, transport volume, flush/reset. Host tests use generated source, not a second implementation. Exact upstream contract reviewed: MediaCodecAudioRenderer, MediaCodecRenderer, ForwardingAudioSink, AudioSink and DefaultAudioSink at tag 1.5.1. Real Android test creates tagged MP3 and FLAC using local encoders and a WAV with no tags, plays all three as a queue in OFF/TRACK/ALBUM and checks independently recorded output ratios. This Android test has not yet run.

## Required before manual candidate
- One consolidated branch with all accepted development changes. Do not silently include unrelated experimental branches.
- APK build, lint, JVM, native audit, API29 and API35 jobs successful on the exact candidate SHA.
- Tagged MP3/FLAC/WAV gain verification and existing crossfade/handoff tests successful.
- No known critical defects from the candidate's smoke screenshots or logs.
- Real-model failures must be reported; do not lower accuracy gates to obtain a green badge. Tiny/base-q5_1 failed Russian speech acceptance on run 47462146877. Singing accuracy is not established by speech fixtures.
- Deliver a single identified ARM64 APK only after the agreed feature scope and automated readiness criteria are met; distinguish manual phone testing from emulator results.

Rollback: leave main and PR134 unchanged. The entire candidate is isolated from them; revert the new commit or close the draft if any release gate fails.
