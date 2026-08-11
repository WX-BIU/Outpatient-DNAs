# Train a single sites xgboost model and save it to disk.
# This script is intended to be run in parallel across multiple sites
# using a batch processing system like Azure Batch or AWS Batch.
# Usage example:
# python Train_XGBoost_Site.py "Royal London"
# Note: Ensure that the processed training data for the specified site exists at:
# Data\OP_Training_Data__Processed_{site_name}.parquet

# 13/05/2026
# Removed the column RTT Status_Did not attend as there was a risk of data leakage.
# This column is more populated in historical data than future data and
# was flagged as the feature with the biggest gain.

# 11/08/2026
# Removed Slot Status for the same reason: crosstabbing it against the DNA outcome
# showed Slot Status = "Removed" carries a ~90% DNA rate vs a ~9-10% baseline for
# Active/NULL - almost certainly a status the slot is moved to as part of the DNA
# workflow itself, not something knowable ahead of a future appointment. It was
# dominating gain in Feature_Importance_Analysis.py (see feature_importance_universal.md
# note / MEMORY.md "Slot Status leakage").


import os
import sys
from pathlib import Path

import pyarrow.parquet as pq
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    ConfusionMatrixDisplay,
    confusion_matrix,
    roc_curve,
    auc,
)
from xgboost import XGBClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))
import shap_utils

DROP_COLS = [
    "NOK PostCode",
    "NOK Mobile Telephone",
    "Oral_Antibiotics_Order_DateTm",
    "Latest_Discharge_CDS_APC_ID",
    "RTT Status_Did not attend",
    "Slot Status",
]


def _prep_test_split(df: pd.DataFrame):
    """Apply DROP_COLS, split features/target, return the held-out test set."""
    df = df.copy()
    df.drop(columns=DROP_COLS, inplace=True, errors="ignore")
    X = df.drop("dna_flag", axis=1)
    y = df["dna_flag"]
    _, X_test, _, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42
    )
    return X_test, y_test


def train_and_save_model(site_name: str) -> None:

    data_path = rf"Data\OP_Training_Data__Processed_{site_name}.parquet"
    output_path = f"Data/xgboost_DNA_{site_name}.json"

    df = pq.read_table(data_path).to_pandas()
    df.drop(columns=DROP_COLS, inplace=True, errors="ignore")

    print(f"[{site_name}] Training data shape: {df.shape}")

    X = df.drop("dna_flag", axis=1)
    y = df["dna_flag"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42
    )

    # scale_pos_weight=9 corrects the ~1:9 minority-to-majority class imbalance
    model = XGBClassifier(
        colsample_bytree=1.0,
        learning_rate=0.3,
        max_depth=9,
        n_estimators=300,
        subsample=0.8,
        scale_pos_weight=4,
        random_state=42,
    )

    model.fit(X_train, y_train)
    model.save_model(output_path)
    print(f"[{site_name}] Model saved to: {output_path}")


