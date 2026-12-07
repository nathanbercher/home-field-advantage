"""Step 6: add the lender's most recent name next to lei.

Reads data_clean/hmda_nwa_2020_2024_clean.csv and
data_raw/hmda_filers_nwa_2020_2024_*.csv (activity_year, lei, name, count).
For each lei the name from its latest activity_year in the filers file becomes
the lender column, placed right after lei. A loan row whose lei has no name
gets missing. No row is removed. Appends one line to output/cleaning_log.md.
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
FILE = f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv"
FILERS = f"{ROOT}/data_raw/hmda_filers_nwa_2020_2024_2026-10-27.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
CONTROL = "loan_amount"

f = pd.read_csv(FILERS, dtype=str, keep_default_na=False)
assert not f.duplicated(["lei", "activity_year"]).any()
latest = f.sort_values("activity_year").groupby("lei").tail(1).set_index("lei")["name"]
names_per_lei = f.groupby("lei")["name"].nunique()
multi = names_per_lei[names_per_lei > 1]
print("filers rows:", len(f), "leis:", f.lei.nunique(), "leis with more than one name:", len(multi))
ex = multi.index[0]
print("example:", ex, f[f.lei == ex].sort_values("activity_year")[["activity_year", "name"]].values.tolist())

df = pd.read_csv(FILE, dtype=str, keep_default_na=False)
rows0, cols0 = df.shape
control0 = pd.to_numeric(df[CONTROL]).sum()
lender = df["lei"].map(latest)
n_none = int(lender.isna().sum())
df.insert(df.columns.get_loc("lei") + 1, "lender", lender.fillna(""))

print("loan rows with no name:", n_none, "| leis in loan file:", df.lei.nunique(),
      "| leis in loan file not in filers:", len(set(df.lei) - set(latest.index)),
      "| filers leis not in loan file:", len(set(latest.index) - set(df.lei)))
top = df.groupby(["lei", "lender"]).size().sort_values(ascending=False).head(6)
print("top 6 by loan rows:", [(l, n) for (_, l), n in top.items()])
fc = f.assign(count=f["count"].astype(int)).groupby("lei")["count"].sum()
lc = df.groupby("lei").size()
print("filers count total vs loan rows:", int(fc.sum()), len(df), "| leis where counts differ:", int((fc.reindex(lc.index) != lc).sum()))
pyl = f.assign(count=f["count"].astype(int)).set_index(["activity_year", "lei"])["count"]
ly = df.groupby(["activity_year", "lei"]).size()
print("year-lei pairs where counts differ:", int((pyl.reindex(ly.index) != ly).sum()))

with open(LOG, "a") as fh:
    fh.write(
        f"- lei: new column lender next to it, the name from the lender's latest year in the filers file; "
        f"{len(multi):,} of {f.lei.nunique():,} lenders have more than one name; "
        f"{len(df) - n_none:,} rows named, {n_none:,} rows with no name left missing.\n"
    )
df.to_csv(FILE, index=False)

out = pd.read_csv(FILE, dtype=str, keep_default_na=False)
print("rows before/after:", rows0, len(out))
print("cols before/after:", cols0, out.shape[1])
print(f"control total {CONTROL} before/after:", control0, pd.to_numeric(out[CONTROL]).sum())
