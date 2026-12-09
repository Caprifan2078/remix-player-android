# Runtime repair — 2026-12-09
Base: bea589d94ed3e519601dca4cf9ab4e8734e460f0, generated source artifact 16280770200 from successful run 48295709348.
Reproduced prior defects: stalled HTTP body remains blocked >2 s, memory-only transcript cache, repeated identical context retranslated, low-RAM sync setup does not offer staged download, cached next-track wave suppressed while AI works.

Implemented:
- HTTP model download read timeout 1500 ms / connect timeout 5000 ms, existing bounded retry, Range validation and pinned SHA retained.
- Persistent, private, checksum-checked transcript cache: 32 entries / 16 MiB, keyed by PCM/model/language/beam/vocal input. No reuse across changed settings or audio. Android may evict cache; decoding/fingerprinting is still required.
- Reuse of identical translation request blocks, bounded memo; no claims about semantic translation quality.
- Subtitle preparation stages download before RAM-gated activation; explicit download-only action and reuse of staged models.
- During AI work read completed wave cache only; defer missing waveform decoding without repeated retries.
Local evidence: 3 real loopback stalled-body cancellations 1352–1357 ms; partial file removed; normal delayed body and SHA passed. Transcript persistence across instances, 5 key dimensions, corruption, entry cap, interrupted write passed. Identical request reused; distinct context independent. 2000 baseline comparison cases passed, huge input preserved in 2 unique requests. Actual WaveDiskCache compiled with platform doubles: hit/miss/metadata invalidation/unavailable metadata/corruption passed; no new decode when cache-only. Regression suite integrated into existing host CI. No local Android SDK/device.
Risks: shorter HTTP timeout may be too aggressive on slow CDN; verify real model transfers. Network connect/DNS and JNI model initialization cancellation not proven within 2 s. Live language accuracy, singing recognition, fast-sync RTF, physical-device UI remain unverified. Main unchanged; do not treat as stable release. Next: compile and smoke, targeted live cancellation timing and lyrics quality corpus, network/provider tests.