def evaluate_model_performance(
    site_name: str, df: pd.DataFrame = None
) -> None:
    """Evaluate a trained model and save metrics, plots and SHAP explanations.

    Outputs are written to Data/<site_name>/:
    metrics_summary.csv, confusion_matrix.png, roc_curve.png,
    feature_importance.csv, feature_importance.png,
    shap_summary_plot.png, shap_grouped_importance.png/.csv,
    shap_categorical_breakdown.png, shap_high_risk_drivers.png,
    observed_dna_rate_by_category.png/.csv, plus the persisted SHAP sample
    (shap_X_sample.parquet, shap_values.npy, shap_y_proba_sample.npy,
    shap_meta.json) that Feature_Importance_Analysis.py and
    Specialty_SHAP_Analysis.py reuse rather than recomputing.
    """
    out_dir = os.path.join("Data", site_name)
    os.makedirs(out_dir, exist_ok=True)

    if df is None:
        df = pq.read_table(
            f"Data/OP_Training_Data__Processed_{site_name}.parquet"
        ).to_pandas()

    X_test, y_test = _prep_test_split(df)

    model = XGBClassifier()
    model.load_model(f"Data/xgboost_DNA_{site_name}.json")

    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    # --- Scalar metrics ---
    acc = accuracy_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred)  # binary: F1 for DNA class
    f1_weighted = f1_score(
        y_test, y_pred, average="weighted"
    )  # weighted: legacy comparison
    bal_acc = balanced_accuracy_score(y_test, y_pred)
    precision = precision_score(y_test, y_pred)
    recall = recall_score(y_test, y_pred)

    metrics_df = pd.DataFrame(
        [
            {
                "site": site_name,
                "accuracy": acc,
                "f1_binary": f1,
                "f1_weighted": f1_weighted,
                "precision": precision,
                "recall": recall,
                "balanced_accuracy": bal_acc,
            }
        ]
    )
    metrics_df.to_csv(
        os.path.join(out_dir, "metrics_summary.csv"), index=False
    )
    print(
        f"[{site_name}] Accuracy={acc:.4f}  F1(binary)={f1:.4f}  F1(weighted)={f1_weighted:.4f}  "
        f"Precision={precision:.4f}  Recall={recall:.4f}  Balanced Acc={bal_acc:.4f}"
    )

    # --- Confusion matrix ---
    fig, ax = plt.subplots(figsize=(6, 5))
    ConfusionMatrixDisplay(confusion_matrix(y_test, y_pred)).plot(
        ax=ax, colorbar=False
    )
    ax.set_title(f"Confusion Matrix — {site_name}")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "confusion_matrix.png"), dpi=150)
    plt.close(fig)

    # --- ROC curve ---
    fpr, tpr, _ = roc_curve(y_test, y_proba)
    roc_auc = auc(fpr, tpr)
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot(fpr, tpr, label=f"AUC = {roc_auc:.3f}")
    ax.plot([0, 1], [0, 1], "k--")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title(f"ROC Curve — {site_name}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "roc_curve.png"), dpi=150)
    plt.close(fig)

    # --- XGBoost feature importance (gain) ---
    scores = model.get_booster().get_score(importance_type="gain")
    fi_df = (
        pd.DataFrame.from_dict(scores, orient="index", columns=["gain"])
        .sort_values("gain", ascending=False)
        .reset_index()
        .rename(columns={"index": "feature"})
    )
    fi_df.to_csv(os.path.join(out_dir, "feature_importance.csv"), index=False)

    top20 = fi_df.head(20)
    fig, ax = plt.subplots(figsize=(8, 7))
    sns.barplot(data=top20, y="feature", x="gain", ax=ax, palette="viridis")
    ax.set_title(f"Top-20 Feature Importance (Gain) — {site_name}")
    ax.set_xlabel("Gain")
    ax.set_ylabel("")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "feature_importance.png"), dpi=150)
    plt.close(fig)

    # --- SHAP explanations ---
    print(f"[{site_name}] Sampling rows for SHAP computation...")
    X_shap = shap_utils.sample_for_shap(X_test)
    y_proba_shap = model.predict_proba(X_shap)[:, 1]

    print(f"[{site_name}] Computing SHAP values on {len(X_shap):,} rows...")
    shap_values, expected_value = shap_utils.compute_shap_values(model, X_shap)

    shap_utils.save_shap_artifacts(
        out_dir, X_shap, shap_values, y_proba_shap, expected_value,
        feature_names=list(X_shap.columns),
    )

    decode_map = shap_utils.load_label_decode_map()
    X_plot, shap_plot = shap_utils.subsample_for_plot(X_shap, shap_values)

    # Widened, decode-aware beeswarm - "what matters overall"
    shap_utils.plot_shap_beeswarm(
        shap_plot, X_plot, os.path.join(out_dir, "shap_summary_plot.png"), site_name,
    )

    # Grouped (one-hot-aggregated) importance - doesn't undercount fields
    # fragmented across many one-hot dummy columns
    grouped_df = shap_utils.grouped_mean_abs_shap(shap_values, list(X_shap.columns), decode_map)
    grouped_df.to_csv(os.path.join(out_dir, "shap_grouped_importance.csv"), index=False)
    shap_utils.plot_grouped_importance_bar(
        grouped_df, os.path.join(out_dir, "shap_grouped_importance.png"), site_name,
    )

    # Which decoded category is driving each label-encoded feature's force
    shap_utils.plot_categorical_shap_breakdown(
        shap_plot, X_plot, list(X_shap.columns), decode_map,
        os.path.join(out_dir, "shap_categorical_breakdown.png"), site_name,
    )

    # What's driving the highest-risk predictions specifically
    shap_utils.plot_high_risk_drivers(
        shap_values, X_shap, y_proba_shap,
        os.path.join(out_dir, "shap_high_risk_drivers.png"), site_name,
    )

    # Plain observed DNA-rate-by-category - non-SHAP, stakeholder-friendly.
    # Uses the full X_test/y_test (cheap groupby-mean), not the SHAP sample,
    # for a more statistically stable rate.
    shap_utils.plot_observed_dna_rate_panel(
        X_test, y_test, decode_map, grouped_df,
        os.path.join(out_dir, "observed_dna_rate_by_category.png"),
        site_name, csv_path=os.path.join(out_dir, "observed_dna_rate_by_category.csv"),
    )

    print(f"[{site_name}] Evaluation outputs saved to: {out_dir}/")


def extract_model_features(site_name: str) -> None:
    """Extract the feature list from a saved model and write it to a CSV."""
    model = XGBClassifier()
    model.load_model(f"Data/xgboost_DNA_{site_name}.json")
    feature_names = model.get_booster().feature_names
    required_features_df = pd.DataFrame({"feature": feature_names})
    out_path = f"Data/xgboost_DNA_{site_name}_features.csv"
    required_features_df.to_csv(out_path, index=False)
    print(f"[{site_name}] {len(feature_names)} features saved to: {out_path}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print(
            "Usage: python Train_XGBoost_Site.py <site_name> [--evaluate] [--features]"
        )
        print('Example: python Train_XGBoost_Site.py "Royal London"')
        print(
            '         python Train_XGBoost_Site.py "Royal London" --evaluate'
        )
        print(
            '         python Train_XGBoost_Site.py "Royal London" --features'
        )
        sys.exit(1)

    site = sys.argv[1]
    flags = set(sys.argv[2:])

    if "--features" in flags:
        extract_model_features(site)
    elif "--evaluate" in flags:
        data_path = rf"Data\OP_Training_Data__Processed_{site}.parquet"
        df = pq.read_table(data_path).to_pandas()
        train_and_save_model(site)
        evaluate_model_performance(site, df)
    else:
        train_and_save_model(site)
