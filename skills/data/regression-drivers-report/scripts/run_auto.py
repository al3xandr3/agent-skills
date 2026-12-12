"""
Non-interactive Auto-Regression Runner
Used by Claude to run analysis programmatically
"""
import sys
from pathlib import Path
from pipeline import RegressionPipeline


def run_regression(data_path: str, target: str = None, features: list = None):
    """
    Run regression analysis with optional pre-specified parameters.

    Args:
        data_path: Path to CSV/TSV file
        target: Target column name (if None, will return suggestions)
        features: List of feature columns (if None, will use all except target)

    Returns:
        dict: Results including metrics, factors, and output path
    """
    pipeline = RegressionPipeline(data_path)

    # Load and validate
    print("="*60)
    print("STEP 1: Loading Data")
    print("="*60)
    info = pipeline.load_and_validate()

    print(f"\nDataset: {Path(data_path).name}")
    print(f"- Rows: {info['rows']:,}")
    print(f"- Columns: {info['columns']}")
    print(f"- Missing values: {info['missing']}")

    # If no target specified, show suggestions and return
    if target is None:
        print(f"\nTop suggested target columns:")
        for i, (col, var) in enumerate(info['suggested_targets'], 1):
            print(f"  {i}. {col} (variance: {var:.2e})")

        print(f"\nAvailable columns:")
        for col in pipeline.data.columns:
            dtype = pipeline.data[col].dtype
            nunique = pipeline.data[col].nunique()
            print(f"  - {col} ({dtype}, {nunique} unique values)")

        return {
            'status': 'need_input',
            'info': info,
            'columns': list(pipeline.data.columns),
            'suggested_targets': info['suggested_targets']
        }

    # Validate target
    if target not in pipeline.data.columns:
        raise ValueError(f"Target column '{target}' not found in dataset.")

    # Set features
    if features is None:
        features = [col for col in pipeline.data.columns if col != target]

    print(f"\n{'='*60}")
    print(f"STEP 2: Configuration")
    print(f"{'='*60}")
    print(f"Target: {target}")
    print(f"Features: {', '.join(features)}")

    # Preprocessing
    print(f"\n{'='*60}")
    print(f"STEP 3: Preprocessing")
    print(f"{'='*60}")
    data = pipeline.auto_preprocess(target, features)

    if pipeline.results['preprocessing_log']:
        for log in pipeline.results['preprocessing_log']:
            print(f"  - {log}")

    print(f"\nFinal dataset: {pipeline.results['final_rows']:,} rows")

    # Train
    print(f"\n{'='*60}")
    print(f"STEP 4: Training Model")
    print(f"{'='*60}")
    model = pipeline.train_model()
    print("  [OK] Model trained!")

    # Evaluate
    print(f"\n{'='*60}")
    print(f"STEP 5: Evaluation")
    print(f"{'='*60}")
    metrics = pipeline.evaluate()

    print(f"\nMetrics:")
    print(f"  Test R2: {metrics['r2_test']:.3f}")
    print(f"  Quality: {metrics['quality']}")

    # Key factors
    print(f"\n{'='*60}")
    print(f"STEP 6: Key Factors")
    print(f"{'='*60}")
    top_factors = pipeline.get_top_factors(5)

    print(f"\nTop 5 Factors:")
    for i, factor in enumerate(top_factors, 1):
        print(f"  {i}. {factor['name']} (Impact: {factor['impact']:.3f})")
        print(f"     {factor['explanation']}")

    # Generate report
    print(f"\n{'='*60}")
    print(f"STEP 7: Generating Report")
    print(f"{'='*60}")

    output_filename = f"{Path(data_path).stem}_regression_report.pptx"
    output_path = Path(data_path).parent / output_filename

    pipeline.create_powerpoint(str(output_path))
    print(f"  [OK] Report saved: {output_path}")

    # Final summary
    print(f"\n{'='*60}")
    print(f"ANALYSIS COMPLETE!")
    print(f"{'='*60}")
    print(f"\nDataset: {Path(data_path).name}")
    print(f"Target: {target}")
    print(f"Test R2: {metrics['r2_test']:.3f} ({metrics['quality']})")
    print(f"\nTop 3 Factors:")
    for i, factor in enumerate(top_factors[:3], 1):
        print(f"  {i}. {factor['name']} - {factor['direction']} predictions")
    print(f"\nReport: {output_path.name}")
    print(f"{'='*60}\n")

    return {
        'status': 'success',
        'metrics': metrics,
        'top_factors': top_factors,
        'output_path': str(output_path),
        'target': target,
        'features': features
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python run_auto.py <data_path> [target] [feature1,feature2,...]")
        sys.exit(1)

    data_path = sys.argv[1]
    target = sys.argv[2] if len(sys.argv) > 2 else None
    features = sys.argv[3].split(',') if len(sys.argv) > 3 else None

    result = run_regression(data_path, target, features)

    if result['status'] == 'need_input':
        print("\nPlease re-run with target column specified.")
        sys.exit(0)
