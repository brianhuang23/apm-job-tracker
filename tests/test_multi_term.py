import unittest

from apm_notifier.classify import detect_term

AMAZON = ("Start dates for our internships in this posting include the following periods: "
          "1. Winter (Starts January/February 2027) 2. Summer (Starts May/June 2027) 3. Fall (Starts August/September 2027)")


class MultiTerm(unittest.TestCase):
    def test_summer_start_among_several_is_accepted(self) -> None:
        self.assertEqual(detect_term("Technical Program Manager Intern 2027", AMAZON, "", 2027).verdict, "ok")

    def test_only_january_start_is_still_rejected(self) -> None:
        text = "This internship starts January 2027 and runs for six months."
        self.assertEqual(detect_term("Program Manager Intern", text, "", 2027).verdict, "reject")


if __name__ == "__main__":
    unittest.main()
