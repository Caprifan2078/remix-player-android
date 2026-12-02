# QA116: known-lyrics acoustic alignment

No production change. CTC aligns supplied words directly to per-frame acoustic probabilities rather than relying on an exact Whisper transcript. Forced paths may also exist for wrong text, so token support and negative-control discrimination are diagnostic, not trusted confidence.

English: one licensed JamendoLyrics singing excerpt, original/sped/slowed, word-onset MAE and coverage within 300/500 ms. Russian: same deterministic natural FLEURS subset as QA113, with reversed-reference controls; no gold Russian word timing and no claim of Russian singing accuracy. Both weights use immutable registry revisions and verified file hashes. No lyrics or audio exported in reports. Russian/English speech-trained CTC weights are Apache-2.0 per model cards, check registry metadata before downloads.

Next gate: independently annotated Russian singing/rap, plus isolated vocals vs mix and wrong-song rejection. Only after measured quality, mobile runtime and RAM, and licensing review should Android integration be considered.
