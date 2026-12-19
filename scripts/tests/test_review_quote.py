import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from verify_review_quote import HEADER, verify  # noqa: E402


class ReviewQuoteTests(unittest.TestCase):
    def test_select_whole_message_from_larger_case(self):
        record = ["Developer notes", "> Hello", ">", "> Next steps", "> Review the copy.", "Notes"]
        saved = [HEADER, "> Hello", ">", "> Next steps", "> Review", "> the copy.", "", "Response classification: FIX"]
        self.assertTrue(verify(record, saved, "2:5"))
        self.assertFalse(verify(record, saved))
        self.assertFalse(verify(record, saved, "2:4"))

    def test_no_partial_quotes_paraphrases_or_duplicates(self):
        msg = ["We could not continue.", "Next steps", "Check the account."]
        for text in ("We could not continue.", "We could not continue. Check the account.",
                     "we could not continue. Next steps Check the account.",
                     "We could not continue. Next steps Check the account!"):
            self.assertFalse(verify(msg, [HEADER, "> " + text]))
        complete = [HEADER, "> " + " ".join(msg)]
        self.assertTrue(verify(msg, complete))
        self.assertFalse(verify(msg, complete * 2))
        self.assertFalse(verify(msg, [HEADER, *msg]))

    def test_empty_or_invalid_selection_fails_closed(self):
        for span in (None, "0:2", "1:3", "2:1", "one:two"):
            with self.assertRaises(ValueError):
                verify(["", ">"], [HEADER, ">"], span)

    def test_cli_returns_status_without_message_text(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            source, saved = path / "case.md", path / "analysis.md"
            source.write_text("private sentinel")
            for text, expected in (("private sentinel", 0), ("private", 1), ("\x00", 2)):
                saved.write_text(HEADER + "\n> " + text)
                result = subprocess.run([sys.executable, str(SCRIPTS / "verify_review_quote.py"), str(source),
                                         str(saved)], capture_output=True, text=True)
                self.assertEqual(expected, result.returncode)
                self.assertNotIn("private", result.stderr + result.stdout)
