"""
AgriNex SHAP Explainability Service for the Gradient Boosting Nutrient Deficiency Model.

Computes exact multi-class Shapley attributions across the 6 structured soil parameters
using the existing loaded `nutrient_classifier_service` pipeline (`SimpleImputer` +
`GradientBoostingClassifier`), without altering weights or training data.

Technical Note:
In scikit-learn 1.9 / shap 0.54, `shap.TreeExplainer` only supports binary
`GradientBoostingClassifier` models. Therefore this service uses
`shap.Explainer(..., algorithm="exact")` over the pipeline's `predict_proba`
output (6 features -> exact evaluation over all 2^6 = 64 coalitions), guaranteeing
exact multi-class probability additivity across all 5 nutrient deficiency classes.
"""

import base64
import io
import logging
import os
import tempfile
from typing import Any, Dict, List, Optional

os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "agrinex_mpl"))
os.makedirs(os.environ["MPLCONFIGDIR"], exist_ok=True)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shap

from nutrient_classifier import nutrient_classifier_service, FEATURE_NAMES
from train_nutrient_deficiency_gb import generate_threshold_benchmark_dataset

logger = logging.getLogger(__name__)

FEATURE_META: Dict[str, Dict[str, str]] = {
    "nitrogen": {"label": "Nitrogen (N)", "unit": "mg/kg"},
    "phosphorus": {"label": "Phosphorus (P)", "unit": "mg/kg"},
    "potassium": {"label": "Potassium (K)", "unit": "mg/kg"},
    "ph": {"label": "Soil pH", "unit": ""},
    "organic_matter": {"label": "Organic Matter", "unit": "%"},
    "moisture": {"label": "Soil Moisture", "unit": "%"},
}

SHAP_CAUSAL_DISCLAIMER = (
    "SHAP feature contributions describe the Gradient Boosting model's learned mathematical "
    "behaviour on this soil reading; they indicate what shifted the classifier's probability "
    "towards or away from the explained class, not necessarily biological or causal soil mechanisms."
)


