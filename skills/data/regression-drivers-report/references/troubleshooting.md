# Troubleshooting

## Packages will not install

- Use a fresh environment: `uv run --with-requirements requirements.txt ...` builds one per run and caches it. With pip, create a virtual environment and run `python -m pip install -r requirements.txt`.
- `requirements.txt` sets the minimum versions. pandas 3 needs Python 3.11 or later.

## SHAP refuses to install on Python 3.10 or later

Old SHAP versions pin `numba` and `llvmlite` builds that only support Python 3.9 and earlier. Use `shap>=0.50.0` (already in `requirements.txt`).

## `ValueError: pandas dtypes must be int, float or bool`

LightGBM 4 rejects pandas text columns. The pipeline one-hot encodes every object or string column, including the pandas 3 `str` dtype. If you see this error, a text column reached the model without encoding: check that it is listed among the features, not mixed into the target.

## The chart image fails to save (Kaleido)

Plotly saves the actual vs predicted chart through Kaleido. Kaleido 1.x drives a Chrome or Chromium browser. If none is installed, run `plotly_get_chrome` (installed with plotly) or `python -c "import kaleido; kaleido.get_chrome_sync()"`, then run the report again.

## `UnicodeEncodeError` in a Windows console

The scripts print ASCII only. If a column name holds characters the console code page cannot show, set `PYTHONIOENCODING=utf-8` before running.

## Check the install

```bash
uv run --with-requirements requirements.txt python -c "import pandas, sklearn, lightgbm, shap, plotly, pptx; print('ok')"
```
