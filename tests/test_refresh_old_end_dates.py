import unittest
from types import SimpleNamespace

from apm_notifier.models import Job
from apm_notifier.monitor import Monitor
from apm_notifier.state import CachedDescription, posting_keys


class RefreshOldEndDatesTests(unittest.TestCase):
    def lookup(self, fetched_at, close_date, any_age=False):
        job = Job(source_id="x", company="X", title="Product Intern", url="https://x.wd1.myworkdayjobs.com/a/job/b/c_R1", req_id="R1")
        entry = CachedDescription(text="Product intern", fetched_at=fetched_at, detail={"close_date": close_date})
        monitor = SimpleNamespace(
            _description_cache={posting_keys(job)[1]: entry}, options=SimpleNamespace(description_refresh_hours=10**5)
        )
        return Monitor._cached_description(monitor, job, any_age)

    def test_old_end_dates_are_read_again_once(self):
        self.assertIsNone(self.lookup("2026-12-26T10:00:00+00:00", "2026-12-30"))
        self.assertIsNotNone(self.lookup("2026-12-28T10:00:00+00:00", "2026-12-29"))
        self.assertIsNotNone(self.lookup("2026-12-26T10:00:00+00:00", "2026-12-30", any_age=True))

    def test_descriptions_without_a_date_are_reused(self):
        self.assertIsNotNone(self.lookup("2026-12-26T10:00:00+00:00", ""))


if __name__ == "__main__":
    unittest.main()
