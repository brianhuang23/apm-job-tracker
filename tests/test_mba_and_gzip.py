from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from apm_notifier.classify import REJECT, classify
from apm_notifier.adapters import make_adapter
from apm_notifier.fetch import decompress
from apm_notifier.models import Source
from tests.test_classify import PM_DUTIES, TODAY, posting


def decide(requirement: str):
    return classify(posting("Product Manager Intern, Summer 2027", "Toronto, ON", PM_DUTIES + requirement), TODAY)


class MbaWithPriorDegree(unittest.TestCase):
    def test_a_degree_already_held_is_not_an_undergraduate_option(self) -> None:
        for text in (
            "Currently pursuing an MBA, with an undergraduate or prior professional background in engineering",
            "This is our selective MBA leadership development program for product leaders.",
            "Currently pursuing a MBA; Bachelor's degree in Computer Science or a similar field required",
        ):
            self.assertEqual(decide(text).decision, REJECT, text)

    def test_real_undergraduate_options_survive(self) -> None:
        for text in (
            "Currently pursuing a Bachelor's, Master's or MBA",
            "Currently pursuing an MBA, Bachelor's or Master's degree",
            "Currently enrolled in an MBA or undergraduate program",
            "Third year of a bachelor's program or pursuing a master's degree or MBA.",
        ):
            self.assertNotEqual(decide(text).decision, REJECT, text)


class Gzip(unittest.TestCase):
    def test_unrequested_gzip_is_undone_and_plain_text_is_untouched(self) -> None:
        self.assertEqual(decompress(gzip.compress(b"MBA only")), b"MBA only")
        self.assertEqual(decompress(b"plain"), b"plain")


class Microsoft(unittest.TestCase):
    def test_microsoft_is_asked_gently(self) -> None:
        sources = json.loads(Path("config/sources.json").read_text())
        sources = sources if isinstance(sources, list) else sources["sources"]
        microsoft = next(item for item in sources if item["id"] == "microsoft")
        self.assertEqual(microsoft["max_pages"], 1)
        self.assertTrue(microsoft["one_query_per_run"])
        # The second search runs in the afternoon and evening. It uses the title of Microsoft's US role,
        # because "product manager intern" fills its one page with senior roles.
        self.assertEqual(microsoft["queries"][1], "product manager internship opportunities")

    def test_searches_take_turns(self) -> None:
        source = Source("microsoft", "Microsoft", (), "", ats="microsoft",
                        ats_options={"queries": ["first", "second"], "one_query_per_run": True})
        for hour, expected in ((3, "first"), (20, "second")):
            asked = []
            adapter = make_adapter("microsoft", None, None)
            with patch.object(adapter, "_scan_query", side_effect=lambda source, query, seen, result: asked.append(query)), \
                    patch("apm_notifier.adapters.datetime") as clock:
                clock.now.return_value = datetime(2026, 12, 26, hour, tzinfo=timezone.utc)
                outcome = adapter.scan(source)
            self.assertFalse(outcome.complete)
            self.assertEqual(asked, [expected])


if __name__ == "__main__":
    unittest.main()
