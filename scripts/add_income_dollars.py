"""Step 7: add income_dollars next to income.

Reads data_clean/hmda_nwa_2020_2024_clean.csv. income is in thousands of
dollars, so income_dollars is income times 1,000 (zero and negative incomes are
converted as they are, not changed); a blank income stays missing. The original
column is kept and no row is removed. Appends one line to output/cleaning_log.md.
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
FILE = f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
CONTROL = "loan_amount"

df = pd.read_csv(FILE, dtype=str, keep_default_na=False)
rows0, cols0 = df.shape
control0 = pd.to_numeric(df[CONTROL]).sum()

inc = pd.to_numeric(df["income"].replace("", pd.NA))
assert inc.notna().sum() + (df["income"] == "").sum() == len(df)
dollars = inc * 1000
n_blank = int(inc.isna().sum())
n_nonpos = int((inc <= 0).sum())
df.insert(df.columns.get_loc("income") + 1, "income_dollars", dollars.map(lambda v: "" if pd.isna(v) else f"{v:.0f}"))

print("income rows with a number:", int(inc.notna().sum()), "blank:", n_blank)
print("median income (thousands):", inc.median(), "| dollars:", dollars.median())
print("zero:", int((inc == 0).sum()), "negative:", int((inc < 0).sum()), "zero or negative:", n_nonpos)
pos = inc[inc > 0]
print("median excluding zero/negative (thousands):", pos.median(), "n", len(pos))

la = pd.to_numeric(df["loan_amount"])
print("loan_amount non-whole:", int((la % 1 != 0).sum()))
ends = (la % 10000 == 5000)
print("loan_amount ending in 5000:", int(ends.sum()), "of", len(la), "share:", ends.mean())
print("loan_amount distinct:", la.nunique(), "| not ending in 5000, examples:", sorted(la[~ends].unique())[:5], "count", int((~ends).sum()))
print("loan_amount min/max:", la.min(), la.max())

with open(LOG, "a") as f:
    f.write(
        f"- income: new column income_dollars next to it, income times 1,000; blank ({n_blank:,}) left missing; "
        f"zero or negative incomes ({n_nonpos:,}) converted as they are; {len(df) - n_blank:,} rows converted, "
        f"{n_blank:,} rows missing.\n"
    )
df.to_csv(FILE, index=False)

out = pd.read_csv(FILE, dtype=str, keep_default_na=False)
print("rows before/after:", rows0, len(out))
print("cols before/after:", cols0, out.shape[1])
print(f"control total {CONTROL} before/after:", control0, pd.to_numeric(out[CONTROL]).sum())
