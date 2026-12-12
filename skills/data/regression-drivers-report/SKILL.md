---
name: regression-drivers-report
description: "Find which columns drive a numeric target in a CSV or TSV file and build a PowerPoint report: LightGBM regression, SHAP factor ranking, actual vs predicted chart. Use when the user wants to know what drives, explains, or predicts a number in tabular data (price, cost, revenue, duration, score), asks for a regression or key-driver analysis of a CSV, or wants a slide deck of model results."
license: MIT
compatibility: "Needs Python 3.11+ and uv (or pip). Installs pandas, scikit-learn, LightGBM, matplotlib, Pillow and python-pptx."
---

# Regression drivers report

Answer "what drives this number?" for one CSV or TSV file. The script trains a LightGBM regression, ranks the input columns by SHAP impact, and writes a 5 to 6 slide PowerPoint next to the input file. You pick the target with the user, run the script, and explain the result honestly.

All paths below are relative to this skill's folder. Run every command with `uv run --with-requirements requirements.txt python scripts/run_auto.py ...` (or install `requirements.txt` with pip first and use `python scripts/run_auto.py ...`). The first run installs the packages, which takes a minute or two.

## Steps

1. **Check the file.** It must be CSV or TSV, with at least 30 rows that have a target value, one numeric target column with 3 or more distinct values, and at least one other column. Done when the file passes or you have told the user which rule it fails.
2. **Get the target.** Run `scripts/run_auto.py <data>` with no target. It prints the row count, the candidate targets, and every column with its type; row IDs are marked. Ask the user which column is the target and which columns to leave out. Leave out columns that are a copy or a direct result of the target, such as an ID, a total that contains it, or a value recorded after it. Done when the user has named the target.
3. **Run.** `scripts/run_auto.py <data> <target> --exclude a,b` to use every other column except `a` and `b`, or `scripts/run_auto.py <data> <target> a,b,c` to use only `a`, `b` and `c`. Add `--out <path>` to save the report somewhere else. Done when the output ends with `ANALYSIS COMPLETE!` and a report path.
4. **Check the result before you report it.** If the `explain-the-number` skill is installed (plugin installs list it as `al3xandr3-skills:explain-the-number`), load it. At minimum, check:
   - The quality label and the `!` warnings. `Weak Model`, `Overfitting` or `Not Measurable` means the factor ranking is not reliable. Say so first. A small test set (under 30 rows) makes test R² unstable.
   - A single factor with most of the impact. It often means leakage: a column that contains the answer.
   - Time-ordered or repeated-entity rows (the same customer many times). The split is random, so test R² is optimistic.
   - SHAP shows what the model relies on, not cause. Say "the model relies on", not "X causes".
5. **Report** in chat: dataset, target, rows used, test R² and quality label, the top 3 factors with their explanation, any warning from step 4, and the report path.

## What the script does

Preprocessing rules, model settings, quality thresholds, and the slide list are in [references/method.md](references/method.md). Read it when the user asks how a number was produced, or when a result looks wrong.

## When it fails

Install and version errors: see [references/troubleshooting.md](references/troubleshooting.md).
