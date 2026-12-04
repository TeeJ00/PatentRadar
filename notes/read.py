import pandas as pd
df = pd.read_csv("practice_csv.csv", dtype=str)

df = df[df.state == "CA"]
df = df[df.patent_id.isin({"2", "4"})]
other = pd.DataFrame({"patent_id":["3","4"], "category": ["Med", "Tech"]})
print(df.merge(other, on="patent_id", how="left"))