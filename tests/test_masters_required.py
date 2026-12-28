from datetime import date
import unittest

from apm_notifier.classify import REJECT, classify
from tests.test_classify import PM_DUTIES, posting

REASON = "Requires MBA / Master's / PhD enrolment"


def decide(line):
    job = posting("Product Manager Intern - Summer 2027", "Seattle, WA", PM_DUTIES + "Qualifications:\n- " + line)
    return classify(job, date(2026, 12, 28))


class MastersRequired(unittest.TestCase):
    def test_wording_seen_on_live_postings_is_rejected(self):
        for line in (
            "Currently pursuing a Master of Business Administration (MBA).",
            "Currently enrolled full-time in a master\u2019s degree programme (including an MBA) at an accredited university.",
            "Master's degree or above in Computer Science, Mathematics or Big Data.",
        ):
            with self.subTest(line):
                result = decide(line)
                self.assertEqual(result.decision, REJECT)
                self.assertIn(REASON, " ".join(result.reasons))

    def test_undergraduate_alternative_is_kept(self):
        for line in (
            "Currently pursuing a Bachelor's degree or a Master of Science in Computer Science.",
            "Currently enrolled full-time in a bachelor\u2019s or master\u2019s degree programme.",
            "Bachelor's degree or above in Computer Science.",
            "Master's degree or higher strongly preferred.",
            "Bachelor's degree required, Master's degree or higher preferred.",
        ):
            with self.subTest(line):
                self.assertNotEqual(decide(line).decision, REJECT)


if __name__ == "__main__":
    unittest.main()
