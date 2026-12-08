"""PatentRadar web app: a local Flask interface over the search engine in search.py.

Run:  python app.py      then open  http://127.0.0.1:8000
The patent index is built once at start-up; every search after that takes milliseconds.
"""
import re
import time
from dataclasses import dataclass

from flask import Flask, render_template, request, url_for

from search import PatentIndex

HOST = "127.0.0.1"
PORT = 8000                      # 5000 clashes with the macOS AirPlay Receiver
Q_MAX_LEN = 200
MIN_YEARS_RANGE = (0, 20)
TOP_RANGE = (1, 50)
TOP_DEFAULT = 10
OWNER_CHOICES = ("any", "inventor", "individual")
OWNER_LABELS = {"inventor": "Inventor-owned", "individual": "Individual owner"}
PREVIEW_CHARS = 220              # abstracts longer than this get a "Show full abstract" button
GOOGLE_PATENTS_URL = "https://patents.google.com/patent/US{pid}"
TRUE_VALUES = {"1", "on", "true"}
CODE_RE = re.compile(r"^[A-Z]{2}$")
YEAR_RE = re.compile(r"^\d{4}$")


# ---------------------------------------------------------------
# Search parameters: parsing and validation
# ---------------------------------------------------------------
@dataclass
class SearchParams:
    q: str = ""
    state: str = ""
    country: str = ""
    owner: str = "any"
    min_years: int = 0
    top: int = TOP_DEFAULT
    titles_only: bool = False
    grant_year: str = ""          # "" = any year, otherwise e.g. "2018"

    def to_query(self):
        """Only the non-default values, for building URLs such as 'Edit search'."""
        query = {}
        if self.q:
            query["q"] = self.q
        if self.state:
            query["state"] = self.state
        if self.country:
            query["country"] = self.country
        if self.owner != "any":
            query["owner"] = self.owner
        if self.min_years:
            query["min_years"] = self.min_years
        if self.top != TOP_DEFAULT:
            query["top"] = self.top
        if self.titles_only:
            query["titles"] = "1"
        if self.grant_year:
            query["year"] = self.grant_year
        return query


def form_values(args):
    """The raw values from the URL, used to fill the search form back in."""
    return {
        "q": args.get("q", "").strip(),
        "state": args.get("state", "").strip(),
        "country": args.get("country", "").strip(),
        "owner": args.get("owner", "any").strip().lower() or "any",
        "min_years": args.get("min_years", "").strip(),
        "top": args.get("top", "").strip(),
        "titles": args.get("titles", "").strip().lower() in TRUE_VALUES,
        "year": args.get("year", "").strip(),
    }


def _parse_int(raw, default, low, high):
    """Return an int within [low, high], or None if the text isn't one."""
    if raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        return None
    return value if low <= value <= high else None


def validate(args, years=None):
    """Turn URL parameters into a SearchParams. Returns (params, field_errors).

    `field_errors` maps each invalid field name to its message, so the page can
    highlight that field. Invalid fields keep their default value in params.
    `years` is the sorted list of grant years in the data; when given, the year
    must be one of them (otherwise any 4-digit year is accepted).
    """
    raw = form_values(args)
    params = SearchParams()
    field_errors = {}

    q = " ".join(raw["q"].split())
    if len(q) > Q_MAX_LEN:
        field_errors["q"] = f"Search text must be {Q_MAX_LEN} characters or fewer."
    else:
        params.q = q

    state = raw["state"].upper()
    if state and not CODE_RE.match(state):
        field_errors["state"] = "State must be a 2-letter code, like IN or CA."
    else:
        params.state = state

    country = raw["country"].upper()
    if country and not CODE_RE.match(country):
        field_errors["country"] = "Country must be a 2-letter code, like US or GB."
    else:
        params.country = country

    if raw["owner"] not in OWNER_CHOICES:
        field_errors["owner"] = "Owner must be any, inventor, or individual."
    else:
        params.owner = raw["owner"]

    min_years = _parse_int(raw["min_years"], 0, *MIN_YEARS_RANGE)
    if min_years is None:
        field_errors["min_years"] = ("Min. years must be a whole number from "
                                     f"{MIN_YEARS_RANGE[0]} to {MIN_YEARS_RANGE[1]}.")
    else:
        params.min_years = min_years

    top = _parse_int(raw["top"], TOP_DEFAULT, *TOP_RANGE)
    if top is None:
        field_errors["top"] = (f"Results must be a whole number from "
                               f"{TOP_RANGE[0]} to {TOP_RANGE[1]}.")
    else:
        params.top = top

    params.titles_only = raw["titles"]

    year = raw["year"]
    if year and (not YEAR_RE.match(year) or (years and year not in years)):
        if years:
            field_errors["year"] = f"Grant year must be from {years[0]} to {years[-1]}."
        else:
            field_errors["year"] = "Grant year must be a 4-digit year, like 2018."
    else:
        params.grant_year = year

    return params, field_errors


