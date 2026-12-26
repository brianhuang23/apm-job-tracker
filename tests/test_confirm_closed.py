from datetime import datetime, timezone
import unittest

from apm_notifier.linkcheck import CLOSED, OPEN, UNSURE, confirm_closed

NOW = datetime(2026, 12, 26, 15, tzinfo=timezone.utc)
RECENT = {"result": OPEN, "evidence": "live", "last_open": "2026-12-26T10:35:23+00:00"}


class ConfirmClosed(unittest.TestCase):
    def test_one_bad_load_does_not_close_a_live_role(self) -> None:
        result, evidence = confirm_closed(CLOSED, "page missing", RECENT, NOW)
        self.assertEqual(result, UNSURE)
        again = {"result": UNSURE, "evidence": evidence, "last_open": RECENT["last_open"]}
        self.assertEqual(confirm_closed(CLOSED, "page missing", again, NOW), (CLOSED, "page missing"))

    def test_a_bot_check_in_between_does_not_count_as_the_first_check(self) -> None:
        blocked = {"result": UNSURE, "evidence": "site showed a bot check", "last_open": RECENT["last_open"]}
        self.assertEqual(confirm_closed(CLOSED, "gone", blocked, NOW)[0], UNSURE)

    def test_roles_never_seen_open_close_at_once(self) -> None:
        self.assertEqual(confirm_closed(CLOSED, "gone", {}, NOW), (CLOSED, "gone"))
        self.assertEqual(confirm_closed(OPEN, "live", RECENT, NOW), (OPEN, "live"))


if __name__ == "__main__":
    unittest.main()
