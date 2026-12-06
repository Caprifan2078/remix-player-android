import contextlib
import io
import json
import pathlib
import tempfile
import unittest
from compare_qa30 import BASELINE, compare
from verify_benchmark import SIZES, EXPECTED


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        for model in BASELINE:
            for lang in ("en", "ru"):
                words = EXPECTED if lang == "en" else "музыка играет послушай песню сегодня это тест".split()
                report = dict(
                    id=model, language=lang, modelBytes=SIZES[model],
                    downloadMs=1, inferenceMs=20, words=len(words),
                    edits=0, wer=0, availableRamAfter=100,
                    peakPssKiB=1, pssSamples=2, minAvailableRam=100,
                    transcript=" ".join(words),
                )
                self.path(model, lang).write_text(json.dumps(report))

    def path(self, model, lang):
        return self.root / ("whisper-" + model + ("-ru" if lang == "ru" else "") + ".json")

    def update(self, model, lang, **changes):
        path = self.path(model, lang)
        data = json.loads(path.read_text())
        data.update(changes)
        path.write_text(json.dumps(data))

    def run_compare(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = compare(self.root)
        return result, output.getvalue()

    def check(self, expected):
        self.assertEqual(expected, self.run_compare()[0])

    def test_valid(self):
        self.check(True)

    def test_missing(self):
        self.path("tiny", "ru").unlink()
        self.check(False)

    def test_fake_metrics(self):
        self.update("tiny", "ru", transcript="несуществующий результат")
        self.check(False)

    def test_wrong_language(self):
        self.update("tiny", "ru", language="en")
        self.check(False)

    def test_valid_but_regressed_strict_ru_model(self):
        self.update(
            "large-v3-q5_0", "ru",
            transcript="музыка играет послушай песню сегодня это ошибка",
            edits=1, wer=1 / 7,
        )
        self.check(False)

    def test_draft_tier_accepts_measured_ceiling_as_diagnostic(self):
        self.update(
            "tiny", "ru",
            transcript="ошибка ошибка ошибка ошибка ошибка ошибка ошибка",
            edits=7, wer=1.0,
        )
        passed, output = self.run_compare()
        self.assertTrue(passed)
        self.assertIn("tiny ru: 9 -> 7; DIAGNOSTIC PASS (limit 7)", output)

    def test_draft_tier_rejects_above_measured_ceiling(self):
        self.update(
            "tiny", "ru",
            transcript="ошибка ошибка ошибка ошибка ошибка ошибка ошибка вставка",
            edits=8, wer=8 / 7,
        )
        self.check(False)

    def test_base_q5_draft_stays_non_regressing_not_quality_accepted(self):
        self.update(
            "base-q5_1", "ru",
            transcript="музыка ошибка ошибка ошибка ошибка ошибка ошибка",
            edits=6, wer=6 / 7,
        )
        passed, output = self.run_compare()
        self.assertTrue(passed)
        self.assertIn("base-q5_1 ru: 6 -> 6; DIAGNOSTIC PASS (limit 6)", output)

    def test_english_threshold_remains_strict(self):
        words = EXPECTED.copy()
        for i in range(4):
            words[i] = "error" + str(i)
        self.update("tiny", "en", transcript=" ".join(words), edits=4, wer=4 / len(EXPECTED))
        self.check(False)


if __name__ == "__main__":
    unittest.main()
