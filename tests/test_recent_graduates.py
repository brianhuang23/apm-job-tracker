import unittest

from apm_notifier.classify import evaluate_graduation


def verdict(text: str) -> str:
    return evaluate_graduation(text, 2028, 4)[0]


class RecentGraduates(unittest.TestCase):
    def test_a_separate_graduate_program_is_ignored(self) -> None:
        self.assertEqual(verdict("BUILD is our two-year rotational development program for recent graduates, designed to help."), "none")

    def test_students_offered_alongside_graduates_are_kept(self) -> None:
        self.assertEqual(verdict("Recent Graduates, or Currently enrolled as a Junior or Senior pursuing a Bachelor's degree"), "none")

    def test_mixed_signals_go_to_review(self) -> None:
        self.assertEqual(verdict("We hire recent graduates.\nCurrently pursuing a degree in business."), "review")

    def test_real_limits_still_reject(self) -> None:
        for text in ("Final-year undergraduates / graduate students majoring in technology", "This role is for recent graduates."):
            self.assertEqual(verdict(text), "reject", text)


if __name__ == "__main__":
    unittest.main()
