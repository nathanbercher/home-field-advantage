"""Step 5: add a label column next to each coded field.

Reads data_clean/hmda_nwa_2020_2024_clean.csv and data_raw/hmda_codes_*.csv
(field, code, label). For each of the seven fields in the codes file it adds
<field>_label (hyphens in the field name become underscores) right after the
code column. A code with no label gets missing. No row is removed. Appends one
line per field to output/cleaning_log.md.
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
FILE = f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv"
CODES = f"{ROOT}/data_raw/hmda_codes_2026-10-27.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
CONTROL = "loan_amount"

codes = pd.read_csv(CODES, dtype=str, keep_default_na=False)
assert not codes.duplicated(["field", "code"]).any()
df = pd.read_csv(FILE, dtype=str, keep_default_na=False)
rows0, cols0 = df.shape
control0 = pd.to_numeric(df[CONTROL]).sum()

lines = []
for field, g in codes.groupby("field", sort=False):
    new = field.replace("-", "_") + "_label"
    lab = df[field].map(dict(zip(g.code, g.label)))
    unlabeled = df[field][lab.isna()]
    df.insert(df.columns.get_loc(field) + 1, new, lab.fillna(""))
    print(f"\n{field} -> {new}: {len(g)} codes in codes file; rows without label: {len(unlabeled)}; "
          f"codes with no label: {unlabeled.value_counts().to_dict()}")
    print("  label counts:", df[new].value_counts().to_dict())
    lines.append(
        f"- {field}: new column {new} next to it; {len(df) - len(unlabeled):,} rows labeled, "
        f"{len(unlabeled):,} rows with no label (codes: {sorted(unlabeled.unique())}) left missing."
    )

with open(LOG, "a") as f:
    f.write("\n".join(lines) + "\n")
df.to_csv(FILE, index=False)

out = pd.read_csv(FILE, dtype=str, keep_default_na=False)
print("\nrows before/after:", rows0, len(out))
print("cols before/after:", cols0, out.shape[1])
print(f"control total {CONTROL} before/after:", control0, pd.to_numeric(out[CONTROL]).sum())
