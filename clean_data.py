import pandas as pd
from pathlib import Path

# global constants for cleaning data
RAW = "data/raw/"
CHUNK = 500_000
# can toggle whether to include abstracts or not for readability
INCLUDE_ABSTRACTS = True     



# accessor function to only use rows in other files that correspond to a patent id in keep_ids
def read_filtered(path, cols, keep_ids):
    parts = []
    for chunk in pd.read_csv(path, dtype=str, sep="\t", usecols=cols, chunksize=CHUNK):
        parts.append(chunk[chunk.patent_id.isin(keep_ids)])
    return pd.concat(parts)



# filtering patent file
# patents will progressively merge data from all other datasets, culminating into a cleaned and filtered patents_clean.csv

parts = []
for chunk in pd.read_csv(RAW + "g_patent.tsv", sep="\t", dtype=str, chunksize=CHUNK,
                         usecols=["patent_id", "patent_type", "patent_date", "patent_title"]):
    is_utility = chunk["patent_type"] == "utility"
    in_range = chunk["patent_date"].between("2012-01-01", "2023-12-31")
    parts.append(chunk[is_utility & in_range])

patents = pd.concat(parts, ignore_index=True).drop(columns="patent_type")

# keep_ids will be updated throughout, as more filters are applied
keep_ids = set(patents["patent_id"])
print("Filtration and Cleaning Procedure:\n")
print(f"Step 1: {len(patents):,} utility patents in the range 2012–2023")


# filtering assignee file
KEEP_TYPES = {"1", "4", "5", "14", "15"}          # assignee types of unassigned + individuals
INDIVIDUAL_TYPES = {"4", "5", "14", "15"}         # US/foreign individual (+ part interest)
assign = read_filtered(RAW + "g_assignee_disambiguated.tsv", ["patent_id", "assignee_type"], keep_ids)
# log assignee type codes
print("Assignee type codes found:")
print(assign["assignee_type"].value_counts().head(12))

# remove rows from filtered assignee datsaet that have unwanted assignee types: company or government
blocked_ids = set(assign.loc[~assign["assignee_type"].isin(KEEP_TYPES), "patent_id"])
individual_ids = set(assign.loc[assign["assignee_type"].isin(INDIVIDUAL_TYPES), "patent_id"])

patents = patents[~patents["patent_id"].isin(blocked_ids)].copy()
patents["owner_type"] = "inventor"                                  # no assignee, or type 1
patents.loc[patents["patent_id"].isin(individual_ids), "owner_type"] = "individual"

keep_ids = set(patents["patent_id"])
print(f"Step 2: {len(patents):,} patents not owned by a company or government")
print(patents["owner_type"].value_counts())

# filtering application file
app = read_filtered(RAW + "g_application.tsv", ["patent_id", "filing_date"], keep_ids)
# safeguard for repeats
app = app.drop_duplicates("patent_id")
patents = patents.merge(app, on="patent_id", how="left")
filing = pd.to_datetime(patents["filing_date"], errors="coerce")   # bad dates -> NaT
# NOTE: patents are assumed to expire after a standard 20 years after filing date
expiry = filing + pd.DateOffset(years=20)
today = pd.Timestamp.today().normalize()

patents["expiry"] = expiry.dt.strftime("%Y-%m-%d")                 # ISO text: needed for the AVL key
patents["years_left"] = ((expiry - today).dt.days / 365.25).round(2)
patents = patents[patents["years_left"] > 0].copy()                # also drops missing dates

keep_ids = set(patents["patent_id"])
print(f"Step 3: {len(patents):,} patents still valid and active")

# filtering inventor file
inv = read_filtered(RAW + "g_inventor_disambiguated.tsv", ["patent_id", "inventor_sequence", "disambig_inventor_name_first", "disambig_inventor_name_last", "location_id"], keep_ids)
inv["inventor_sequence"] = pd.to_numeric(inv["inventor_sequence"], errors="coerce")
# keep only first inventor listed on a given patent document; eliminate all other rows for the same patent_id but different inventor_sequence number
first_inv = inv.sort_values("inventor_sequence").drop_duplicates("patent_id")

loc = pd.read_csv(RAW + "g_location_disambiguated.tsv", sep="\t", dtype=str,
                  usecols=["location_id", "disambig_city", "disambig_state", "disambig_country"])
all_inv = inv.merge(loc, on="location_id", how="left")
states = (all_inv.dropna(subset=["disambig_state"])
          .groupby("patent_id")["disambig_state"]
          .apply(lambda s: ";".join(sorted(set(s)))))
counts = inv.groupby("patent_id").size()

patents["all_states"] = patents["patent_id"].map(states).fillna("")
patents["num_inventors"] = patents["patent_id"].map(counts).fillna(0).astype(int)

first_inv = first_inv.merge(loc, on="location_id", how="left")
patents = patents.merge(first_inv.drop(columns=["inventor_sequence", "location_id"]),
                        on="patent_id", how="left")

# rename USPTO default inventor columns to simplified names for readability
patents = patents.rename(columns={
    "disambig_inventor_name_first": "inventor_first",
    "disambig_inventor_name_last": "inventor_last",
    "disambig_city": "inventor_city",
    "disambig_state": "inventor_state",
    "disambig_country": "inventor_country",
})
print(f"Step 4: locations added ({patents['inventor_state'].notna().sum():,} have a state)")


# filtering abstract file
if INCLUDE_ABSTRACTS:
    abstracts = read_filtered(RAW + "g_patent_abstract.tsv", ["patent_id", "patent_abstract"], keep_ids)
    abstracts = abstracts.drop_duplicates("patent_id")
    patents = patents.merge(abstracts, on="patent_id", how="left")
    patents["patent_abstract"] = patents["patent_abstract"].fillna("")
    print("Step 5: abstracts added")
else:
    patents["patent_abstract"] = ""
    print("Step 5: abstracts skipped (titles only)")


# save cleaned file, check, make test fixture
columns = ["patent_id", "patent_title", "patent_date", "filing_date", "expiry", "years_left",
           "owner_type", "inventor_first", "inventor_last", "inventor_city",
           "inventor_state", "inventor_country", "all_states", "num_inventors",
           "patent_abstract"]
patents = patents[columns].sort_values("patent_id")

# simple test for duplicate values
assert patents["patent_id"].is_unique, "duplicate patent IDs found"
patents.to_csv("data/patents_clean.csv", index=False)
print(f"\nSaved {len(patents):,} patents to data/patents_clean.csv")
print("Years left:", patents["years_left"].describe().round(2).to_dict())
print("Top states:\n", patents["inventor_state"].value_counts().head(5))

# create small test dataset for unit testing in tests/ folder in root
Path("tests").mkdir(exist_ok=True)
patents.sample(20, random_state=1).to_csv("tests/fixture.csv", index=False)
print("Saved 20-row fixture to tests/fixture.csv")
