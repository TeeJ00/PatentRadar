"""Tests for the search engine's titles-only option (search.py)."""
import unittest
from datetime import date
from pathlib import Path

from search import PatentIndex, tokenize

FIXTURE = Path("tests/fixture.csv")


@unittest.skipUnless(FIXTURE.exists(), "tests/fixture.csv not found")
class TestTitlesOnly(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.index = PatentIndex(str(FIXTURE))

        all_title_words = set()
        for words in cls.index.title_words.values():
            all_title_words |= words

        # a word found in some abstract but in no title (chosen from the data, not hard-coded)
        cls.abstract_only_word = next(
            (w for w in sorted(cls.index.word_index) if w not in all_title_words), None)

        # a word from the first patent's title, plus that patent's ID
        first_id = next(iter(cls.index.records))
        cls.title_word = sorted(cls.index.title_words[first_id])[0]
        # only patents still in force count (search always drops expired ones)
        today = date.today().isoformat()
        cls.title_word_ids = {pid for pid in cls.index.title_index[cls.title_word]
                              if cls.index.records[pid]["expiry"] >= today}

    def test_title_index_matches_title_words(self):
        for pid, words in self.index.title_words.items():
            for w in words:
                self.assertIn(pid, self.index.title_index[w])

    def test_abstract_word_found_only_without_titles_only(self):
        self.assertIsNotNone(self.abstract_only_word, "fixture has no abstract-only word")
        total, _ = self.index.search(self.abstract_only_word)
        self.assertGreater(total, 0)
        total, results = self.index.search(self.abstract_only_word, titles_only=True)
        self.assertEqual(total, 0)
        self.assertEqual(results, [])

    def test_title_word_found_with_titles_only(self):
        total, results = self.index.search(self.title_word, titles_only=True, top=50)
        found = {r["patent_id"] for r in results}
        self.assertTrue(self.title_word_ids <= found)
        self.assertEqual(total, len(self.title_word_ids))

    def test_titles_only_scores_titles_only(self):
        _, results = self.index.search(self.title_word, titles_only=True, top=50)
        for r in results:
            self.assertEqual(r["score"], 2)     # one query word, matched in the title, worth 2

    def test_default_behaviour_unchanged(self):
        # titles_only defaults to False, so existing callers (patentradar.py) are unaffected
        a = self.index.search(self.title_word, top=50)
        b = self.index.search(self.title_word, titles_only=False, top=50)
        self.assertEqual(a, b)


@unittest.skipUnless(FIXTURE.exists(), "tests/fixture.csv not found")
class TestGrantYear(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.index = PatentIndex(str(FIXTURE))

    def test_year_index_matches_grant_dates(self):
        for year, ids in self.index.year_index.items():
            for pid in ids:
                self.assertTrue(self.index.records[pid]["patent_date"].startswith(year))

    def test_search_by_year(self):
        today = date.today().isoformat()
        for year, ids in self.index.year_index.items():
            expected = {pid for pid in ids if self.index.records[pid]["expiry"] >= today}
            total, results = self.index.search(grant_year=year, top=50)
            self.assertEqual(total, len(expected))
            self.assertEqual({r["patent_id"] for r in results}, expected)

    def test_unknown_year_matches_nothing(self):
        self.assertEqual(self.index.search(grant_year="1990")[0], 0)


if __name__ == "__main__":
    unittest.main()
