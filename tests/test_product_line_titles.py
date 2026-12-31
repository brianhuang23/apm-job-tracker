import unittest

from apm_notifier.filtering import title_category


class ProductLineTitles(unittest.TestCase):
    def test_product_line_management_is_product_management(self):
        for title in (
            "Footwear Product Line Management Intern",
            "Product Line Manager Intern - Photonics & Optical Networking",
            "Product Portfolio Management Intern",
        ):
            with self.subTest(title):
                self.assertEqual(title_category(title).category, "core")

    def test_other_product_line_work_is_not(self):
        for title in ("Product Line Maintenance Intern", "Product Line Engineer Intern", "Portfolio Management Intern"):
            with self.subTest(title):
                self.assertNotEqual(title_category(title).category, "core")


if __name__ == "__main__":
    unittest.main()
