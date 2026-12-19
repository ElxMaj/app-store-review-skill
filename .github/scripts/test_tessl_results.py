import unittest

from tessl_results import render


class ResultsTests(unittest.TestCase):
    def setUp(self):
        self.plugin = {"name": "example/review", "version": "1.0.0"}
        self.paths = ["evals/demo"]
        self.case = {
            "path": self.paths[0],
            "qualityFilterStatus": "included",
            "solutions": [
                {"variant": "baseline", "runs": [{"score": 0}]},
                {"variant": "usage-spec", "runs": [{"score": 100, "answer": "PRIVATE"}]},
            ],
        }
        self.data = {
            "status": "completed", "scenarios": [self.case],
            "metadata": {"tileVersion": "1.0.0", "tileName": "example/review"},
        }

    def report(self):
        return render(self.data, self.plugin, self.paths)

    def test_only_scores_including_zero_are_reported(self):
        self.assertIn("Included | 0 | 100", self.report())
        self.assertNotIn("PRIVATE", self.report())

    def test_excluded_or_pending_does_not_count(self):
        for state in ("rejected", None):
            self.case["qualityFilterStatus"] = state
            self.assertIn("0/1", self.report())
            self.assertIn("— | —", self.report())

    def test_unfinished_repetitions_do_not_get_a_score(self):
        self.data["status"] = "pending"
        self.case["solutions"][1]["runs"].append({"score": None})
        self.assertIn("Incomplete · 0/1", self.report())

    def test_wrong_version_plugin_or_duplicate_paths_fail_closed(self):
        for key in ("tileName", "tileVersion"):
            with self.subTest(key=key):
                old = self.data["metadata"][key]
                self.data["metadata"][key] = "unknown"
                with self.assertRaises(ValueError):
                    self.report()
                self.data["metadata"][key] = old
        self.data["scenarios"].append(self.case)
        with self.assertRaises(ValueError):
            self.report()
