---
name: regression-drivers-report
description: "Find which columns drive a numeric target in a CSV or TSV file and build a PowerPoint report: LightGBM regression, SHAP factor ranking, actual vs predicted chart. Use when the user wants to know what drives, explains, or predicts a number in tabular data (price, cost, revenue, duration, score), asks for a regression or key-driver analysis of a CSV, or wants a slide deck of model results."
license: MIT
compatibility: "Needs Python 3.11+ and uv (or pip). Installs pandas, scikit-learn, LightGBM, SHAP, matplotlib, plotly, kaleido and python-pptx. Kaleido needs Chrome or Chromium to save the chart image."
---

# Regression drivers report

Answer "what drives this number?" for one CSV or TSV file. The script trains a LightGBM regression, ranks the factors with SHAP, and writes a 5 to 6 slide PowerPoint next to the input file. You pick the target with the user, run the script, and explain the result honestly.

All paths below are relative to this skill's folder. Run every command with `uv run --with-requirements requirements.txt python scripts/run_auto.py ...` (or install `requirements.txt` with pip first and use `python scripts/run_auto.py ...`). The first run installs the packages, which takes a minute or two.

## Steps

1. **Check the file.** It must be CSV or TSV, with at least 30 rows, one numeric target column with 3 or more distinct values, and at least one other column. Done when the file passes or you have told the user which rule it fails.
2. **Get the target.** Run `scripts/run_auto.py <data>` with no target. It prints the row count, the suggested targets by variance, and every column with its type. Ask the user which column is the target and which columns to leave out (default: use all the others). Leave out columns that are a copy or a direct result of the target, such as an ID, a total that contains it, or a value recorded after it. Done when the user has named the target.
3. **Run.** `scripts/run_auto.py <data> <target> [feature1,feature2,...]`. Omit the feature list to use every column except the target. Done when the output ends with `ANALYSIS COMPLETE!` and a report path.
4. **Check the result before you report it.** If the `explain-the-number` skill is installed, call the Skill tool with "explain-the-number". At minimum, check:
   - The quality label. `Weak Model` or `Overfitting` means the factor ranking is not reliable. Say so first.
   - A single factor with most of the impact. It often means leakage: a feature that contains the answer.
   - SHAP shows association inside the model, not cause. Say "the model relies on", not "X causes".
5. **Report** in chat: dataset, target, rows used, test R² and quality label, the top 3 factors with direction, any warning from step 4, and the report path.

## What the script does

Preprocessing rules, model settings, quality thresholds, and the slide list are in [references/method.md](references/method.md). Read it when the user asks how a number was produced, or when a result looks wrong.

## When it fails

Install and version errors (SHAP on new Python, pandas 3 string columns, Kaleido and Chrome): see [references/troubleshooting.md](references/troubleshooting.md).
