import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from apm_notifier.linkcheck import CLOSED, LOOKS_CLOSED, OPEN, UNSURE, api_url, apply_sighting, board_sightings

NOW = datetime(2026, 12, 27, 15, 0, tzinfo=timezone.utc)


class Sightings(unittest.TestCase):
    def _read(self, rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "m.csv"
            with path.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, ["posting_url", "source", "status", "last_seen"])
                writer.writeheader()
                writer.writerows(rows)
            return board_sightings(path, NOW)

    def test_only_fresh_company_boards_count(self) -> None:
        fresh = (NOW - timedelta(hours=1)).isoformat()
        old = (NOW - timedelta(days=3)).isoformat()
        seen = self._read([
            {"posting_url": "a", "source": "Adobe", "status": "open", "last_seen": fresh},
            {"posting_url": "b", "source": "Simplify Summer 2027 Internships", "status": "open", "last_seen": fresh},
            {"posting_url": "c", "source": "Adobe", "status": "open", "last_seen": old},
            {"posting_url": "d", "source": "Adobe", "status": "closed", "last_seen": fresh},
        ])
        self.assertEqual(list(seen), ["a"])

    def test_settles_a_blocked_page_only(self) -> None:
        seen = "2026-12-27T14:45:58+00:00"
        self.assertEqual(apply_sighting(UNSURE, "site showed a bot check", seen)[0], OPEN)
        self.assertEqual(apply_sighting(UNSURE, "site showed a bot check", "")[0], UNSURE)
        self.assertEqual(apply_sighting(CLOSED, "page returns 404", seen)[0], CLOSED)
        self.assertEqual(apply_sighting(UNSURE, f"{LOOKS_CLOSED}: page returns 404", seen)[0], UNSURE)

    def test_rippling_record(self) -> None:
        self.assertEqual(
            api_url("https://ats.rippling.com/bound/jobs/40a62113-cdcc"),
            "https://api.rippling.com/platform/api/ats/v1/board/bound/jobs/40a62113-cdcc",
        )


if __name__ == "__main__":
    unittest.main()
