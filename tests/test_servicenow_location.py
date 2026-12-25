import unittest
from types import SimpleNamespace

from apm_notifier.adapters import DescriptionFetcher
from apm_notifier.classify import location_evidence


def page(title):
    text = f"<html><title>{title}</title><body>{'Work with product teams. ' * 30}</body></html>"
    client = SimpleNamespace(allowed_by_robots=lambda url: True, fetch=lambda url, headers=None: SimpleNamespace(text=text))
    return DescriptionFetcher(client).fetch_url("https://careers.servicenow.com/jobs/jbr1/x/")


class ServiceNowLocation(unittest.TestCase):
    def test_dublin_is_foreign(self) -> None:
        location = page("Intern - Outbound Product Manager, Dublin | ServiceNow Careers").location
        self.assertEqual(location, "Dublin")
        self.assertTrue(location_evidence(location).foreign_only)

    def test_santa_clara_is_us(self) -> None:
        location = page("Intern - Associate Inbound Product Manager, Santa Clara | ServiceNow Careers").location
        self.assertIn("US", location_evidence(location).countries)

    def test_other_sites_are_untouched(self) -> None:
        self.assertEqual(page("Product Intern, Growth | Acme Careers").location, "")
