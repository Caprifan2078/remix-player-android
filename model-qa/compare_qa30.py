"""Compare identical QA30 speech fixtures, not a singing benchmark.

Russian draft-tier models are diagnostic-only: enforce their measured
per-model ceiling and prevent regressions against the pinned baseline, but do
not apply the strict release-quality threshold used for accepted RU models.
English remains strict for every model.
"""
import json
import pathlib
import sys
from verify_benchmark import RU_DRAFT_MAX_EDITS, verify

BASELINE = {
    "tiny": 9, "base-q5_1": 6, "base": 5, "small-q5_1": 3,
    "small": 4, "medium-q5_0": 1, "large-v3-turbo-q5_0": 0,
    "large-v3-q5_0": 0,
}
STRICT_RU_MAX_EDITS = 3


def compare(directory):
    ok = True
    for model, ru_before in BASELINE.items():
        for lang, before in (("en", 0), ("ru", ru_before)):
            suffix = "-ru" if lang == "ru" else ""
            path = directory / f"whisper-{model}{suffix}.json"
            try:
                report = json.loads(path.read_text())
                assert report["id"] == model and report["language"] == lang
                assert report["words"] == (7 if lang == "ru" else 13)
                edits = report["edits"]
                assert type(edits) is int and edits >= 0
                # Independently recompute WER, model size and RAM evidence.
                # This also enforces the model-specific Russian diagnostic
                # ceilings or the strict English/Russian acceptance gates.
                verify(report, model, lang)

                diagnostic = lang == "ru" and model in RU_DRAFT_MAX_EDITS
                if diagnostic:
                    # Draft-only models are not release-quality candidates.
                    # They may pass this diagnostic only within both their
                    # measured ceiling and their pinned non-regression baseline.
                    limit = min(before, RU_DRAFT_MAX_EDITS[model])
                else:
                    # Preserve strict quality and non-regression gates for
                    # English, plus accepted Russian quality tiers.
                    limit = min(
                        STRICT_RU_MAX_EDITS if lang == "ru" else 0,
                        before,
                        2 if model == "small" and lang == "ru" else 3,
                    )
                passed = edits <= limit
                label = "DIAGNOSTIC PASS" if diagnostic and passed else (
                    "DIAGNOSTIC FAIL" if diagnostic else ("PASS" if passed else "FAIL")
                )
                print(f"{model} {lang}: {before} -> {edits}; "
                      f"{label} (limit {limit}); inference={report['inferenceMs']} ms")
                ok = ok and passed
            except (OSError, ValueError, KeyError, AssertionError, TypeError) as exc:
                print(f"{model} {lang}: invalid/missing report: {exc}")
                ok = False
    return ok


if __name__ == "__main__":
    sys.exit(0 if compare(pathlib.Path(sys.argv[1])) else 1)
