## What it does

`regression-drivers-report` answers "what drives this number?" for a CSV or TSV file. You name the target column (price, cost, revenue, duration, score). The skill trains a LightGBM regression, ranks the top 5 input columns by SHAP impact, and writes a 5 to 6 slide PowerPoint next to your file: summary, model quality, top factors, actual vs predicted chart, SHAP plot, and warnings.

It reports honestly. Every result gets a quality label (Good Fit, Moderate Fit, Weak Model, Overfitting, Not Measurable), small test sets are flagged, and the agent checks for leakage and says "the model relies on", never "X causes".

## When to reach for it

Type `/regression-drivers-report`, or the agent reaches for it automatically when you ask what drives or predicts a number in tabular data, or ask for a key-driver or regression analysis of a CSV.

## Prerequisites

Python 3.11 or later and [uv](https://docs.astral.sh/uv/) (or pip). The first run installs pandas, scikit-learn, LightGBM, matplotlib, Pillow and python-pptx.

## How it works

1. The agent lists the columns and candidate targets; you pick the target and any columns to leave out.
2. Preprocessing is automatic and logged: rows without a target are dropped, a skewed target is modeled on a log scale (metrics stay in its own units), text columns become one 0/1 column per value.
3. 70/15/15 train, validation and test split. Each text column gets one impact, not one per value.

Every rule and threshold is in [references/method.md](../../skills/data/regression-drivers-report/references/method.md).

## Common questions

**Does a top factor cause the target?**
No. SHAP shows what the model relies on. A factor can be a proxy for something else, or a leak: a column that contains the answer. The agent flags a single factor with most of the impact as a possible leak.

**My data is a time series. Is the split right?**
No. Rows are split at random, so the model sees the future during training. Treat the result as optimistic. The same holds when one customer or item appears in many rows.

## It's working if

- You get a `.pptx` next to your data, and the chat summary matches slide 1.
- Weak or overfit models are called out first, not buried.
- Directions make sense for factors you know (for example, age raises medical cost).
