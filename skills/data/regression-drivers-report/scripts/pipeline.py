"""
Regression drivers pipeline: LightGBM regression, SHAP factor ranking,
and a PowerPoint report.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import warnings
from typing import Dict, List, Tuple, Optional
import tempfile
import re
from datetime import datetime

from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
from lightgbm import LGBMRegressor
import lightgbm as lgb
import shap
import matplotlib.pyplot as plt
import plotly.graph_objects as go
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor

warnings.filterwarnings('ignore')


class RegressionPipeline:
    """Main pipeline for automated regression analysis."""

    def __init__(self, data_path: str):
        """Initialize pipeline with data path."""
        self.data_path = Path(data_path)
        self.data = None
        self.model = None
        self.results = {}
        self.temp_dir = tempfile.mkdtemp()

        if not self.data_path.exists():
            raise FileNotFoundError(f"File not found: {data_path}")

    def load_and_validate(self) -> Dict:
        """Load data and return preview + suggested targets."""
        # Determine file type and load
        if self.data_path.suffix.lower() == '.csv':
            self.data = pd.read_csv(self.data_path, sep=',', on_bad_lines='skip')
        elif self.data_path.suffix.lower() == '.tsv':
            self.data = pd.read_csv(self.data_path, sep='\t', on_bad_lines='skip')
        else:
            raise ValueError(f"Unsupported file format: {self.data_path.suffix}. Use CSV or TSV.")

        # Validate minimum size
        if len(self.data) < 30:
            raise ValueError(f"Dataset too small: {len(self.data)} rows. Need at least 30 rows for regression.")

        # Analyze data
        info = {
            'rows': len(self.data),
            'columns': len(self.data.columns),
            'missing': self.data.isna().sum().sum(),
            'preview': self.data.head(),
            'suggested_targets': self._suggest_target_columns()
        }

        return info

    def _suggest_target_columns(self) -> List[Tuple[str, float]]:
        """Suggest target columns based on variance and type."""
        numeric_cols = self.data.select_dtypes(include=[np.number]).columns
        suggestions = []

        for col in numeric_cols:
            # Check if numeric and has variance
            if self.data[col].nunique() >= 3:
                variance = self.data[col].var()
                suggestions.append((col, variance))

        # Sort by variance (columns with more variance are better targets)
        suggestions.sort(key=lambda x: x[1], reverse=True)
        return suggestions[:3]

    def auto_preprocess(self, target: str, features: List[str]) -> pd.DataFrame:
        """Apply automatic preprocessing with smart defaults."""
        # Validate target
        if target not in self.data.columns:
            raise ValueError(f"Target column '{target}' not found in dataset.")

        if not pd.api.types.is_numeric_dtype(self.data[target]):
            raise ValueError(
                f"Target column '{target}' is not numeric (type: {self.data[target].dtype}). "
                f"For regression, please select a numeric column."
            )

        if self.data[target].nunique() < 3:
            raise ValueError(
                f"Target column '{target}' has only {self.data[target].nunique()} unique values. "
                f"Need at least 3 unique values for regression."
            )

        # Validate features
        if len(features) == 0:
            raise ValueError("At least 1 feature column must be selected.")

        # Select columns
        selected_cols = [target] + features
        data_subset = self.data[selected_cols].copy()

        # Remove missing values
        initial_rows = len(data_subset)
        data_subset = data_subset.dropna()
        removed_rows = initial_rows - len(data_subset)

        preprocessing_log = []
        if removed_rows > 0:
            preprocessing_log.append(f"Removed {removed_rows} rows with missing values")

        # Auto log-transform target if skewed
        target_skew = data_subset[target].skew()
        if target_skew > 1.5 and data_subset[target].min() >= 0:
            data_subset[target] = np.log(data_subset[target] + 1)
            preprocessing_log.append(f"Applied log transform to target '{target}' (skewness: {target_skew:.2f})")
            self.results['target_log_transformed'] = True
        else:
            self.results['target_log_transformed'] = False

        # Auto log-transform skewed features
        numeric_features = [f for f in features if pd.api.types.is_numeric_dtype(data_subset[f])]
        for feat in numeric_features:
            if data_subset[feat].min() >= 0:
                skew_val = data_subset[feat].skew()
                if skew_val > 1.5:
                    data_subset[feat] = np.log(data_subset[feat] + 1)
                    preprocessing_log.append(f"Applied log transform to '{feat}' (skewness: {skew_val:.2f})")

        # Auto remove outliers (>99th percentile) if significant
        for feat in numeric_features:
            mean_val = data_subset[feat].mean()
            std_val = data_subset[feat].std()
            if std_val > 0:
                outlier_mask = (data_subset[feat] < mean_val - 3*std_val) | (data_subset[feat] > mean_val + 3*std_val)
                outlier_pct = outlier_mask.sum() / len(data_subset) * 100

                if outlier_pct > 5:
                    # Remove values above 99th percentile
                    percentile_99 = np.percentile(data_subset[feat], 99)
                    before = len(data_subset)
                    data_subset = data_subset[data_subset[feat] <= percentile_99]
                    after = len(data_subset)
                    if before - after > 0:
                        preprocessing_log.append(f"Removed {before - after} outliers from '{feat}' (>{outlier_pct:.1f}% outliers)")

        # Identify categorical features (support pandas 3.0 str dtype)
        cat_features = [f for f in features if f in data_subset.columns and
                       (pd.api.types.is_object_dtype(data_subset[f]) or
                        pd.api.types.is_string_dtype(data_subset[f]))]

        if cat_features:
            preprocessing_log.append(f"Categorical features detected: {', '.join(cat_features)}")
            # One-hot encode categorical features (LightGBM 4.x compatibility)
            # Keep target column separate during encoding
            target_data = data_subset[target].copy()
            data_subset = data_subset.drop(target, axis=1)
            data_subset = pd.get_dummies(data_subset, columns=cat_features, drop_first=True)
            data_subset[target] = target_data
            preprocessing_log.append(f"One-hot encoded categorical features")

        self.preprocessed_data = data_subset
        self.target_col = target
        self.feature_cols = [f for f in data_subset.columns if f != target]
        self.cat_features = cat_features
        self.results['preprocessing_log'] = preprocessing_log
        self.results['final_rows'] = len(data_subset)
        self.results['n_features'] = len(features)

        return data_subset

    def train_model(self) -> LGBMRegressor:
        """Train LightGBM with early stopping."""
        y = self.preprocessed_data[self.target_col]
        X = self.preprocessed_data.drop(self.target_col, axis=1)

        # Split data: 70/15/15
        X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.30, random_state=42)
        X_val, X_test, y_val, y_test = train_test_split(X_temp, y_temp, test_size=0.50, random_state=42)

        # Train model
        self.model = LGBMRegressor(
            objective='regression',
            metric='rmse',
            boosting_type='gbdt',
            num_leaves=31,
            learning_rate=0.05,
            feature_fraction=0.9,
            n_estimators=200,
            verbose=-1
        )

        self.model.fit(
            X_train, y_train,
            eval_set=[(X_val, y_val)],
            callbacks=[lgb.early_stopping(stopping_rounds=15), lgb.log_evaluation(period=0)]
        )

        # Store splits for evaluation
        self.X_train, self.X_val, self.X_test = X_train, X_val, X_test
        self.y_train, self.y_val, self.y_test = y_train, y_val, y_test

        return self.model

    def evaluate(self) -> Dict:
        """Compute all metrics + diagnostics."""
        # Predictions
        y_pred_train = self.model.predict(self.X_train)
        y_pred_val = self.model.predict(self.X_val)
        y_pred_test = self.model.predict(self.X_test)

        # Metrics
        metrics = {
            'r2_train': r2_score(self.y_train, y_pred_train),
            'r2_val': r2_score(self.y_val, y_pred_val),
            'r2_test': r2_score(self.y_test, y_pred_test),
            'rmse_train': np.sqrt(mean_squared_error(self.y_train, y_pred_train)),
            'rmse_val': np.sqrt(mean_squared_error(self.y_val, y_pred_val)),
            'rmse_test': np.sqrt(mean_squared_error(self.y_test, y_pred_test)),
            'mae_train': mean_absolute_error(self.y_train, y_pred_train),
            'mae_val': mean_absolute_error(self.y_val, y_pred_val),
            'mae_test': mean_absolute_error(self.y_test, y_pred_test)
        }

        # Quality assessment
        r2_gap = metrics['r2_train'] - metrics['r2_test']
        if r2_gap > 0.15:
            quality = "Overfitting"
        elif metrics['r2_test'] < 0.3:
            quality = "Weak Model"
        elif metrics['r2_test'] >= 0.7:
            quality = "Good Fit"
        else:
            quality = "Moderate Fit"

        metrics['quality'] = quality
        metrics['predictions_test'] = y_pred_test

        self.results['metrics'] = metrics
        return metrics

    def get_model_warnings(self) -> List[str]:
        """Return list of issues and recommendations."""
        warnings = []
        metrics = self.results['metrics']

        r2_gap = metrics['r2_train'] - metrics['r2_test']
        if r2_gap > 0.15:
            warnings.append(f"Overfitting detected: Train R² ({metrics['r2_train']:.3f}) >> Test R² ({metrics['r2_test']:.3f})")
            warnings.append("Consider: Reducing model complexity or adding more data")

        if metrics['r2_test'] < 0.3:
            warnings.append(f"Weak predictive power: Test R² = {metrics['r2_test']:.3f}")
            warnings.append("Consider: Different features, more data, or different model type")

        # Residual analysis
        residuals = self.y_test.values - metrics['predictions_test']
        residual_skew = pd.Series(residuals).skew()

        if abs(residual_skew) > 1:
            direction = "positive" if residual_skew > 0 else "negative"
            warnings.append(f"Residuals show {direction} skew: Check for outliers or missing features")

        outlier_std = np.std(residuals)
        outlier_count = np.sum(np.abs(residuals) > 3 * outlier_std)
        outlier_pct = outlier_count / len(residuals) * 100
        if outlier_pct > 2:
            warnings.append(f"High prediction errors: {outlier_count} outliers ({outlier_pct:.1f}%)")

        return warnings

    def get_top_factors(self, n: int = 5) -> List[Dict]:
        """Extract top N factors from SHAP values."""
        try:
            # Compute SHAP values on test set
            explainer = shap.TreeExplainer(self.model)
            shap_values = explainer(self.X_test)

            # Calculate mean absolute SHAP value for each feature
            mean_abs_shap = np.abs(shap_values.values).mean(axis=0)
            feature_names = self.X_test.columns

            # Sort by importance
            indices = np.argsort(mean_abs_shap)[::-1][:n]

            factors = []
            for idx in indices:
                feat_name = feature_names[idx]
                impact = mean_abs_shap[idx]

                # Direction: does a higher feature value push the prediction up or down?
                # The sign of the correlation between the feature and its SHAP values answers
                # that. (The mean SHAP value does not: it is close to zero by construction.)
                values = self.X_test[feat_name].astype(float).to_numpy()
                col_shap = shap_values.values[:, idx]
                corr = np.corrcoef(values, col_shap)[0, 1] if values.std() > 0 and col_shap.std() > 0 else 0.0
                if corr > 0:
                    direction, verb, more = "increases", "increase", "higher"
                elif corr < 0:
                    direction, verb, more = "decreases", "decrease", "lower"
                else:
                    direction = verb = more = None

                # One-hot columns hold 0/1, so name the category instead of "higher values".
                if direction is None:
                    direction = "has no clear direction on"
                    explanation = f"{feat_name} has no clear one-way effect on predictions"
                elif set(np.unique(values)) <= {0.0, 1.0}:
                    explanation = f"Rows with {feat_name} = 1 have {more} predictions"
                else:
                    explanation = f"Higher {feat_name} values {verb} predictions"

                factors.append({
                    'name': feat_name,
                    'impact': float(impact),
                    'direction': direction,
                    'explanation': explanation
                })

            self.results['shap_values'] = shap_values
            return factors

        except Exception as e:
            # Fallback to native feature importance
            importance = self.model.feature_importances_
            feature_names = self.X_test.columns
            indices = np.argsort(importance)[::-1][:n]

            factors = []
            for idx in indices:
                factors.append({
                    'name': feature_names[idx],
                    'impact': float(importance[idx]),
                    'direction': 'affects',
                    'explanation': f"{feature_names[idx]} is important for predictions"
                })

            return factors

    def generate_plots(self) -> Dict[str, str]:
        """Create actual vs predicted + SHAP summary plots."""
        plots = {}

        # 1. Actual vs Predicted scatter plot
        fig = go.Figure()

        y_pred_test = self.results['metrics']['predictions_test']
        y_test = self.y_test.values

        fig.add_trace(go.Scatter(
            x=y_test,
            y=y_pred_test,
            mode='markers',
            marker=dict(color='#e85d04', size=8, opacity=0.6),
            name='Predictions'
        ))

        # Perfect prediction line
        min_val = min(y_test.min(), y_pred_test.min())
        max_val = max(y_test.max(), y_pred_test.max())
        fig.add_trace(go.Scatter(
            x=[min_val, max_val],
            y=[min_val, max_val],
            mode='lines',
            line=dict(color='#7a7a7a', dash='dash'),
            name='Perfect Prediction'
        ))

        fig.update_layout(
            paper_bgcolor='#ffffff',
            plot_bgcolor='#ffffff',
            xaxis_title="Actual",
            yaxis_title="Predicted",
            showlegend=False,
            xaxis=dict(gridcolor='#e8e8e8'),
            yaxis=dict(gridcolor='#e8e8e8'),
            width=800,
            height=500
        )

        scatter_path = Path(self.temp_dir) / "actual_vs_predicted.png"
        fig.write_image(str(scatter_path))
        plots['scatter'] = str(scatter_path)

        # 2. SHAP summary plot
        if 'shap_values' in self.results:
            plt.figure(figsize=(10, 6))
            shap.summary_plot(self.results['shap_values'], self.X_test, show=False)
            plt.tight_layout()
            shap_path = Path(self.temp_dir) / "shap_summary.png"
            plt.savefig(str(shap_path), dpi=150, bbox_inches='tight')
            plt.close()
            plots['shap'] = str(shap_path)

        return plots

    def create_powerpoint(self, output_path: str):
        """Generate 5-6 slide PowerPoint report."""
        plots = self.generate_plots()
        top_factors = self.get_top_factors(5)
        warnings = self.get_model_warnings()

        reporter = PowerPointReporter(
            results=self.results,
            plots=plots,
            top_factors=top_factors,
            warnings=warnings,
            data_path=self.data_path,
            target_col=self.target_col
        )

        reporter.save(output_path)


class PowerPointReporter:
    """Generate professional PowerPoint reports."""

    # Color scheme: orange accent on near-black text
    COLOR_ACCENT = RGBColor(232, 93, 4)  # #e85d04
    COLOR_TEXT = RGBColor(26, 26, 26)    # #1a1a1a
    COLOR_SECONDARY = RGBColor(74, 74, 74)  # #4a4a4a
    COLOR_MUTED = RGBColor(122, 122, 122)  # #7a7a7a

    def __init__(self, results: Dict, plots: Dict, top_factors: List[Dict],
                 warnings: List[str], data_path: Path, target_col: str):
        self.results = results
        self.plots = plots
        self.top_factors = top_factors
        self.warnings = warnings
        self.data_path = data_path
        self.target_col = target_col
        self.prs = Presentation()
        self.prs.slide_width = Inches(10)
        self.prs.slide_height = Inches(7.5)

    def _add_title_slide(self, slide, title: str, subtitle: str = None):
        """Add title to slide."""
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(1))
        title_frame = title_box.text_frame
        title_frame.text = title

        p = title_frame.paragraphs[0]
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT

        if subtitle:
            subtitle_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.2), Inches(9), Inches(0.5))
            subtitle_frame = subtitle_box.text_frame
            subtitle_frame.text = subtitle

            p = subtitle_frame.paragraphs[0]
            p.font.size = Pt(16)
            p.font.color.rgb = self.COLOR_SECONDARY

    def create_slide_1_summary(self):
        """Executive summary slide."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])  # Blank layout

        self._add_title_slide(slide, "Regression Analysis", "Executive Summary")

        # Key metrics
        metrics = self.results['metrics']

        content_text = f"""Dataset: {self.data_path.name}
Target: {self.target_col}
Rows: {self.results['final_rows']:,}
Features: {self.results.get('n_features', len(self.top_factors))}

Model Performance (Test Set)
R² Score: {metrics['r2_test']:.3f}
Quality: {metrics['quality']}

Top Factor: {self.top_factors[0]['name']}
Impact: {self.top_factors[0]['explanation']}

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}
"""

        text_box = slide.shapes.add_textbox(Inches(0.5), Inches(2.2), Inches(9), Inches(4.5))
        text_frame = text_box.text_frame
        text_frame.word_wrap = True
        text_frame.text = content_text

        for paragraph in text_frame.paragraphs:
            paragraph.font.size = Pt(14)
            paragraph.font.color.rgb = self.COLOR_SECONDARY

    def create_slide_2_metrics(self):
        """Model performance table."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])

        self._add_title_slide(slide, "Model Performance", "Train / Validation / Test Metrics")

        # Create table: 4 rows x 4 cols (header + 3 metrics)
        metrics = self.results['metrics']

        rows = 4
        cols = 4
        left = Inches(1)
        top = Inches(2.5)
        width = Inches(8)
        height = Inches(2.5)

        table = slide.shapes.add_table(rows, cols, left, top, width, height).table

        # Header row
        headers = ['Metric', 'Train', 'Validation', 'Test']
        for i, header in enumerate(headers):
            cell = table.cell(0, i)
            cell.text = header
            cell.text_frame.paragraphs[0].font.bold = True
            cell.text_frame.paragraphs[0].font.size = Pt(12)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(240, 240, 240)

        # Data rows
        data = [
            ['R²', f"{metrics['r2_train']:.3f}", f"{metrics['r2_val']:.3f}", f"{metrics['r2_test']:.3f}"],
            ['RMSE', f"{metrics['rmse_train']:,.2f}", f"{metrics['rmse_val']:,.2f}", f"{metrics['rmse_test']:,.2f}"],
            ['MAE', f"{metrics['mae_train']:,.2f}", f"{metrics['mae_val']:,.2f}", f"{metrics['mae_test']:,.2f}"]
        ]

        for i, row_data in enumerate(data, start=1):
            for j, value in enumerate(row_data):
                cell = table.cell(i, j)
                cell.text = value
                cell.text_frame.paragraphs[0].font.size = Pt(11)

        # Quality indicator
        quality_box = slide.shapes.add_textbox(Inches(1), Inches(5.3), Inches(8), Inches(0.8))
        quality_frame = quality_box.text_frame
        quality_frame.text = f"Quality: {metrics['quality']}"
        quality_frame.paragraphs[0].font.size = Pt(16)
        quality_frame.paragraphs[0].font.bold = True
        quality_frame.paragraphs[0].font.color.rgb = self.COLOR_ACCENT

        # Preprocessing applied
        if self.results.get('preprocessing_log'):
            prep_box = slide.shapes.add_textbox(Inches(1), Inches(6.2), Inches(8), Inches(1))
            prep_frame = prep_box.text_frame
            prep_frame.text = "Preprocessing: " + "; ".join(self.results['preprocessing_log'][:3])
            prep_frame.paragraphs[0].font.size = Pt(10)
            prep_frame.paragraphs[0].font.color.rgb = self.COLOR_MUTED

    def create_slide_3_factors(self):
        """Top 5 key factors with explanations."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])

        self._add_title_slide(slide, "Top 5 Key Factors", "What drives the predictions?")

        # List factors
        y_position = 2.5
        for i, factor in enumerate(self.top_factors, start=1):
            factor_box = slide.shapes.add_textbox(Inches(1), Inches(y_position), Inches(8), Inches(0.8))
            factor_frame = factor_box.text_frame
            factor_frame.word_wrap = True

            # Factor name and impact
            p = factor_frame.paragraphs[0]
            p.text = f"{i}. {factor['name']}"
            p.font.size = Pt(14)
            p.font.bold = True
            p.font.color.rgb = self.COLOR_TEXT

            # Explanation
            p_explain = factor_frame.add_paragraph()
            p_explain.text = f"   {factor['explanation']} (Impact: {factor['impact']:.3f})"
            p_explain.font.size = Pt(11)
            p_explain.font.color.rgb = self.COLOR_SECONDARY

            y_position += 0.9

    def create_slide_4_predictions(self):
        """Actual vs predicted scatter plot."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])

        self._add_title_slide(slide, "Prediction Accuracy", "Actual vs Predicted Values")

        if 'scatter' in self.plots:
            slide.shapes.add_picture(
                self.plots['scatter'],
                Inches(1),
                Inches(2),
                width=Inches(8)
            )

            # Caption
            caption_box = slide.shapes.add_textbox(Inches(1), Inches(6.8), Inches(8), Inches(0.5))
            caption_frame = caption_box.text_frame
            caption_frame.text = "Points closer to the diagonal line indicate better predictions"
            caption_frame.paragraphs[0].font.size = Pt(10)
            caption_frame.paragraphs[0].font.color.rgb = self.COLOR_MUTED

    def create_slide_5_shap(self):
        """SHAP feature importance."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])

        self._add_title_slide(slide, "Feature Importance (SHAP)", "Color-coded impact visualization")

        if 'shap' in self.plots:
            slide.shapes.add_picture(
                self.plots['shap'],
                Inches(0.5),
                Inches(2),
                width=Inches(9)
            )

            # Interpretation guide
            guide_box = slide.shapes.add_textbox(Inches(0.5), Inches(6.5), Inches(9), Inches(0.8))
            guide_frame = guide_box.text_frame
            guide_frame.word_wrap = True
            guide_frame.text = "Red = High feature value | Blue = Low feature value | Right = Increases prediction | Left = Decreases prediction"
            guide_frame.paragraphs[0].font.size = Pt(9)
            guide_frame.paragraphs[0].font.color.rgb = self.COLOR_MUTED

    def create_slide_6_recommendations(self):
        """Conditional warnings/recommendations."""
        if not self.warnings:
            return  # Skip if no warnings

        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])

        self._add_title_slide(slide, "Recommendations", "Suggested next steps")

        y_position = 2.5
        for warning in self.warnings:
            warn_box = slide.shapes.add_textbox(Inches(1), Inches(y_position), Inches(8), Inches(0.7))
            warn_frame = warn_box.text_frame
            warn_frame.word_wrap = True
            warn_frame.text = f"• {warning}"
            warn_frame.paragraphs[0].font.size = Pt(12)
            warn_frame.paragraphs[0].font.color.rgb = self.COLOR_SECONDARY

            y_position += 0.8

    def save(self, path: str):
        """Generate all slides and save PowerPoint."""
        self.create_slide_1_summary()
        self.create_slide_2_metrics()
        self.create_slide_3_factors()
        self.create_slide_4_predictions()
        self.create_slide_5_shap()
        self.create_slide_6_recommendations()

        self.prs.save(path)
