"""
Run the regression drivers analysis without prompts.

    python run_auto.py DATA                         list the columns and candidate targets
    python run_auto.py DATA TARGET                  use every other column as a feature
    python run_auto.py DATA TARGET a,b,c            use only these features
    python run_auto.py DATA TARGET --exclude id,x   use every other column except these
"""
import argparse
import sys
from pathlib import Path

from pipeline import RegressionPipeline, fmt_impact, fmt_r2, looks_like_row_id


def split_names(text):
    return [n.strip() for n in text.split(",") if n.strip()] if text else []


def heading(title):
    print(f"\n{'=' * 60}\n{title}\n{'=' * 60}")


def run_regression(data_path, target=None, features=None, exclude=None, out=None):
    output_path = Path(out) if out else Path(data_path).with_name(f"{Path(data_path).stem}_regression_report.pptx")
    if output_path.suffix.lower() != ".pptx":
        raise ValueError(f"--out must end in .pptx: {output_path}")
    # A .pptx name can still be a symlink or hard link to the data file.
    if output_path.exists() and Path(data_path).exists() and output_path.samefile(data_path):
        raise ValueError(f"--out points at the data file itself: {output_path}")
    pipeline = RegressionPipeline(data_path)

    heading("STEP 1: Loading Data")
    info = pipeline.load_and_validate()
    data = pipeline.data
    print(f"Dataset: {Path(data_path).name}")
    print(f"- Rows: {info['rows']:,}")
    print(f"- Columns: {info['columns']}")
    print(f"- Missing values: {info['missing']:,}")

    if target is None:
        print("\nCandidate targets (numeric, 3+ distinct values, not a row ID):")
        for col in info["candidate_targets"]:
            print(f"  - {col}")
        print("\nAll columns:")
        for col in data.columns:
            note = " (looks like a row ID)" if looks_like_row_id(data[col]) else ""
            print(f"  - {col} ({data[col].dtype}, {data[col].nunique():,} distinct){note}")
        print("\nRe-run with a target column.")
        return {"status": "need_input", "info": info, "columns": list(data.columns)}

    if features is not None and exclude:
        raise ValueError("Give a feature list or --exclude, not both.")
    unknown = [c for c in [target, *(features or []), *(exclude or [])] if c not in data.columns]
    if unknown:
        raise ValueError(f"Columns not found: {', '.join(unknown)}")
    if features is None:
        features = [c for c in data.columns if c != target and c not in (exclude or [])]

    heading("STEP 2: Configuration")
    print(f"Target: {target}")
    print(f"Features: {', '.join(features)}")

    heading("STEP 3: Preprocessing")
    pipeline.auto_preprocess(target, features)

    heading("STEP 4: Training Model")
    pipeline.train_model()
    for line in pipeline.results["preprocessing_log"]:
        print(f"  - {line}")
    print(f"Rows used: {pipeline.results['final_rows']:,}")

    heading("STEP 5: Evaluation")
    m = pipeline.evaluate()
    print(f"Test rows: {m['n_test']}")
    print(f"R2 train / val / test: {fmt_r2(m['r2_train'])} / {fmt_r2(m['r2_val'])} / {fmt_r2(m['r2_test'])}")
    print(f"Test RMSE: {m['rmse_test']:,.2f}   Test MAE: {m['mae_test']:,.2f}")
    print(f"Quality: {m['quality']}")
    warnings = pipeline.get_model_warnings()
    for w in warnings:
        print(f"  ! {w.replace('R²', 'R2')}")
    print("  ! Rows were split at random: for time-ordered or repeated-entity data, test R2 is optimistic.")

    heading("STEP 6: Key Factors")
    factors = pipeline.get_top_factors(5)
    if not factors:
        print("No column moves the model's predictions.")
    else:
        print(f"Impact = mean |SHAP| over all {pipeline.results['final_rows']:,} rows, in {factors[0]['units']}")
    for i, f in enumerate(factors, 1):
        print(f"  {i}. {f['name']} (impact: {fmt_impact(f['impact'])})")
        print(f"     {f['explanation']}")

    heading("STEP 7: Generating Report")
    pipeline.create_powerpoint(str(output_path))
    print(f"Report saved: {output_path}")

    heading("ANALYSIS COMPLETE!")
    print(f"Target: {target}   Rows: {pipeline.results['final_rows']:,}")
    print(f"Test R2: {fmt_r2(m['r2_test'])} ({m['quality']})")
    print("Top factors:")
    for i, f in enumerate(factors[:3], 1):
        print(f"  {i}. {f['name']}: {f['explanation']}")
    print(f"Report: {output_path}")

    return {"status": "success", "metrics": m, "top_factors": factors, "warnings": warnings,
            "output_path": str(output_path), "target": target, "features": features}


def main():
    parser = argparse.ArgumentParser(description="What drives a numeric column in a CSV/TSV file?")
    parser.add_argument("data", help="CSV or TSV file")
    parser.add_argument("target", nargs="?", help="numeric column to explain; omit to list columns")
    parser.add_argument("features", nargs="?", help="comma-separated feature columns (default: all others)")
    parser.add_argument("--exclude", help="comma-separated columns to leave out")
    parser.add_argument("--out", help="report path (default: <data>_regression_report.pptx next to the data)")
    args = parser.parse_args()
    try:
        run_regression(args.data, args.target,
                       split_names(args.features) if args.features else None,
                       split_names(args.exclude), args.out)
    except (ValueError, FileNotFoundError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
