import json
import unittest
from types import SimpleNamespace

from apm_notifier.adapters import DescriptionFetcher, PegaAdapter, RipplingAdapter
from apm_notifier.config import Source
from apm_notifier.filtering import RoleFilter

A = "11111111-1111-1111-1111-111111111111"
B = "22222222-2222-2222-2222-222222222222"


def row(uuid, name, place):
    return {"uuid": uuid, "name": name, "url": f"https://ats.rippling.com/acme/jobs/{uuid}", "workLocation": {"label": place, "id": place}}


def client(text):
    return SimpleNamespace(fetch=lambda url, headers=None, **_: SimpleNamespace(text=text))


CARD = """<article><a href="/about/careers/{id}/{slug}"><span>{title}</span></a>
<h2>Job Category: Product Management</h2><a href="/about/careers/{id}/{slug}">Learn More and Apply</a>
<h3><span>{title}</span></h3><p>Location: {place}</p></article>"""


class Rippling(unittest.TestCase):
    def test_locations_are_merged_into_one_role(self) -> None:
        rows = [row(A, "Product Manager Intern ", "San Francisco, CA"), row(A, "Product Manager Intern ", "New York, NY"), row(B, "Account Executive", "Dublin, Ireland")]
        source = Source("rippling", "Rippling", (), "", ats="rippling", ats_options={"board": "acme"})
        result = RipplingAdapter(client(json.dumps(rows)), RoleFilter()).scan(source)
        self.assertEqual(result.raw_count, 2)
        self.assertEqual([(job.title, job.location) for job in result.jobs], [("Product Manager Intern", "San Francisco, CA; New York, NY")])

    def test_bad_answer_is_an_error(self) -> None:
        source = Source("rippling", "Rippling", (), "", ats="rippling", ats_options={"board": "acme"})
        with self.assertRaises(ValueError):
            RipplingAdapter(client("{}"), RoleFilter()).scan(source)

    def test_description_is_read_from_the_board(self) -> None:
        body = {"description": {"company": "<p>About us</p>", "role": "<p>Pursuing a bachelor's degree</p>"}, "workLocations": ["Dallas, TX"], "employmentType": {"id": "Intern"}}
        result = DescriptionFetcher(client(json.dumps(body))).fetch_url(f"https://ats.rippling.com/acme/jobs/{A}")
        self.assertIn("bachelor's degree", result.text)
        self.assertEqual(result.location, "Dallas, TX")


class Pega(unittest.TestCase):
    source = Source("pegasystems", "Pegasystems", (), "", ats="pega", ats_options={})

    def test_reads_cards(self) -> None:
        text = CARD.format(id=24267, slug="product-management-intern", title="Product Management Intern", place="US - Massachusetts - Waltham")
        text += CARD.format(id=24187, slug="engineer-technical-support", title="Engineer, Technical Support", place="India")
        result = PegaAdapter(client(text), RoleFilter()).scan(self.source)
        self.assertEqual(result.raw_count, 2)
        self.assertFalse(result.complete)
        self.assertEqual([(job.title, job.req_id, job.location) for job in result.jobs], [("Product Management Intern", "24267", "US - Massachusetts - Waltham")])

    def test_empty_page_is_an_error(self) -> None:
        with self.assertRaises(ValueError):
            PegaAdapter(client("<html></html>"), RoleFilter()).scan(self.source)


if __name__ == "__main__":
    unittest.main()
