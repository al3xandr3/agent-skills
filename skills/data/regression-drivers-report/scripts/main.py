"""
Auto-Regression Analysis - Main Entry Point
Run: python main.py <path_to_csv>
"""
import sys
from pathlib import Path
from pipeline import RegressionPipeline


def main():
    if len(sys.argv) < 2:
        print("Usage: python main.py <path_to_csv>")
        print("Example: python main.py Medical_Cost.csv")
        sys.exit(1)

    data_path = sys.argv[1]

    if not Path(data_path).exists():
        print(f"Error: File not found: {data_path}")
        sys.exit(1)

    pipeline = RegressionPipeline(data_path)

    # Step 1: Load and validate
    print("="*60)
    print("STEP 1: Loading Data")
    print("="*60)
    info = pipeline.load_and_validate()

    print(f"\nDataset Preview:")
    print(f"- Rows: {info['rows']:,}")
    print(f"- Columns: {info['columns']}")
    print(f"- Missing values: {info['missing']}")
    print(f"\nFirst 5 rows:")
    print(info['preview'])

    print(f"\nTop suggested target columns:")
    for i, (col, var) in enumerate(info['suggested_targets'], 1):
        print(f"  {i}. {col} (variance: {var:.2e})")

    print(f"\n{'='*60}")
    print("Available columns:")
    for col in pipeline.data.columns:
        dtype = pipeline.data[col].dtype
        nunique = pipeline.data[col].nunique()
        print(f"  - {col} ({dtype}, {nunique} unique values)")

    # Step 2: Get target column from user
    print(f"\n{'='*60}")
    print("STEP 2: Select Target Column")
    print(f"{'='*60}")
    target = input("Enter target column name: ").strip()

    if target not in pipeline.data.columns:
        print(f"Error: Column '{target}' not found in dataset.")
        sys.exit(1)

    # Step 3: Get features
    all_features = [col for col in pipeline.data.columns if col != target]
    print(f"\n{'='*60}")
    print("STEP 3: Select Features")
    print(f"{'='*60}")
    print(f"Available features: {', '.join(all_features)}")
    feature_input = input("Enter features (comma-separated) or 'all' for all features: ").strip()

    if feature_input.lower() == 'all':
        features = all_features
    else:
        features = [f.strip() for f in feature_input.split(',')]
        # Validate features
        invalid = [f for f in features if f not in pipeline.data.columns]
        if invalid:
            print(f"Error: Invalid columns: {', '.join(invalid)}")
            sys.exit(1)

    print(f"\nTarget: {target}")
    print(f"Features: {', '.join(features)}")

    # Step 4: Preprocessing
    print(f"\n{'='*60}")
    print(f"STEP 4: Preprocessing")
    print(f"{'='*60}")
    print("Applying automatic preprocessing...")
    try:
        data = pipeline.auto_preprocess(target, features)
    except Exception as e:
        print(f"Error during preprocessing: {e}")
        sys.exit(1)

    if pipeline.results['preprocessing_log']:
        for log in pipeline.results['preprocessing_log']:
            print(f"  - {log}")
    else:
        print("  - No preprocessing needed")

    print(f"\nFinal dataset: {pipeline.results['final_rows']:,} rows")

    # Step 5: Train model
    print(f"\n{'='*60}")
    print(f"STEP 5: Training LightGBM Model")
    print(f"{'='*60}")
    print("Training with early stopping...")
    try:
        model = pipeline.train_model()
        print("  [OK] Model trained successfully!")
    except Exception as e:
        print(f"Error during training: {e}")
        sys.exit(1)

    # Step 6: Evaluate
    print(f"\n{'='*60}")
    print(f"STEP 6: Model Evaluation")
    print(f"{'='*60}")
    metrics = pipeline.evaluate()

    print(f"\nPerformance Metrics:")
    print(f"  Train R2: {metrics['r2_train']:.3f}")
    print(f"  Val R2:   {metrics['r2_val']:.3f}")
    print(f"  Test R2:  {metrics['r2_test']:.3f}")
    print(f"  Test RMSE: {metrics['rmse_test']:,.2f}")
    print(f"  Test MAE:  {metrics['mae_test']:,.2f}")
    print(f"\n  Quality: {metrics['quality']}")

    # Step 7: Top factors
    print(f"\n{'='*60}")
    print(f"STEP 7: Key Factors Analysis")
    print(f"{'='*60}")
    top_factors = pipeline.get_top_factors(5)

    print(f"\nTop 5 Factors Driving Predictions:")
    for i, factor in enumerate(top_factors, 1):
        print(f"\n  {i}. {factor['name']}")
        print(f"     Impact: {factor['impact']:.3f}")
        print(f"     {factor['explanation']}")

    # Step 8: Generate report
    print(f"\n{'='*60}")
    print(f"STEP 8: Generating PowerPoint Report")
    print(f"{'='*60}")
    print("Creating plots and slides...")

    output_filename = f"{Path(data_path).stem}_regression_report.pptx"
    output_path = Path(data_path).parent / output_filename

    try:
        pipeline.create_powerpoint(str(output_path))
        print(f"\n  [OK] Report saved: {output_path}")
    except Exception as e:
        print(f"Error generating report: {e}")
        sys.exit(1)

    # Summary
    print(f"\n{'='*60}")
    print(f"ANALYSIS COMPLETE!")
    print(f"{'='*60}")
    print(f"\nDataset: {Path(data_path).name}")
    print(f"Target: {target}")
    print(f"Rows: {pipeline.results['final_rows']:,}")
    print(f"Test R2: {metrics['r2_test']:.3f} ({metrics['quality']})")
    print(f"\nTop 3 Factors:")
    for i, factor in enumerate(top_factors[:3], 1):
        impact_str = f"{factor['impact']:.3f}"
        print(f"  {i}. {factor['name']} - {factor['direction']} predictions (Impact: {impact_str})")

    print(f"\nReport: {output_path.name}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
