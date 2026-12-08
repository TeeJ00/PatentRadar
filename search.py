"""PatentRadar search engine: hash indexes + AVL tree + heap ranking."""

import heapq as hq
import re
from datetime import date

import pandas as pd

from avl_map import AVLTreeMap

# read raw strings of letters and digits, immediately broken by whitespace or other delimeters
WORD_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = {"a", "an", "and", "the", "of", "for", "to", "in", "on", "with",
             "or", "by", "at", "from", "is", "are", "be", "as", "that", "this", "its"}

# actual search engine code for PatentRadar

# tokenize words for keyword matching and filtration
def tokenize(text):
    """Lowercase text and split it into words, dropping common filler words."""
    return [w for w in WORD_RE.findall(str(text).lower()) if w not in STOPWORDS]

class PatentIndex:
    # store words, states, countries, owners, and expiry dates upon initialization for O(1) hash lookup further along
    def __init__(self, csv_path="data/patents_clean.csv", index_abstracts=True):
        df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)

        self.records = {}          # patent_id -> full row (title, state, expiry, ...)
        self.title_words = {}     # patent_id -> set of words in its title (for scoring)
         # Every distinct word in the titles and abstracts 
         # and its value is the set of every patent containing that word.
        self.word_index = {}       # word -> set of patent IDs containing it
        self.title_index = {}      # word -> set of patent IDs whose TITLE contains it (titles-only search)
        self.state_index = {}      # state -> set of IDs (ANY inventor in that state)
        self.year_index = {}       # grant year ("2018") -> set of IDs granted that year
        self.country_index = {}    # country -> set of IDs (first inventor)
        self.owner_index = {}      # "inventor" / "individual" -> set of IDs
        self.expiry_tree = AVLTreeMap()   # expiry date -> list of IDs

        for row in df.to_dict("records"):
            pid = row["patent_id"]
            self.records[pid] = row

            words = set(tokenize(row["patent_title"]))
            # store all title words in the current patents' row in title_words
            self.title_words[pid] = set(words)
            for w in words:     # title-only inverted index, built before abstract words are added
                self.title_index.setdefault(w, set()).add(pid)
            if index_abstracts:
                words |= set(tokenize(row["patent_abstract"]))
            
            for w in words:     # if a set for the current word already exist, append patent_id, if not, create the word's set and append
                self.word_index.setdefault(w, set()).add(pid)

            # do the same procedure for state and country as done for words
            for st in filter(None, row["all_states"].split(";")):
                self.state_index.setdefault(st, set()).add(pid)
            if row["inventor_country"]:
                self.country_index.setdefault(row["inventor_country"], set()).add(pid)
            self.owner_index.setdefault(row["owner_type"], set()).add(pid)

            self.year_index.setdefault(row["patent_date"][:4], set()).add(pid)
            self.expiry_tree.insert(row["expiry"], pid)


    def search(self, keywords="", state=None, country=None, owner="any",
               min_years=0, top=10, titles_only=False, grant_year=None):
        today = date.today()
        query_words = list(dict.fromkeys(tokenize(keywords)))

        # 1: one candidate set per active filter (hash lookups, O(1) each)
        # titles_only searches the title-only index; otherwise titles + abstracts
        word_source = self.title_index if titles_only else self.word_index
        candidate_sets = [word_source.get(w, set()) for w in query_words]       # list of sets
        if state:
            candidate_sets.append(self.state_index.get(state.upper(), set()))
        if country:
            candidate_sets.append(self.country_index.get(country.upper(), set()))
        if owner != "any":      # any owner by default (if user enters no owner), a specified owner is searched for otherwise
            candidate_sets.append(self.owner_index.get(owner, set()))
        if grant_year:          # one exact grant year, e.g. "2018"
            candidate_sets.append(self.year_index.get(str(grant_year), set()))

        # 2: years-left filter: AVL range query from (today + min_years) onward
        lo = (pd.Timestamp(today) + pd.DateOffset(years=min_years)).strftime("%Y-%m-%d")
        in_force = set()
        # all patents between the minimum year parameter and the latest date are collected
        for _, ids in self.expiry_tree.range_query(lo, "9999-12-31"):
            in_force.update(ids)
        candidate_sets.append(in_force)

        # 3: intersect, smallest set first
        # given all sets in the candidate_sets list, find intersection of patent ids
        candidate_sets.sort(key=len)
        matches = set(candidate_sets[0])        # initialize matches set
        for s in candidate_sets[1:]:
            matches = matches & s
            if not matches:
                break
                
        # 4: score each match, then take the top K results with a heap
        def score_of(pid):
            rec = self.records[pid]
            # some together all title word matches
            title_hits = sum(w in self.title_words[pid] for w in query_words)
            # sum together all abstract word matches (skipped for titles-only searches)
            if titles_only or not query_words:
                abstract_hits = 0
            else:
                abstract_words = set(tokenize(rec["patent_abstract"]))
                abstract_hits = sum(w in abstract_words for w in query_words)
            years_left = (date.fromisoformat(rec["expiry"]) - today).days / 365.25
            return 2 * title_hits + abstract_hits, years_left       # scoring calculation
        
        scored = ((score_of(pid), pid) for pid in matches)
        best = hq.nlargest(top, scored) # stores "top" largest scores

        results = []
        for (score, years_left), pid in best:
            row = dict(self.records[pid])
            row["score"] = score
            row["years_left"] = round(years_left, 1)
            results.append(row)
        return len(matches), results
