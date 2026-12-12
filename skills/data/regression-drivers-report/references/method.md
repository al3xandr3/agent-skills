# Method

What `scripts/pipeline.py` does, in order. Every rule here is applied automatically and logged in the script output and on slide 2.

## Load

- CSV (comma) or TSV (tab). Malformed lines are skipped with a warning.
- Stops if the file has fewer than 30 rows.
- Candidate targets: numeric columns with 3 or more distinct values, in file order. Integer columns that count up with a new value on every row are treated as row IDs and left off the list.

## Preprocess

1. Keep only the target and the chosen features. Drop rows with a missing target. Stop if fewer than 30 rows are left.
2. Numeric features are used as they are. Missing values stay missing: LightGBM learns which side of a split they go to. No transforms and no outlier removal: tree splits do not change under monotonic transforms, and dropping rows on a feature rule changes who the result describes.
3. Text features become one 0/1 column per value (full one-hot, no baseline dropped). Missing text becomes its own value, `(missing)`. A text column with more than 20 values keeps the 20 most common and groups the rest as `(other)`. A text column with a different value on every row is left out as an ID or free text.
4. The model sees the columns as `f0`, `f1`, ...: LightGBM rejects column names with characters such as `[`, `]`, `{`, `"` or `:`. Every output uses the original names.

## Model

- Split: 70% train, 15% validation, 15% test, `random_state=42`. Rows are split at random, so time-ordered data leaks the future into training, and the same customer can appear in train and test.
- Target: if its skewness on the training rows is above 1.5 and every target value is 0 or more, the model learns `log(target + 1)`. Predictions are converted back with `exp(x) - 1`, which estimates a typical value rather than the mean.
- LightGBM regressor: `num_leaves=31`, `learning_rate=0.05`, `colsample_bytree=0.9`, up to 1000 trees, early stopping after 50 rounds without improvement on the validation set (on the scale the model learns). `min_child_samples` is 20, lowered to a tenth of the training rows (at least 2) on small files so the trees can split at all.
- Metrics: R², RMSE and MAE on train, validation and test; RMSE and MAE are always in the target's own units. R² is shown as n/a when every row in a split has the same target value.

## Quality label

Checked in this order:

| Label | Rule |
|---|---|
| Not Measurable | train or test R² cannot be computed |
| Overfitting | train R² minus test R² is above 0.15 |
| Weak Model | test R² below 0.3 |
| Good Fit | test R² 0.7 or more |
| Moderate Fit | everything else |

## Factors

- SHAP values: exact TreeSHAP from LightGBM (`predict(pred_contrib=True)`), on all rows, training rows included. The ranking describes what the fitted model relies on; test R² is the held-out evidence that the model is worth describing. Each row's values plus the base value add up to that row's raw prediction.
- One factor per input column. For a text column, the SHAP values of its 0/1 columns are summed per row ("summed dummy SHAP"). This keeps the total exact, but it is not the same as SHAP computed with the whole column as one player.
- Impact: mean absolute SHAP value, in the target's units, or in `log(target + 1)` when the target was log-transformed. Columns the model never uses (impact 0) are left out, so the list can have fewer than 5 entries, or none.
- Direction, numeric column: the sign of the correlation between the column's values and its SHAP values, over rows where the value is present. A 0/1 column reads "Rows with X = 1 have higher (or lower) predictions".
- Direction, text column: the values with the highest and lowest average SHAP (signed, in impact units), among values with at least 5 rows, with their row counts. This is the column's average push on the prediction, not the average prediction for those rows; both can be above zero.

## Warnings (slide 6, only when there are any)

- Test set under 30 rows.
- R² not measurable, overfitting, or weak predictive power (same rules as the quality label).
- Residual skewness above 1 in absolute value, on the scale the model learns.
- More than 2% of test residuals beyond 3 standard deviations.

The CLI always adds the random-split limit; slide 2 lists it under the preprocessing steps.

## Slides

1. Executive summary: dataset, rows, test R² with test row count, quality, top factor.
2. Model performance: train, validation and test metrics, the preprocessing log, and the random-split limit.
3. Top 5 factors with explanation and impact.
4. Actual vs predicted scatter on the test set, with a perfect-prediction line.
5. SHAP strip plot: one row per factor (up to 10), one dot per data row; numeric columns colored from low (blue) to high (red), text columns grey. Skipped when no factor has impact.
6. Recommendations: the warnings above.

The report is saved next to the input file as `<file name>_regression_report.pptx`, or at `--out`.
