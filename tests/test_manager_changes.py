from __future__ import annotations

import csv
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from apm_notifier.classify import evaluate_graduation_dates
from apm_notifier.config import env_months
from apm_notifier.export import HEALTH_COLUMNS, export_health

EARLY = (2028, 4)
BOTH = (EARLY, (2029, 5))


class AlternateGraduationTests(unittest.TestCase):
    def verdict(self, text: str, dates=BOTH) -> str:
        return evaluate_graduation_dates(text, dates)[0]

    def test_2029_only_postings_were_rejected_and_are_now_kept(self) -> None:
        for text in (
            "Must graduate in 2029",
            "Expected graduation in Spring 2029",
            "Expected graduation December 2028 or later",
            "Expected graduation date between September 2028 and June 2029",
        ):
            with self.subTest(text=text):
                self.assertEqual("reject", self.verdict(text, (EARLY,)))
                self.assertEqual("ok", self.verdict(text))

    def test_2028_postings_are_still_kept(self) -> None:
        self.assertEqual("ok", self.verdict("Expected graduation between December 2027 and June 2028"))

    def test_postings_fitting_neither_date_are_still_rejected(self) -> None:
        self.assertEqual("reject", self.verdict("Must graduate in 2027"))
        self.assertEqual("reject", self.verdict("Must graduate in 2030"))

    def test_environment_parsing(self) -> None:
        with patch.dict(os.environ, {"X_DATES": "2029-05, 2028-12"}):
            self.assertEqual(((2029, 5), (2028, 12)), env_months("X_DATES"))
        with patch.dict(os.environ, {"X_DATES": "May 2029"}):
            with self.assertRaises(ValueError):
                env_months("X_DATES")


class HealthExportTests(unittest.TestCase):
    def test_failures_are_written(self) -> None:
        row = dict.fromkeys(HEALTH_COLUMNS, 0) | {"source_name": "Stripe", "last_error": "HTTP 403\nblocked"}
        with tempfile.TemporaryDirectory() as directory:
            path = export_health((row,), Path(directory))
            with path.open(encoding="utf-8") as handle:
                written = list(csv.DictReader(handle))
        self.assertEqual("Stripe", written[0]["source_name"])
        self.assertEqual("HTTP 403 blocked", written[0]["last_error"])


if __name__ == "__main__":
    unittest.main()