class NutrientShapExplainerService:
    """Computes exact multi-class SHAP explanations and visualizations for individual soil tests."""

    EXPLAINER_METHOD = "shap.Explainer (exact Shapley values over predict_proba)"

    def __init__(self, classifier=nutrient_classifier_service):
        self.classifier = classifier
        self._explainer: Optional[shap.Explainer] = None
        self._background: Optional[np.ndarray] = None

    def _build_balanced_background(self) -> np.ndarray:
        """
        Build a small, stratified 5-class background dataset (12 samples/class = 60 rows)
        transformed into the pipeline's imputed feature space so SHAP baselines represent
        balanced class priors cleanly without NaNs.
        """
        X_ref, y_ref = generate_threshold_benchmark_dataset(
            samples_per_class=40,
            seed=42,
            missing_optional_rate=0.0,
        )
        classes = list(self.classifier.pipeline.classes_)
        selected_rows: List[np.ndarray] = []
        for cls_name in classes:
            cls_idx = np.where(y_ref == cls_name)[0][:12]
            if len(cls_idx) > 0:
                selected_rows.append(X_ref[cls_idx])
        stacked = np.vstack(selected_rows) if selected_rows else X_ref[:60]
        imputer = self.classifier.pipeline.named_steps["imputer"]
        return imputer.transform(stacked)

    def _ensure_explainer(self) -> shap.Explainer:
        if not self.classifier.is_loaded or self.classifier.pipeline is None:
            raise RuntimeError("Gradient Boosting nutrient deficiency model is not loaded.")
        if self._explainer is None:
            self._background = self._build_balanced_background()
            clf = self.classifier.pipeline.named_steps["classifier"]
            masker = shap.maskers.Independent(self._background, max_samples=60)
            self._explainer = shap.Explainer(
                lambda data: clf.predict_proba(np.asarray(data, dtype=float)),
                masker=masker,
                feature_names=list(self.classifier.feature_names),
                algorithm="exact",
            )
        return self._explainer

    def _render_bar_chart(
        self,
        contributions: List[Dict[str, Any]],
        explained_class: str,
        predicted_prob_pct: float,
    ) -> str:
        """Render a clean horizontal diverging SHAP bar chart as a base64 data URI."""
        ordered = sorted(contributions, key=lambda c: abs(c["shap_pct_points"]))
        labels = [
            f"{c['label']}: "
            + (
                f"{c['effective_value']}{(' ' + c['unit']) if c['unit'] else ''}"
                + (" (imputed)" if c["is_imputed"] else "")
            )
            for c in ordered
        ]
        vals = [c["shap_pct_points"] for c in ordered]
        colors = ["#16a34a" if v >= 0 else "#dc2626" for v in vals]

        fig, ax = plt.subplots(figsize=(6.8, 3.3), dpi=140)
        bars = ax.barh(labels, vals, color=colors, height=0.58, edgecolor="none")
        ax.axvline(0.0, color="#334155", linewidth=1.0, linestyle="-")
        ax.set_xlabel("SHAP contribution to class probability (percentage points)", fontsize=8.5, color="#334155")
        ax.set_title(
            f"SHAP Feature Impact — {explained_class} ({predicted_prob_pct:.1f}%)",
            fontsize=10,
            fontweight="bold",
            color="#0f172a",
            pad=10,
        )
        ax.tick_params(axis="both", labelsize=8, colors="#1e293b")
        ax.grid(axis="x", linestyle="--", alpha=0.35, color="#94a3b8")
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)

        max_abs = max((abs(v) for v in vals), default=10.0)
        pad = max(4.0, max_abs * 0.25)
        ax.set_xlim(-max_abs - pad, max_abs + pad)

        for bar, val in zip(bars, vals):
            offset = 0.8 if val >= 0 else -0.8
            ha = "left" if val >= 0 else "right"
            ax.text(
                val + offset,
                bar.get_y() + bar.get_height() / 2.0,
                f"{val:+.1f} pp",
                va="center",
                ha=ha,
                fontsize=7.8,
                fontweight="bold",
                color="#14532d" if val >= 0 else "#7f1d1d",
            )

        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", facecolor="#ffffff")
        plt.close(fig)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    def explain_prediction(
        self,
        soil_test: Dict[str, Any],
        target_class: Optional[str] = None,
        include_chart: bool = True,
    ) -> Dict[str, Any]:
        """Compute individual SHAP values for the given soil test readings."""
        explainer = self._ensure_explainer()
        X_raw, imputed_features = self.classifier._validate_and_prepare(soil_test)

        imputer = self.classifier.pipeline.named_steps["imputer"]
        clf = self.classifier.pipeline.named_steps["classifier"]

        X_imp = imputer.transform(X_raw)
        probs = clf.predict_proba(X_imp)[0]
        classes = [str(c) for c in clf.classes_]

        pred_idx = int(np.argmax(probs))
        predicted_category = classes[pred_idx]

        if target_class is not None:
            if target_class not in classes:
                raise ValueError(
                    f"Unsupported nutrient deficiency class '{target_class}'. Allowed: {classes}"
                )
            explain_idx = classes.index(target_class)
        else:
            explain_idx = pred_idx

        explained_class = classes[explain_idx]
        explanation = explainer(X_imp)

        # Shape: (n_samples, n_features, n_classes)
        shap_vals_for_class = explanation.values[0, :, explain_idx]
        base_val_raw = float(explanation.base_values[0, explain_idx])
        explained_prob_raw = float(probs[explain_idx])
        reconstructed = base_val_raw + float(np.sum(shap_vals_for_class))
        additivity_delta = round(abs(reconstructed - explained_prob_raw), 6)

        contributions: List[Dict[str, Any]] = []
        for idx, feat_name in enumerate(self.classifier.feature_names):
            meta = FEATURE_META.get(feat_name, {"label": feat_name, "unit": ""})
            raw_val = soil_test.get(feat_name)
            eff_val = round(float(X_imp[0, idx]), 2)
            sv = float(shap_vals_for_class[idx])
            sv_pp = round(sv * 100.0, 2)
            direction = "positive" if sv > 1e-4 else ("negative" if sv < -1e-4 else "neutral")
            contributions.append(
                {
                    "feature": feat_name,
                    "label": meta["label"],
                    "unit": meta["unit"],
                    "value": round(float(raw_val), 2) if raw_val is not None and feat_name not in imputed_features else None,
                    "effective_value": eff_val,
                    "is_imputed": feat_name in imputed_features,
                    "shap_value": round(sv, 6),
                    "shap_pct_points": sv_pp,
                    "abs_shap_value": round(abs(sv), 6),
                    "direction": direction,
                }
            )

        sorted_by_abs = sorted(contributions, key=lambda c: c["abs_shap_value"], reverse=True)
        positive_features = [c["feature"] for c in sorted_by_abs if c["direction"] == "positive"]
        negative_features = [c["feature"] for c in sorted_by_abs if c["direction"] == "negative"]
        strongest = sorted_by_abs[0]

        prob_dict = {
            cls_name: round(float(p) * 100.0, 2)
            for cls_name, p in sorted(zip(classes, probs), key=lambda item: item[1], reverse=True)
        }

        direction_phrase = (
            "increased"
            if strongest["direction"] == "positive"
            else ("decreased" if strongest["direction"] == "negative" else "did not strongly shift")
        )
        strongest_val_text = (
            f"{strongest['effective_value']} {strongest['unit']}".strip()
            + (" (median-imputed)" if strongest["is_imputed"] else "")
        )
        explanation_summary = (
            f"For '{explained_class}' ({round(explained_prob_raw * 100.0, 2)}% model probability), "
            f"{strongest['label']} at {strongest_val_text} had the largest SHAP impact and "
            f"{direction_phrase} the predicted class probability by "
            f"{strongest['shap_pct_points']:+.2f} percentage points relative to the balanced baseline."
        )

        chart_b64 = (
            self._render_bar_chart(contributions, explained_class, explained_prob_raw * 100.0)
            if include_chart
            else None
        )

        return {
            "predicted_category": predicted_category,
            "explained_class": explained_class,
            "confidence": round(float(probs[pred_idx]) * 100.0, 2),
            "explained_class_probability": round(explained_prob_raw * 100.0, 2),
            "base_value_pct": round(base_val_raw * 100.0, 2),
            "additivity_delta": additivity_delta,
            "probabilities": prob_dict,
            "imputed_features": imputed_features,
            "feature_contributions": sorted_by_abs,
            "top_positive_features": positive_features,
            "top_negative_features": negative_features,
            "strongest_feature": strongest["feature"],
            "explanation_summary": explanation_summary,
            "explainer_method": self.EXPLAINER_METHOD,
            "model_name": self.classifier.model_name,
            "model_version": self.classifier.model_version,
            "causal_disclaimer": SHAP_CAUSAL_DISCLAIMER,
            "chart_image_base64": chart_b64,
        }


shap_explainer_service = NutrientShapExplainerService()
