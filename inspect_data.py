"""Quick look at the raw PatentsView tables (first rows only).
Used once to choose columns for clean_data.py; findings are in notes/columns.md."""
import pandas as pd

RAW = "data/raw/"
SAMPLE = 1000
pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 1200)

TABLES = ["g_patent", "g_application", "g_assignee_disambiguated",
          "g_inventor_disambiguated", "g_location_disambiguated", "g_patent_abstract"]

for name in TABLES:
    df = pd.read_csv(f"{RAW}{name}.tsv", sep="\t", dtype=str, nrows=SAMPLE)
    print(f"\n=== {name} ===")
    print(df.columns.tolist())
    print(df.head(3))

# Checks that informed cleaning decisions
assignees = pd.read_csv(RAW + "g_assignee_disambiguated.tsv", sep="\t", dtype=str, nrows=SAMPLE)
print("\nAssignee type codes in sample:")
print(assignees["assignee_type"].value_counts().sort_index())

inventors = pd.read_csv(RAW + "g_inventor_disambiguated.tsv", sep="\t", dtype=str, nrows=SAMPLE)
print("\nInventors per patent (sample):")
print(inventors.groupby("patent_id").size().describe())





# Tests and trials below:


# import pandas as pd
# df_patents = pd.read_csv("data/raw/g_patent.tsv", sep="\t", nrows=1000, dtype=str)
# df_inventors = pd.read_csv("data/raw/g_inventor_disambiguated.tsv", sep="\t", dtype=str)
# df_locations = pd.read_csv("data/raw/g_location_disambiguated.tsv", sep="\t", dtype=str)
# df_abstracts = pd.read_csv("data/raw/g_patent_abstract.tsv", sep="\t", dtype=str, nrows=100)
# df_assignees = pd.read_csv("data/raw/g_assignee_disambiguated.tsv", sep="\t", dtype=str, nrows=30)
# df_applications = pd.read_csv("data/raw/g_application.tsv", sep="\t", dtype=str, nrows=100)


# pd.set_option('display.max_columns', 30)
# pd.set_option('display.width', 1200)

# print(df_patents.columns.tolist())
# withdrawn_records = df_patents[df_patents["withdrawn"] != "0"]
# print(withdrawn_records)
# print(df_patents.head(10))
# claims = pd.to_numeric(df_patents["num_claims"], errors="coerce")
# print(df_patents[claims >= 40])

# print(df_inventors.columns.tolist())
# print(df_inventors.head(10))
# num_inventors = pd.to_numeric(df_inventors["inventor_sequence"], errors="coerce")
# result = df_inventors[df_inventors["patent_id"] == "5436221"]
# print(result.sort_values("inventor_sequence"))
# print(len(df_inventors))
# inventor_counts = df_inventors.groupby("patent_id").size()
# print(inventor_counts)
# print(inventor_counts.sort_values(ascending=False).head(10))
# print(inventor_counts.describe())

# print(df_locations.columns.tolist())
# print(df_locations.head(3))
# result = df_locations[df_locations["disambig_country"] != "US"]
# print(result)

# print(df_assignees.columns.tolist())
# print(df_assignees[
     # ["patent_id", "assignee_sequence", "disambig_assignee_organization", "assignee_type"]].head(50))
# print(df_assignees['assignee_type'].value_counts().sort_index())
# print(df_abstracts.columns.tolist())
# print(df_abstracts.head(10))

# print(df_applications.columns.tolist())
# print(df_applications.head(10))
# print(df_applications[df_applications["rule_47_flag"] != "0"])

# print(df_assignees.columns.tolist())
# print(df_assignees.head(2))
# print(df_assignees[
#     ["patent_id", "disambig_assignee_individual_name_last", "disambig_assignee_organization", "assignee_type"]
#     ].head(20))