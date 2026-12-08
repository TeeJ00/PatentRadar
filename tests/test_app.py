"""Tests for the Flask web app (app.py): parameter validation and the two pages."""
import unittest
from datetime import date
from pathlib import Path

from app import PREVIEW_CHARS, SearchParams, create_app, parse_params
from search import PatentIndex

FIXTURE = Path("tests/fixture.csv")


class TestParseParams(unittest.TestCase):

    def test_defaults(self):
        params, errors = parse_params({})
        self.assertEqual(params, SearchParams())
        self.assertEqual(errors, [])

    def test_normalizes_codes_and_text(self):
        params, errors = parse_params({"state": " in ", "country": "us",
                                       "q": "  torque   wrench ", "owner": "Inventor"})
        self.assertEqual(errors, [])
        self.assertEqual(params.state, "IN")
        self.assertEqual(params.country, "US")
        self.assertEqual(params.q, "torque wrench")
        self.assertEqual(params.owner, "inventor")

    def test_titles_flag(self):
        self.assertTrue(parse_params({"titles": "1"})[0].titles_only)
        self.assertTrue(parse_params({"titles": "on"})[0].titles_only)
        self.assertFalse(parse_params({})[0].titles_only)

    def test_numbers_in_range(self):
        params, errors = parse_params({"min_years": "20", "top": "50"})
        self.assertEqual(errors, [])
        self.assertEqual((params.min_years, params.top), (20, 50))
        params, errors = parse_params({"min_years": "0", "top": "1"})
        self.assertEqual(errors, [])
        self.assertEqual((params.min_years, params.top), (0, 1))

    def test_bad_values_give_exactly_one_error_each(self):
        cases = {
            "state": (["IND", "I", "1A"], "State must be a 2-letter code, like IN or CA."),
            "country": (["USA", "1A"], "Country must be a 2-letter code, like US or GB."),
            "owner": (["company"], "Owner must be any, inventor, or individual."),
            "min_years": (["-1", "21", "abc", "2.5"],
                          "Min. years must be a whole number from 0 to 20."),
            "top": (["0", "51", "2.5", "ten"], "Results must be a whole number from 1 to 50."),
            "q": (["x" * 201], "Search text must be 200 characters or fewer."),
        }
        for field, (bad_values, message) in cases.items():
            for value in bad_values:
                with self.subTest(field=field, value=value):
                    _, errors = parse_params({field: value})
                    self.assertEqual(errors, [message])

    def test_grant_year(self):
        years = ["2012", "2018", "2023"]
        params, errors = parse_params({"year": "2018"}, years)
        self.assertEqual((params.grant_year, errors), ("2018", []))
        for bad in ["1999", "20x8", "18"]:
            with self.subTest(year=bad):
                _, errors = parse_params({"year": bad}, years)
                self.assertEqual(errors, ["Grant year must be from 2012 to 2023."])
        _, errors = parse_params({"year": "abcd"})          # no year list: format check only
        self.assertEqual(errors, ["Grant year must be a 4-digit year, like 2018."])

    def test_to_query_keeps_only_non_defaults(self):
        params = SearchParams(q="drill", state="IN", min_years=5)
        self.assertEqual(params.to_query(), {"q": "drill", "state": "IN", "min_years": 5})
        self.assertEqual(SearchParams().to_query(), {})


@unittest.skipUnless(FIXTURE.exists(), "tests/fixture.csv not found")
class TestPages(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.index = PatentIndex(str(FIXTURE))
        app = create_app(cls.index)
        app.testing = True
        cls.client = app.test_client()

        # a patent still in force, and one word from its title
        today = date.today().isoformat()
        cls.pid = next(pid for pid, rec in cls.index.records.items() if rec["expiry"] >= today)
        cls.title_word = sorted(cls.index.title_words[cls.pid])[0]

    def get(self, url):
        response = self.client.get(url)
        return response, response.get_data(as_text=True)

    def test_search_page_loads(self):
        response, body = self.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn('name="q"', body)
        self.assertIn("0–20", body)       # range hints beside the number fields
        self.assertIn("1–50", body)

    def test_results_show_matching_patent_and_link(self):
        response, body = self.get(f"/results?q={self.title_word}&top=50")
        self.assertEqual(response.status_code, 200)
        self.assertIn(f"https://patents.google.com/patent/US{self.pid}", body)

    def test_no_matches_message(self):
        response, body = self.get("/results?q=zzzqqqxx")
        self.assertEqual(response.status_code, 200)
        self.assertIn("No patents match these filters.", body)

    def test_invalid_input_returns_400_and_keeps_values(self):
        response, body = self.get("/results?q=wrench&min_years=-1")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Min. years must be a whole number from 0 to 20.", body)
        self.assertIn('value="-1"', body)
        self.assertIn('value="wrench"', body)
        self.assertIn('id="min_years" name="min_years" aria-invalid="true"', body)   # highlighted
        self.assertNotIn('id="top" name="top" aria-invalid="true"', body)            # only that one

        response, body = self.get("/results?top=999")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Results must be a whole number from 1 to 50.", body)

    def test_search_text_is_escaped(self):
        response, body = self.get("/results?q=%3Cscript%3Ealert(1)%3C/script%3E")
        self.assertEqual(response.status_code, 200)
        self.assertIn("&lt;script&gt;", body)
        self.assertNotIn("<script>alert(1)", body)

    def test_top_limits_number_of_cards(self):
        _, body = self.get("/results?top=1")
        self.assertEqual(body.count('class="card"'), 1)

    def test_long_abstracts_get_a_toggle(self):
        _, body = self.get("/results?top=50")
        has_long = any(len(rec["patent_abstract"]) > PREVIEW_CHARS
                       for rec in self.index.records.values())
        if has_long:
            self.assertIn("abstract-toggle", body)

    def test_edit_search_link_keeps_filters(self):
        _, body = self.get("/results?q=wrench&state=in&min_years=3")
        self.assertIn('href="/?q=wrench&amp;state=IN&amp;min_years=3"', body)

    def test_year_dropdown_lists_data_years(self):
        _, body = self.get("/")
        for year in self.index.year_index:
            self.assertIn(f'<option value="{year}"', body)

    def test_year_filter_returns_only_that_year(self):
        year = self.index.records[self.pid]["patent_date"][:4]
        response, body = self.get(f"/results?year={year}&top=50")
        self.assertEqual(response.status_code, 200)
        self.assertIn(f"Granted {year}", body)                  # filter chip
        self.assertIn(f"https://patents.google.com/patent/US{self.pid}", body)
        other_years = set(self.index.year_index) - {year}
        for y in other_years:
            self.assertNotIn(f"Granted {y}-", body)             # no card granted in another year

    def test_bad_year_returns_400(self):
        response, body = self.get("/results?year=1999")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Grant year must be from", body)
        self.assertIn('id="year" name="year" aria-invalid="true"', body)

    def test_unknown_page_is_404(self):
        response, body = self.get("/nope")
        self.assertEqual(response.status_code, 404)
        self.assertIn("Page not found", body)


if __name__ == "__main__":
    unittest.main()
