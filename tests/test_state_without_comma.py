import unittest

from apm_notifier.filtering import location_evidence


class StateWithoutComma(unittest.TestCase):
    def test_workday_slug_is_us(self) -> None:
        for text in ("3 Locations; Malvern PA", "Malvern PA", "Ann Arbor MI; London, UK"):
            self.assertIn("US", location_evidence(text).countries, text)

    def test_foreign_places_stay_foreign(self) -> None:
        for text in ("2 Locations; China Beijing", "Berlin DE", "Bangalore IN", "London, UK", "Singapore-CapitaSky"):
            self.assertTrue(location_evidence(text).foreign_only, text)

    def test_multiple_cities_says_nothing_about_country(self) -> None:
        self.assertFalse(location_evidence("Multiple Cities").foreign_only)


if __name__ == "__main__":
    unittest.main()
