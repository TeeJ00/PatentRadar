"""PatentRadar: find US patents still owned by their inventors."""
import argparse
import time

from search import PatentIndex

# command-line-interface output feature

def parse_args():
    p = argparse.ArgumentParser(
        prog="patentradar",
        description="Find US patents still owned by their inventors, ranked by relevance.")
    p.add_argument("keywords", nargs="?", default="",
                   help='search words in quotes, e.g. "torque wrench" (optional)')
    p.add_argument("--state", help="any inventor's state or province, e.g. IN, CA, QC")
    p.add_argument("--country", help="first inventor's country, e.g. US, GB")
    p.add_argument("--owner", choices=["inventor", "individual", "any"], default="any",
                   help="inventor = never assigned; individual = assigned to a person")
    p.add_argument("--min-years", type=int, default=0, help="minimum years of life left")
    p.add_argument("--year", help="grant year, e.g. 2018")
    p.add_argument("--top", type=int, default=10, help="how many results to show")
    p.add_argument("--titles-only", action="store_true",
                   help="search titles only (faster start-up, skips abstracts)")
    args = p.parse_args()

    if args.top < 1:
        p.error("--top must be at least 1")
    if args.min_years < 0:
        p.error("--min-years cannot be negative")
    return args


def print_results(args, total, results):
    filters = []
    if args.keywords:
        filters.append(f'"{args.keywords}"')
    if args.state:
        filters.append(f"state {args.state.upper()}")
    if args.country:
        filters.append(f"country {args.country.upper()}")
    if args.owner != "any":
        filters.append(f"owner: {args.owner}")
    if args.min_years:
        filters.append(f"≥{args.min_years} years left")
    if args.year:
        filters.append(f"granted {args.year}")
    label = " · ".join(filters) if filters else "all patents"

    print(f"\nPatentRadar: {total:,} matches for {label} · showing top {len(results)}\n")
    if not results:
        print("No patents match these filters. Try fewer filters or a lower --min-years.")
        return

    print(f"{'#':>2}  {'Patent':<9} {'Score':>5}  {'Years':>5}  {'Expires':<10}  "
          f"{'Loc':<3}  {'Owner':<10}  {'Inventor':<22}  Title")
    for i, r in enumerate(results, start=1):
        loc = r["inventor_state"] or r["inventor_country"]
        inventor = f"{r['inventor_first']} {r['inventor_last']}".strip()[:22]
        print(f"{i:>2}  {r['patent_id']:<9} {r['score']:>5}  {r['years_left']:>5}  "
              f"{r['expiry']:<10}  {loc:<3}  {r['owner_type']:<10}  {inventor:<22}  "
              f"{r['patent_title'][:50]}")


def main():
    args = parse_args()

    t0 = time.time()
    print("Loading patent index...", flush=True)
    index = PatentIndex(index_abstracts=not args.titles_only)
    load_s = time.time() - t0

    t0 = time.time()
    total, results = index.search(args.keywords, state=args.state, country=args.country,
                                  owner=args.owner, min_years=args.min_years, top=args.top,
                                  grant_year=args.year)
    search_ms = (time.time() - t0) * 1000

    print_results(args, total, results)
    print(f"\nIndex build time: {load_s:.1f} s · Search time: {search_ms:.1f} ms")


if __name__ == "__main__":
    main()