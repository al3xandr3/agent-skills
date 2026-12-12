"""
Regression drivers pipeline: LightGBM regression, SHAP factor ranking,
and a PowerPoint report.

SHAP values come from LightGBM itself (`predict(pred_contrib=True)`), which
computes exact TreeSHAP. The values of a text column's one-hot columns are
summed, so every input column gets one impact and one direction.
"""

import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

MIN_ROWS = 30
MIN_TEST_ROWS = 30
MIN_LEVEL_ROWS = 5
MAX_LEVELS = 20
SKEW_LIMIT = 1.5
OTHER = "(other)"
MISSING = "(missing)"


def fmt_impact(x: float) -> str:
    """3 significant digits without scientific notation: 6,503 / 12.4 / 0.0218."""
    return f"{x:,.0f}" if x >= 100 else f"{x:.3g}"


def fmt_r2(value: float) -> str:
    return "n/a" if np.isnan(value) else f"{value:.3f}"


def looks_like_row_id(s: pd.Series) -> bool:
    """An integer column that counts up with a new value on every row."""
    s = s.dropna()
    return (pd.api.types.is_integer_dtype(s) and len(s) > 0
            and s.is_unique and s.is_monotonic_increasing)


class RegressionPipeline:
    """Load, preprocess, train, evaluate, explain, report."""

    def __init__(self, data_path: str):
        self.data_path = Path(data_path)
        if not self.data_path.exists():
            raise FileNotFoundError(f"File not found: {data_path}")
        self.data: Optional[pd.DataFrame] = None
        self.model: Optional[lgb.LGBMRegressor] = None
        self.results: Dict = {}
        self._factors: Optional[List[Dict]] = None

    # ------------------------------------------------------------------ load
    def load_and_validate(self) -> Dict:
        """Load the file and return its shape and the candidate targets."""
        suffix = self.data_path.suffix.lower()
        if suffix not in (".csv", ".tsv"):
            raise ValueError(f"Unsupported file format: {suffix}. Use CSV or TSV.")
        sep = "\t" if suffix == ".tsv" else ","
        self.data = pd.read_csv(self.data_path, sep=sep, on_bad_lines="warn")

        if len(self.data) < MIN_ROWS:
            raise ValueError(f"Dataset too small: {len(self.data)} rows. Need at least {MIN_ROWS}.")

        return {
            "rows": len(self.data),
            "columns": len(self.data.columns),
            "missing": int(self.data.isna().sum().sum()),
            "candidate_targets": self._candidate_targets(),
        }

    def _candidate_targets(self) -> List[str]:
        """Numeric columns with 3+ distinct values that are not row IDs, in file order."""
        return [c for c in self.data.columns
                if pd.api.types.is_numeric_dtype(self.data[c])
                and not pd.api.types.is_bool_dtype(self.data[c])
                and self.data[c].nunique() >= 3
                and not looks_like_row_id(self.data[c])]

    # ------------------------------------------------------------ preprocess
    def auto_preprocess(self, target: str, features: List[str]) -> pd.DataFrame:
        """Validate the choice and encode the features."""
        cols = self.data.columns
        if target not in cols:
            raise ValueError(f"Target column '{target}' not found in dataset.")
        if not features:
            raise ValueError("At least 1 feature column must be selected.")
        unknown = [f for f in features if f not in cols]
        if unknown:
            raise ValueError(f"Feature columns not found: {', '.join(unknown)}")
        if target in features:
            raise ValueError(f"Target column '{target}' is also listed as a feature.")
        y = self.data[target]
        if not pd.api.types.is_numeric_dtype(y) or pd.api.types.is_bool_dtype(y):
            raise ValueError(f"Target column '{target}' is not numeric (type: {y.dtype}).")

        log: List[str] = []
        df = self.data.loc[y.notna(), [target] + features]
        dropped = len(self.data) - len(df)
        if dropped:
            log.append(f"Removed {dropped} rows with a missing target")
        if len(df) < MIN_ROWS:
            raise ValueError(f"Only {len(df)} rows have a target value. Need at least {MIN_ROWS}.")
        if df[target].nunique() < 3:
            raise ValueError(f"Target column '{target}' has fewer than 3 distinct values.")

        y = df[target].astype(float)

        # The model sees safe names f0, f1, ...: LightGBM rejects names with JSON characters.
        encoded: Dict[str, pd.Series] = {}
        self.groups: Dict[str, List[str]] = {}      # input column -> its model columns
        self.levels: Dict[str, pd.Series] = {}      # text column -> its (lumped) values
        for f in features:
            s = df[f]
            if pd.api.types.is_numeric_dtype(s):
                key = f"f{len(encoded)}"
                encoded[key] = s.astype(float)
                self.groups[f] = [key]
                continue
            values = s.astype("string").fillna(MISSING)
            if s.notna().all() and values.is_unique:
                log.append(f"Left out '{f}': every row has a different value (an ID or free text)")
                continue
            counts = values.value_counts()
            if len(counts) > MAX_LEVELS:
                keep = counts.index[:MAX_LEVELS]
                values = values.where(values.isin(keep), OTHER)
                log.append(f"'{f}': kept the {MAX_LEVELS} most common of {len(counts)} values, "
                           f"grouped the rest as {OTHER}")
            self.levels[f] = values
            self.groups[f] = []
            for level in sorted(values.unique()):
                key = f"f{len(encoded)}"
                encoded[key] = (values == level).astype(float)
                self.groups[f].append(key)
        if not encoded:
            raise ValueError("No usable feature columns are left.")
        if self.levels:
            log.append(f"Text columns split into one 0/1 column per value: {', '.join(self.levels)}")

        self.X = pd.DataFrame(encoded, index=df.index)
        self.y = y
        self.target_col = target
        self.results["preprocessing_log"] = log
        self.results["final_rows"] = len(df)
        self.results["n_features"] = len(self.groups)
        return self.X

    # ------------------------------------------------------------------ train
    def _to_model_scale(self, y):
        return np.log1p(y) if self.log_target else y

    def _to_target_scale(self, y):
        return np.expm1(y) if self.log_target else y

    def train_model(self) -> lgb.LGBMRegressor:
        """70/15/15 random split; LightGBM with early stopping on the validation set."""
        X_train, X_rest, y_train, y_rest = train_test_split(self.X, self.y, test_size=0.30, random_state=42)
        X_val, X_test, y_val, y_test = train_test_split(X_rest, y_rest, test_size=0.50, random_state=42)

        # Decided on training rows only, so the holdout does not shape the model.
        skew = y_train.skew()
        # The whole target must be >= 0: log1p of a holdout value of -1 or below is undefined.
        self.log_target = bool(skew > SKEW_LIMIT and self.y.min() >= 0)
        self.results["target_log_transformed"] = self.log_target
        if self.log_target:
            self.results["preprocessing_log"].append(
                f"Trained on log({self.target_col} + 1) because it is skewed ({skew:.2f}); "
                f"metrics and the chart are back in {self.target_col}'s own units")

        self.model = lgb.LGBMRegressor(
            n_estimators=1000,
            learning_rate=0.05,
            num_leaves=31,
            colsample_bytree=0.9,
            # LightGBM's default of 20 rows per leaf allows no split at all on small files.
            min_child_samples=max(2, min(20, len(X_train) // 10)),
            random_state=42,
            verbose=-1,
        )
        self.model.fit(
            X_train, self._to_model_scale(y_train),
            eval_set=[(X_val, self._to_model_scale(y_val))],
            callbacks=[lgb.early_stopping(stopping_rounds=50, verbose=False)],
        )
        self.X_train, self.X_val, self.X_test = X_train, X_val, X_test
        self.y_train, self.y_val, self.y_test = y_train, y_val, y_test
        return self.model

    # --------------------------------------------------------------- evaluate
    def evaluate(self) -> Dict:
        """R2, RMSE and MAE per split, in the target's own units, and a quality label."""
        m: Dict = {}
        for name, X, y in (("train", self.X_train, self.y_train),
                           ("val", self.X_val, self.y_val),
                           ("test", self.X_test, self.y_test)):
            pred = self._to_target_scale(self.model.predict(X))
            # R² is undefined when every row in the split has the same target value.
            m[f"r2_{name}"] = r2_score(y, pred) if y.nunique() > 1 else float("nan")
            m[f"rmse_{name}"] = float(np.sqrt(mean_squared_error(y, pred)))
            m[f"mae_{name}"] = mean_absolute_error(y, pred)
            if name == "test":
                m["predictions_test"] = pred

        if np.isnan(m["r2_test"]) or np.isnan(m["r2_train"]):
            m["quality"] = "Not Measurable"
        elif m["r2_train"] - m["r2_test"] > 0.15:
            m["quality"] = "Overfitting"
        elif m["r2_test"] < 0.3:
            m["quality"] = "Weak Model"
        elif m["r2_test"] >= 0.7:
            m["quality"] = "Good Fit"
        else:
            m["quality"] = "Moderate Fit"
        m["n_test"] = len(self.y_test)
        self.results["metrics"] = m
        return m

    def get_model_warnings(self) -> List[str]:
        """Issues the reader should know before trusting the factors."""
        m = self.results["metrics"]
        out = []
        if m["n_test"] < MIN_TEST_ROWS:
            out.append(f"Small test set: {m['n_test']} rows, so test R² can swing widely from one split to another")
        if m["quality"] == "Not Measurable":
            out.append("R² cannot be computed: every test or training row has the same target value")
        if m["r2_train"] - m["r2_test"] > 0.15:
            out.append(f"Overfitting: train R² {m['r2_train']:.3f} is well above test R² {m['r2_test']:.3f}. "
                       f"Consider more data or fewer features")
        if m["r2_test"] < 0.3:
            out.append(f"Weak predictive power: test R² = {m['r2_test']:.3f}. "
                       f"Consider other features, more data, or another model type")

        # Residuals on the scale the model was trained on.
        residuals = (self._to_model_scale(self.y_test).to_numpy()
                     - self.model.predict(self.X_test))
        skew = pd.Series(residuals).skew()
        if abs(skew) > 1:
            side = "positive" if skew > 0 else "negative"
            out.append(f"Residuals show {side} skew: check for outliers or missing features")
        sd = residuals.std()
        if sd > 0:
            big = int(np.sum(np.abs(residuals) > 3 * sd))
            if big / len(residuals) > 0.02:
                out.append(f"High prediction errors: {big} test rows ({big / len(residuals):.1%}) "
                           f"miss by more than 3 standard deviations")
        return out

    # ---------------------------------------------------------------- factors
    def get_top_factors(self, n: int = 5) -> List[Dict]:
        """Top n input columns by mean |SHAP| over all rows, with direction."""
        if self._factors is not None:
            return self._factors[:n]

        contrib = self.model.predict(self.X, pred_contrib=True)[:, :-1]  # last column: expected value
        col = {name: i for i, name in enumerate(self.X.columns)}
        grouped = {f: contrib[:, [col[k] for k in keys]].sum(axis=1) for f, keys in self.groups.items()}
        self.shap_grouped = grouped

        units = f"log({self.target_col} + 1)" if self.log_target else self.target_col
        factors = []
        for f, shap_f in sorted(grouped.items(), key=lambda kv: -np.abs(kv[1]).mean()):
            impact = float(np.abs(shap_f).mean())
            if impact == 0:
                break  # the model never splits on this or any later column
            direction, explanation = self._direction(f, shap_f)
            factors.append({"name": f, "impact": impact, "units": units,
                            "direction": direction, "explanation": explanation})
        self._factors = factors
        return factors[:n]

    def _direction(self, f: str, shap_f: np.ndarray):
        if f in self.levels:
            by_level = pd.Series(shap_f, index=self.X.index).groupby(self.levels[f])
            stats = pd.DataFrame({"mean": by_level.mean(), "rows": by_level.size()})
            stats = stats[stats["rows"] >= MIN_LEVEL_ROWS].sort_values("mean")
            if len(stats) < 2 or stats["mean"].iloc[-1] == stats["mean"].iloc[0]:
                return "no clear direction", f"{f} has no clear effect on predictions"
            hi, lo = stats.index[-1], stats.index[0]
            n_hi, n_lo = stats["rows"].iloc[-1], stats["rows"].iloc[0]
            if len(stats) == 2:
                return "varies by value", (f"Rows with {f} = {hi} ({n_hi} rows) get a higher average "
                                           f"push than {f} = {lo} ({n_lo} rows)")
            return "varies by value", (
                f"Highest average push: {f} = {hi} ({stats['mean'].iloc[-1]:+,.3g}, {n_hi} rows); "
                f"lowest: {f} = {lo} ({stats['mean'].iloc[0]:+,.3g}, {n_lo} rows)")

        values = self.X[self.groups[f][0]].to_numpy()
        ok = ~np.isnan(values)
        v, s = values[ok], shap_f[ok]
        corr = np.corrcoef(v, s)[0, 1] if len(v) > 1 and v.std() > 0 and s.std() > 0 else 0.0
        if corr == 0:
            return "no clear direction", f"{f} has no clear one-way effect on predictions"
        up = corr > 0
        direction = "increases" if up else "decreases"
        if set(np.unique(v)) <= {0.0, 1.0}:
            return direction, f"Rows with {f} = 1 have {'higher' if up else 'lower'} predictions"
        return direction, f"Higher {f} values {'increase' if up else 'decrease'} predictions"

    # ------------------------------------------------------------------ plots
    def generate_plots(self, out_dir: Path) -> Dict[str, str]:
        """Actual vs predicted (test set) and a SHAP strip plot of the top factors."""
        plots = {}
        y = self.y_test.to_numpy()
        pred = self.results["metrics"]["predictions_test"]
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.scatter(y, pred, s=18, color="#e85d04", alpha=0.6)
        lo, hi = min(y.min(), pred.min()), max(y.max(), pred.max())
        ax.plot([lo, hi], [lo, hi], color="#7a7a7a", linestyle="--", linewidth=1)
        ax.set_xlabel(f"Actual {self.target_col}")
        ax.set_ylabel(f"Predicted {self.target_col}")
        ax.grid(color="#e8e8e8")
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        plots["scatter"] = str(out_dir / "actual_vs_predicted.png")
        fig.savefig(plots["scatter"], dpi=150, bbox_inches="tight")
        plt.close(fig)

        factors = self.get_top_factors(10)
        if factors:
            plots["shap"] = str(out_dir / "shap_summary.png")
            self._strip_plot(factors, plots["shap"])
        return plots

    def _strip_plot(self, factors: List[Dict], path: str):
        """One row per factor; each dot is a row's SHAP value, colored by the column's value."""
        rng = np.random.default_rng(0)
        cmap = plt.get_cmap("coolwarm")
        fig, ax = plt.subplots(figsize=(9, 1 + 0.5 * len(factors)))
        for row, factor in enumerate(reversed(factors)):
            f = factor["name"]
            x = self.shap_grouped[f]
            yj = row + rng.uniform(-0.3, 0.3, len(x))
            if f in self.levels:
                ax.scatter(x, yj, s=8, color="#9a9a9a", alpha=0.6, linewidths=0)
            else:
                v = pd.Series(self.X[self.groups[f][0]].to_numpy())
                rank = v.rank(pct=True).to_numpy()
                missing = np.isnan(rank)
                ax.scatter(x[missing], yj[missing], s=8, color="#d0d0d0", linewidths=0)
                ax.scatter(x[~missing], yj[~missing], s=8, c=cmap(rank[~missing]), alpha=0.8, linewidths=0)
        ax.axvline(0, color="#7a7a7a", linewidth=1)
        ax.set_yticks(range(len(factors)))
        ax.set_yticklabels([fa["name"] for fa in reversed(factors)])
        ax.set_xlabel(f"SHAP value: push on the prediction, in {factors[0]['units']}")
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        bar = fig.colorbar(plt.cm.ScalarMappable(cmap=cmap), ax=ax, pad=0.01, aspect=30)
        bar.set_ticks([0, 1])
        bar.set_ticklabels(["low", "high"])
        bar.set_label("Column value (grey: text column)")
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)

    # ----------------------------------------------------------------- report
    def create_powerpoint(self, output_path: str):
        """Write the 5 to 6 slide report."""
        with tempfile.TemporaryDirectory() as tmp:
            reporter = PowerPointReporter(
                results=self.results,
                plots=self.generate_plots(Path(tmp)),
                top_factors=self.get_top_factors(5),
                warnings=self.get_model_warnings(),
                data_path=self.data_path,
                target_col=self.target_col,
            )
            reporter.save(output_path)


class PowerPointReporter:
    """Build the slides."""

    COLOR_ACCENT = RGBColor(232, 93, 4)      # #e85d04
    COLOR_TEXT = RGBColor(26, 26, 26)        # #1a1a1a
    COLOR_SECONDARY = RGBColor(74, 74, 74)   # #4a4a4a
    COLOR_MUTED = RGBColor(122, 122, 122)    # #7a7a7a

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

    def _new_slide(self, title: str, subtitle: str):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])  # blank
        self._text(slide, title, 0.5, 0.3, 9, 0.9, size=32, bold=True, color=self.COLOR_TEXT)
        self._text(slide, subtitle, 0.5, 1.2, 9, 0.5, size=16, color=self.COLOR_SECONDARY)
        return slide

    def _text(self, slide, text: str, left, top, width, height, size=14, bold=False, color=None):
        frame = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height)).text_frame
        frame.word_wrap = True
        frame.text = text
        for p in frame.paragraphs:
            p.font.size = Pt(size)
            p.font.bold = bold
            p.font.color.rgb = color or self.COLOR_SECONDARY
        return frame

    def _picture(self, slide, path: str, left, top, max_width, max_height):
        """Add an image scaled to fit the box, centered horizontally in it."""
        with Image.open(path) as img:
            w, h = img.size
        scale = min(max_width / w, max_height / h)
        width, height = w * scale, h * scale
        slide.shapes.add_picture(path, Inches(left + (max_width - width) / 2), Inches(top),
                                 Inches(width), Inches(height))
        return top + height

    def create_slide_1_summary(self):
        m = self.results["metrics"]
        slide = self._new_slide("Regression Analysis", "Executive Summary")
        if self.top_factors:
            top = self.top_factors[0]
            top_text = f"Top factor: {top['name']}\n{top['explanation']}"
        else:
            top_text = "Top factor: none. The model found no column that moves its predictions."
        self._text(slide, (
            f"Dataset: {self.data_path.name}\n"
            f"Target: {self.target_col}\n"
            f"Rows used: {self.results['final_rows']:,}\n"
            f"Input columns: {self.results['n_features']}\n\n"
            f"Model performance (test set, {m['n_test']} rows)\n"
            f"R²: {fmt_r2(m['r2_test'])}\n"
            f"Quality: {m['quality']}\n\n"
            f"{top_text}\n\n"
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        ), 0.5, 2.1, 9, 4.8)

    def create_slide_2_metrics(self):
        m = self.results["metrics"]
        slide = self._new_slide("Model Performance",
                                f"Train / validation / test. RMSE and MAE in units of {self.target_col}")
        table = slide.shapes.add_table(4, 4, Inches(1), Inches(2.1), Inches(8), Inches(2)).table
        rows = [
            ["Metric", "Train", "Validation", "Test"],
            ["R²"] + [fmt_r2(m[f"r2_{s}"]) for s in ("train", "val", "test")],
            ["RMSE"] + [f"{m[f'rmse_{s}']:,.2f}" for s in ("train", "val", "test")],
            ["MAE"] + [f"{m[f'mae_{s}']:,.2f}" for s in ("train", "val", "test")],
        ]
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                cell = table.cell(i, j)
                cell.text = value
                p = cell.text_frame.paragraphs[0]
                p.font.size = Pt(12 if i == 0 else 11)
                p.font.bold = i == 0
                if i == 0:
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = RGBColor(240, 240, 240)
                    p.font.color.rgb = self.COLOR_TEXT
        self._text(slide, f"Quality: {m['quality']}", 1, 4.35, 8, 0.6, size=16, bold=True,
                   color=self.COLOR_ACCENT)
        log = self.results.get("preprocessing_log") or ["No preprocessing needed"]
        log = log + ["Rows were split at random. If rows are ordered in time or repeat the same "
                     "person or item, test R² is optimistic"]
        self._text(slide, "Preprocessing and limits:\n" + "\n".join(f"• {line}" for line in log),
                   1, 5.0, 8, 2.2, size=10, color=self.COLOR_MUTED)

    def create_slide_3_factors(self):
        slide = self._new_slide("Top Key Factors", "What the model relies on (association, not cause)")
        if not self.top_factors:
            self._text(slide, "No column moves the model's predictions.", 1, 2.2, 8, 1)
            return
        units = self.top_factors[0]["units"]
        for i, factor in enumerate(self.top_factors):
            frame = self._text(slide, f"{i + 1}. {factor['name']}", 1, 2.0 + 0.9 * i, 8, 0.8,
                               size=14, bold=True, color=self.COLOR_TEXT)
            p = frame.add_paragraph()
            p.text = f"   {factor['explanation']} (impact: {fmt_impact(factor['impact'])})"
            p.font.size = Pt(11)
            p.font.color.rgb = self.COLOR_SECONDARY
        self._text(slide, f"Impact: average size of the column's push on a prediction, in {units}.",
                   1, 6.6, 8, 0.5, size=10, color=self.COLOR_MUTED)

    def create_slide_4_predictions(self):
        slide = self._new_slide("Prediction Accuracy", "Actual vs predicted, test set")
        bottom = self._picture(slide, self.plots["scatter"], 0.5, 1.9, 9, 4.7)
        self._text(slide, "Points on the dashed line are perfect predictions.",
                   1, bottom + 0.1, 8, 0.4, size=10, color=self.COLOR_MUTED)

    def create_slide_5_shap(self):
        if "shap" not in self.plots:
            return
        slide = self._new_slide("Factor Detail (SHAP)", "How each row's value pushes its prediction")
        bottom = self._picture(slide, self.plots["shap"], 0.5, 1.9, 9, 4.6)
        self._text(slide, "Each dot is one row. Right of the line raises the prediction, left lowers it. "
                          "Red = high value of the column, blue = low.",
                   0.5, bottom + 0.1, 9, 0.6, size=10, color=self.COLOR_MUTED)

    def create_slide_6_recommendations(self):
        if not self.warnings:
            return
        slide = self._new_slide("Recommendations", "Read these before trusting the factors")
        self._text(slide, "\n".join(f"• {w}" for w in self.warnings), 1, 2.1, 8, 5, size=12)

    def save(self, path: str):
        self.create_slide_1_summary()
        self.create_slide_2_metrics()
        self.create_slide_3_factors()
        self.create_slide_4_predictions()
        self.create_slide_5_shap()
        self.create_slide_6_recommendations()
        self.prs.save(path)
