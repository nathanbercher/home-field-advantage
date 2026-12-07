"""Write output/cleaning_log.md: one line per cleaning step so far.

Every number is counted from data_clean/hmda_nwa_2020_2024_clean.csv, which
keeps each original column beside its new column. Run it after the seven
cleaning scripts (clean_exempt, clean_dti, clean_age_codes, clean_dti_bucket,
add_labels, add_lender, add_income_dollars). Overwrites the log.
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
df = pd.read_csv(f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv", dtype=str, keep_default_na=False)
n = len(df)

def filled(c):
    return int((df[c] != "").sum())

exempt_cols = [c[:-4] for c in df.columns if c.endswith("_num") and c != "debt_to_income_ratio_num"]
parts = []
for c in exempt_cols:
    parts.append(f"{c}_num ({int((df[c]=='Exempt').sum()):,} Exempt, {int((df[c]=='').sum()):,} blank)")
label_cols = [c for c in df.columns if c.endswith("_label")]
dti = df["debt_to_income_ratio"]

lines = [
    f"1. {', '.join(exempt_cols)}: each converted to a number in a new _num column, Exempt and blank set to missing; "
    f"{len(exempt_cols)} columns, per column " + "; ".join(parts) + ".",
    f"2. debt_to_income_ratio: new column debt_to_income_ratio_num, bands to midpoints (open ends <20% -> 20, >60% -> 60), "
    f"plain numbers kept, Exempt ({int((dti=='Exempt').sum()):,}) and blank ({int((dti=='').sum()):,}) set to missing; "
    f"{filled('debt_to_income_ratio_num'):,} rows given a number, {n - filled('debt_to_income_ratio_num'):,} rows missing.",
    f"3. applicant_age, co-applicant_age: new columns applicant_age_clean and co_applicant_age_clean, 8888 and 9999 set to missing; "
    f"applicant_age 8888 {int((df['applicant_age']=='8888').sum()):,}, 9999 {int((df['applicant_age']=='9999').sum()):,}; "
    f"co-applicant_age 8888 {int((df['co-applicant_age']=='8888').sum()):,}, 9999 {int((df['co-applicant_age']=='9999').sum()):,}; "
    f"{n - filled('applicant_age_clean'):,} and {n - filled('co_applicant_age_clean'):,} rows missing.",
    f"4. debt_to_income_ratio: new column dti_bucket, published brackets kept, whole numbers 36 to 49 put in 36%-49%, "
    f"Exempt and blank set to missing; {filled('dti_bucket'):,} rows given a bracket, {n - filled('dti_bucket'):,} rows missing.",
    f"5. {', '.join(c[:-6] if c != 'denial_reason_1_label' else 'denial_reason-1' for c in label_cols)}: a label column added next to each "
    f"code from hmda_codes; " + ", ".join(f"{c} {filled(c):,} rows labeled" for c in label_cols) + f"; no code without a label.",
    f"6. lei: new column lender next to it, the name from the lender's latest year in the filers file; "
    f"{filled('lender'):,} rows named, {n - filled('lender'):,} rows with no name.",
    f"7. income: new column income_dollars next to it, income times 1,000; blank left missing; "
    f"{filled('income_dollars'):,} rows given a value, {n - filled('income_dollars'):,} rows missing "
    f"(includes {int((pd.to_numeric(df['income'].replace('', pd.NA)) <= 0).sum()):,} zero or negative incomes converted as they are).",
]
with open(f"{ROOT}/output/cleaning_log.md", "w") as f:
    f.write("# Cleaning log\n\nOne line per step: the column, what changed, and the number of rows affected. "
            "No cleaning step removes a row.\n\n" + "\n".join(lines) + "\n")

print("rows", n, "columns", df.shape[1], "loan_amount total", pd.to_numeric(df["loan_amount"]).sum())
