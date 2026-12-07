"""Step 4: build dti_bucket from debt_to_income_ratio.

Reads data_clean/hmda_nwa_2020_2024_clean.csv and adds dti_bucket: the
published brackets are kept as they are, the plain whole numbers 36 to 49 go
into one bracket named 36%-49%, and Exempt and blank become missing. The
original column is kept and no row is removed. Appends one line to
output/cleaning_log.md.
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
FILE = f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
CONTROL = "loan_amount"
PUBLISHED = ["<20%", "20%-<30%", "30%-<36%", "50%-60%", ">60%"]

df = pd.read_csv(FILE, dtype=str, keep_default_na=False)
rows0, cols0 = df.shape
control0 = pd.to_numeric(df[CONTROL]).sum()

s = df["debt_to_income_ratio"]
num = pd.to_numeric(s.where(~s.isin(PUBLISHED + ["Exempt", ""])), errors="coerce")
unknown = s[~s.isin(PUBLISHED + ["Exempt", ""]) & num.isna()]
assert unknown.empty, unknown.value_counts().to_dict()
assert ((num.dropna() >= 36) & (num.dropna() <= 49) & (num.dropna() % 1 == 0)).all()

bucket = s.where(s.isin(PUBLISHED), "")
bucket = bucket.mask(num.notna(), "36%-49%")
df["dti_bucket"] = bucket

n_ex, n_blank = int((s == "Exempt").sum()), int((s == "").sum())
counts = {b: int((bucket == b).sum()) for b in ["<20%", "20%-<30%", "30%-<36%", "36%-49%", "50%-60%", ">60%"]}
n_missing = int((bucket == "").sum())
with open(LOG, "a") as f:
    f.write(
        f"- debt_to_income_ratio: new column dti_bucket; published brackets kept, {int(num.notna().sum()):,} "
        f"whole numbers (36 to 49) put in bracket 36%-49%; Exempt ({n_ex:,}) and blank ({n_blank:,}) set to missing; "
        f"{len(df) - n_missing:,} rows have a bracket, {n_missing:,} rows missing.\n"
    )
df.to_csv(FILE, index=False)

out = pd.read_csv(FILE, dtype=str, keep_default_na=False)
print("bracket counts:", counts, "missing:", n_missing, "(Exempt", n_ex, "+ blank", n_blank, ")")
print("sum check:", sum(counts.values()) + n_missing)
print("rows before/after:", rows0, len(out))
print("cols before/after:", cols0, out.shape[1])
print(f"control total {CONTROL} before/after:", control0, pd.to_numeric(out[CONTROL]).sum())
