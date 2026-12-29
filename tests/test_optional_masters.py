import unittest
from dataclasses import replace
from datetime import date

from apm_notifier.classify import REJECT, classify
from tests.test_classify import PM_DUTIES, posting
from tests.test_masters_required import decide


class OptionalMasters(unittest.TestCase):
    def test_wording_seen_on_live_postings_is_kept(self):
        for line in (
            "Pursuing a degree in Business, Marketing, Engineering or a related field.\n- MBA candidates are encouraged to apply.",
            "Currently pursuing a master's degree in a related field is considered an asset.",
            "Currently pursuing a Bachelor's degree in computer science, software engineering, business, economics, marketing, "
            "information systems, engineering, statistics, data science, design, human-computer interaction, psychology, or "
            "cognitive science, or a master's/MBA program (including product management or computer science).",
        ):
            with self.subTest(line):
                self.assertNotEqual(decide(line).decision, REJECT)

    def test_a_real_requirement_still_rejects(self):
        for line in (
            "MBA candidates are encouraged to apply.\n- Currently pursuing an MBA.",
            "Currently pursuing an MBA. Prior experience is preferred.",
            "Currently enrolled in a PhD or a master's degree program.",
        ):
            with self.subTest(line):
                self.assertEqual(decide(line).decision, REJECT)

    def test_demo_board_is_rejected(self):
        job = posting("Product Management Intern - Summer 2027", "Holmdel, NJ", PM_DUTIES)
        job = replace(job, url="https://icims.pinpointhq.com/en/postings/1")
        self.assertEqual(classify(job, date(2026, 12, 29)).decision, REJECT)


if __name__ == "__main__":
    unittest.main()