def parse_params(args, years=None):
    """Like validate(), but returns the error messages as a plain list: (params, errors).

    `args` is any mapping with .get (a Flask request.args, or a plain dict in tests).
    """
    params, field_errors = validate(args, years)
    return params, list(field_errors.values())


def has_filters(form):
    """True if any filter differs from its default, so the Filters panel starts open."""
    return bool(form["state"] or form["country"] or form["owner"] != "any"
                or form["min_years"] not in ("", "0")
                or form["top"] not in ("", str(TOP_DEFAULT))
                or form["titles"] or form["year"])


# ---------------------------------------------------------------
# View models: what the templates display
# ---------------------------------------------------------------
def filter_chips(p):
    """Short labels for the active filters, shown on the results page."""
    chips = []
    if p.q:
        chips.append(f"“{p.q}”")
    if p.state:
        chips.append(p.state)
    if p.country:
        chips.append(p.country)
    if p.owner != "any":
        chips.append(OWNER_LABELS[p.owner])
    if p.min_years:
        chips.append(f"≥{p.min_years} yrs left")
    if p.grant_year:
        chips.append(f"Granted {p.grant_year}")
    if p.titles_only:
        chips.append("Titles only")
    return chips


def _patent_number(pid):
    """'10123456' -> 'US 10,123,456' (display only)."""
    try:
        return f"US {int(pid):,}"
    except ValueError:
        return f"US {pid}"


def _int_or(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def build_cards(results):
    """Turn search results into the display fields each card needs."""
    cards = []
    for rank, r in enumerate(results, start=1):
        pid = r["patent_id"]
        abstract = r.get("patent_abstract", "") or ""
        inventor = f"{r.get('inventor_first', '')} {r.get('inventor_last', '')}".strip()
        location_parts = (r.get("inventor_city", ""), r.get("inventor_state", ""),
                          r.get("inventor_country", ""))
        cards.append({
            "rank": rank,
            "patent_id": pid,
            "patent_number": _patent_number(pid),
            "url": GOOGLE_PATENTS_URL.format(pid=pid),
            "title": r.get("patent_title", "") or "Untitled patent",
            "expiry": r.get("expiry", ""),
            "years_left": f"{r['years_left']:.1f}",
            "granted": r.get("patent_date", ""),
            "inventor": inventor or "Unknown inventor",
            "location": ", ".join(part for part in location_parts if part),
            "co_inventors": max(_int_or(r.get("num_inventors"), 1) - 1, 0),
            "owner_label": OWNER_LABELS.get(r.get("owner_type", ""), "Unassigned"),
            "score": r["score"],
            "abstract": abstract,
            "abstract_is_long": len(abstract) > PREVIEW_CHARS,
        })
    return cards


# ---------------------------------------------------------------
# App factory and routes
# ---------------------------------------------------------------
def create_app(index):
    """Build the Flask app around an already-built PatentIndex (tests pass a small one)."""
    app = Flask(__name__)
    app.config["INDEX"] = index
    years = sorted(index.year_index)          # grant years present in the data, for the dropdown

    def render_search(form, field_errors, status=200):
        return render_template(
            "search.html",
            form=form,
            errors=list(field_errors.values()),
            invalid=set(field_errors),          # field names to highlight in red
            filters_open=has_filters(form) or bool(field_errors),
            q_max=Q_MAX_LEN,
            min_years_range=MIN_YEARS_RANGE,
            top_range=TOP_RANGE,
            top_default=TOP_DEFAULT,
            owner_choices=OWNER_CHOICES,
            years=years,
        ), status

    @app.get("/")
    def index():
        # lenient: any values in the URL (from "Edit search") just fill the form in
        return render_search(form_values(request.args), field_errors={})

    @app.get("/results")
    def results():
        params, field_errors = validate(request.args, years)
        if field_errors:
            return render_search(form_values(request.args), field_errors, status=400)

        t0 = time.perf_counter()
        total, rows = app.config["INDEX"].search(
            params.q,
            state=params.state or None,
            country=params.country or None,
            owner=params.owner,
            min_years=params.min_years,
            top=params.top,
            titles_only=params.titles_only,
            grant_year=params.grant_year or None,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000

        return render_template(
            "results.html",
            total=total,
            cards=build_cards(rows),
            chips=filter_chips(params),
            elapsed_ms=elapsed_ms,
            edit_url=url_for("index", **params.to_query()),
        )

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    return app


def main():
    t0 = time.perf_counter()
    print("Loading patent index...", flush=True)
    index = PatentIndex()
    print(f"Index ready in {time.perf_counter() - t0:.1f} s: {len(index.records):,} patents")
    print(f"Ready at http://{HOST}:{PORT}  (Ctrl+C to stop)", flush=True)
    create_app(index).run(host=HOST, port=PORT, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
