# Troubleshooting

## Packages will not install

- Use a fresh environment: `uv run --with-requirements requirements.txt ...` builds one per run and caches it. With pip, create a virtual environment and run `python -m pip install -r requirements.txt`.
- `requirements.txt` sets the minimum versions. pandas 3 and scikit-learn 1.8 need Python 3.11 or later.
- uv fails with a TLS or certificate error behind a corporate proxy: run `uv` with `--native-tls`, or use the pip route.

## `Error: Columns not found` or `not numeric`

Column names are case-sensitive and must match the header exactly. Run `scripts/run_auto.py <data>` without a target to print them. A numeric column read as text (for example `1,234` with a thousands separator, or a currency sign) is not numeric to pandas: clean the column first.

## A semicolon-separated CSV loads as one column

The script reads `.csv` files with commas and `.tsv` files with tabs. Save a semicolon file as TSV, or convert it with `pandas.read_csv(path, sep=";").to_csv(new_path, index=False)`.

## `UnicodeEncodeError` in a Windows console

The script prints ASCII except for column names and values from your data. If one holds characters the console code page cannot show, set `PYTHONIOENCODING=utf-8` before running.

## Check the install

```bash
uv run --with-requirements requirements.txt python -c "import pandas, sklearn, lightgbm, matplotlib, PIL, pptx; print('ok')"
```
