import csv
from pathlib import Path
import tempfile
import unittest

from apm_notifier.export import export_rejects


class RejectsExport(unittest.TestCase):
    def test_keeps_only_product_and_program_internships(self) -> None:
        base = dict(company="Uber", location="SF", reasons='["graduation window excludes your date"]',
                    matched_quotes='["graduating by June 2027"]', posting_url="https://x/1", first_seen="a", last_seen="b", status="open")
        rows = tuple({**base, "title": t} for t in ("Product Management Intern", "Senior Product Manager", "Sales Intern"))
        with tempfile.TemporaryDirectory() as folder:
            path = export_rejects(rows, Path(folder))
            with path.open() as handle:
                found = list(csv.DictReader(handle))
        self.assertEqual([r["title"] for r in found], ["Product Management Intern"])
        self.assertIn("graduation", found[0]["reasons"])
        self.assertEqual(found[0]["evidence"], "graduating by June 2027")


if __name__ == "__main__":
    unittest.main()
