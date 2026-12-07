"""Step 3: clean the age bracket columns.

Reads data_clean/hmda_nwa_2020_2024_clean.csv (after clean_exempt.py and
clean_dti.py) and adds applicant_age_clean and co_applicant_age_clean: the
bracket text as it appears, with the codes 8888 (not applicable) and 9999 (no
co-applicant) set to missing. Originals are kept and no row is removed.
Appends one line per column to output/cleaning_log.md.
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
FILE = f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
CONTROL = "loan_amount"
CODES = ["8888", "9999"]
PAIRS = {"applicant_age": "applicant_age_clean", "co-applicant_age": "co_applicant_age_clean"}

df = pd.read_csv(FILE, dtype=str, keep_default_na=False)
rows0, cols0 = df.shape
control0 = pd.to_numeric(df[CONTROL]).sum()

lines = []
for src, new in PAIRS.items():
    s = df[src]
    n = {c: int((s == c).sum()) for c in CODES}
    n_blank = int((s == "").sum())
    df[new] = s.where(~s.isin(CODES), "")
    print(src, "codes:", n, "blank:", n_blank, "-> missing in", new, int((df[new] == "").sum()))
    lines.append(
        f"- {src}: new column {new} keeps the bracket; 8888 ({n['8888']:,}) and 9999 ({n['9999']:,}) "
        f"set to missing; {sum(n.values()):,} rows set to missing, {len(df) - sum(n.values()):,} rows keep a bracket."
    )

with open(LOG, "a") as f:
    f.write("\n".join(lines) + "\n")
df.to_csv(FILE, index=False)

out = pd.read_csv(FILE, dtype=str, keep_default_na=False)
print("rows before/after:", rows0, len(out))
print("cols before/after:", cols0, out.shape[1])
print(f"control total {CONTROL} before/after:", control0, pd.to_numeric(out[CONTROL]).sum())
for src, new in PAIRS.items():
    print(src, "remaining values:", sorted(out[new].unique()))
