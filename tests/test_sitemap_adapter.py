import unittest
from types import SimpleNamespace

from apm_notifier.adapters import SitemapAdapter
from apm_notifier.config import Source
from apm_notifier.filtering import RoleFilter

XML = """<urlset><url><loc>https://careers.servicenow.com/jobs/</loc></url>
<url><loc>https://careers.servicenow.com/jobs/jbr0003635/intern-associate-inbound-product-manager/</loc></url>
<url><loc>https://careers.servicenow.com/jobs/jbr0003759/sr-staff-software-engineer/</loc></url></urlset>"""


class Sitemap(unittest.TestCase):
    def _scan(self, text):
        client = SimpleNamespace(fetch=lambda url, headers=None: SimpleNamespace(text=text))
        source = Source("servicenow", "ServiceNow", (), "", ats="sitemap", ats_options={"sitemap": "https://x/sitemap.xml"})
        return SitemapAdapter(client, RoleFilter()).scan(source)

    def test_finds_product_internship(self) -> None:
        result = self._scan(XML)
        self.assertEqual(result.raw_count, 2)
        self.assertEqual([job.title for job in result.jobs], ["Intern Associate Inbound Product Manager"])
        self.assertEqual(result.jobs[0].req_id, "JBR0003635")

    def test_empty_sitemap_is_an_error(self) -> None:
        with self.assertRaises(ValueError):
            self._scan("<urlset></urlset>")


if __name__ == "__main__":
    unittest.main()
