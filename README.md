# PatentRadar
A Python tool that searches USPTO bulk patent data for inventor-owned patents, filters them by keyword, inventor location, owner type, grant year and remaining life (using a custom AVL tree for date-range queries), and ranks the top candidates with a heap. It runs as a local web app, with a command-line version as a backup.

## Running the web app
```
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
The patent index is built once at start-up (about 10 s). When the terminal prints `Ready at http://127.0.0.1:8000`, open that address in a browser. Stop the server with Ctrl+C.

- **Search page:** type keywords and press Enter. **Filters** opens optional fields: inventor state, inventor country, owner type, grant year, minimum years left (0–20), number of results (1–50) and titles only.
- **Results page:** ranked patent cards with a link to Google Patents, expiry date, years left, first inventor and location, owner type, relevance score, and an expandable abstract. **New search** starts over; **Edit search** returns to the search page with the same filters.
- Searches are part of the URL (e.g. `/results?q=torque+wrench&min_years=5`), so the browser's back button, refresh and bookmarks work.

The interface moved from the command line to a local Flask page for usability. The search engine (hash indexes, AVL range query, heap ranking) is unchanged, and the command-line version remains in `patentradar.py`:
```
python patentradar.py "torque wrench" --state IN --min-years 5
```

## Internal data structures
- **Hash tables (inverted indexes), `search.py`.** At start-up, each patent's title and abstract are tokenized into lowercase words, and its ID is added to `word_index[word]`, a `dict` mapping each word to a `set` of patent IDs. Similar indexes map state, country, owner type and grant year to sets of IDs. A search fetches each set in O(1) on average, then intersects them, smallest first.
- **AVL tree map, `avl_map.py`.** Keys are expiry dates; values are lists of patent IDs expiring that day. Rotations keep the height within 1.44·log₂(n + 2) (the AVL worst case, so a search never takes more than that many steps), and `range_query(lo, hi)` skips subtrees outside the range in O(log n + k). It powers the "minimum years left" filter.
- **Binary heap, `heapq.nlargest`.** Matches are scored (2 points per search word in the title, 1 per word in the abstract, ties broken by years left), and a size-K heap keeps the top K in O(m log K) instead of sorting all m matches.
- **Build vs. search.** Indexing takes about 10 s, once, at start-up; each search then takes a few milliseconds.

## Tests
```
python -m unittest -v
```
Covers the AVL tree map (`tests/test_avl_map.py`), the titles-only search option (`tests/test_search.py`), and the web app's validation and pages (`tests/test_app.py`).

## Limitations
- **Expiry is an estimate** as filing date + 20 years. A patent's actual term can be longer (USPTO delay adjustments) or shorter (unpaid maintenance fees, terminal disclaimers).
- **The data is static.** Results are only as current as the PatentsView download; rerun `clean_data.py` after downloading a newer release to update them.
- **The year range was chosen to be 2012–2023 only.** Design, plant and reissue patents are left out, because their expiry isn't calculated the same way.
- **The data files aren't in this repository** (too large for GitHub). They come from the PatentsView bulk tables on the USPTO Open Data Portal and are prepared with `clean_data.py`.
- **Runs locally only,** on `127.0.0.1`; it isn't set up for hosting online.
- **Keyword search is exact-word matching.** There is no stemming or synonyms, so "helmets" won't match "helmet."