import unittest
from unittest.mock import patch

from apm_notifier.models import SourceResult
from apm_notifier.monitor import SourceOutcome
from tests.test_monitor import FakeNotifier, StaticClient, StoreCase, json_jobs, monitor_for, source

REFUSED = "query 'pm': https://example.com/api: HTTP Error 429: Too Many Requests"


class RetryRefused(StoreCase):
    def run_with(self, answers, **options):
        site = source(ats_options=options)
        other = source("other", "Other")
        monitor = monitor_for([site, other], StaticClient(json_jobs()), self.store, FakeNotifier())
        asked = []

        def check(item):
            asked.append(item.id)
            errors = answers.pop(0) if item.id == site.id else ()
            result = SourceResult(item, (), 0 if errors else 1, errors, raw_count=-1 if errors else 10, expected_urls=1)
            return SourceOutcome(result, [], complete=False)

        with patch.object(monitor, "_check_source", side_effect=check):
            summary = monitor.run_once()
        return asked, summary

    def test_refused_site_is_asked_once_more_at_the_end(self):
        asked, summary = self.run_with([(REFUSED,), ()], one_query_per_run=True)
        self.assertEqual(asked, ["example", "other", "example"])
        self.assertEqual((summary.sources_ok, summary.sources_failed), (2, 0))

    def test_linkedin_gets_the_same_second_try(self):
        self.assertEqual(self.run_with([(REFUSED,), ()], retry_if_refused=True)[0].count("example"), 2)

    def test_second_refusal_is_reported_and_not_retried(self):
        asked, summary = self.run_with([(REFUSED,), (REFUSED,)], one_query_per_run=True)
        self.assertEqual(asked.count("example"), 2)
        self.assertEqual((summary.sources_ok, summary.sources_failed), (1, 1))

    def test_other_errors_and_other_sites_are_not_retried(self):
        self.assertEqual(self.run_with([("HTTP Error 404: Not Found",)], one_query_per_run=True)[0].count("example"), 1)
        self.assertEqual(self.run_with([(REFUSED,)])[0].count("example"), 1)


if __name__ == "__main__":
    unittest.main()
