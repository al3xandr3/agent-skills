# Method

What `scripts/pipeline.py` does, in order. Every rule here is applied automatically and logged in the script output and on slide 2.

## Load

- CSV (comma) or TSV (tab). Bad lines are skipped.
- Stops if the file has fewer than 30 rows.
- Suggested targets: the 3 numeric columns with 3 or more distinct values and the highest variance. Variance depends on units, so treat the list as a hint, not a recommendation.

## Preprocess

1. Keep only the target and the chosen features. Drop every row with a missing value in any of them.
2. Log-transform the target as `log(y + 1)` when its skewness is above 1.5 and its minimum is 0 or more. When this happens, R², RMSE and MAE are on the log scale, not in the target's own units.
3. Log-transform each numeric feature the same way, with the same rule.
4. Outliers: for each numeric feature, count values more than 3 standard deviations from the mean. If more than 5% of rows are outside, drop the rows above the feature's 99th percentile.
5. Text columns are one-hot encoded with `drop_first=True`. A column such as `smoker` becomes `smoker_yes` (0 or 1), and the first category is the baseline.

## Model

- LightGBM regressor: `num_leaves=31`, `learning_rate=0.05`, `feature_fraction=0.9`, up to 200 trees, early stopping after 15 rounds without improvement on the validation set.
- Split: 70% train, 15% validation, 15% test, `random_state=42`. Rows are split at random, so time-ordered data leaks the future into training.
- Metrics: R², RMSE and MAE on train, validation and test.

## Quality label

Checked in this order:

| Label | Rule |
|---|---|
| Overfitting | train R² minus test R² is above 0.15 |
| Weak Model | test R² below 0.3 |
| Good Fit | test R² 0.7 or more |
| Moderate Fit | everything else |

## Factors

- Impact: mean absolute SHAP value on the test set (TreeExplainer), top 5.
- Direction: the sign of the correlation between a feature's values and its SHAP values. For a 0/1 column it says whether rows with the category have higher or lower predictions than the baseline.
- If SHAP fails, the script falls back to LightGBM's split-count importance and the direction is "affects". Say so when you report.

## Warnings (slide 6, only when there are any)

- Overfitting or weak predictive power (same rules as the quality label).
- Residual skewness above 1 in absolute value.
- More than 2% of test residuals beyond 3 standard deviations.

## Slides

1. Executive summary: dataset, rows, test R², quality, top factor.
2. Model performance: train, validation and test metrics, and the preprocessing log.
3. Top 5 factors with impact and direction.
4. Actual vs predicted scatter on the test set, with a perfect-prediction line.
5. SHAP summary plot.
6. Recommendations: the warnings above.

The report is saved next to the input file as `<file name>_regression_report.pptx`.
