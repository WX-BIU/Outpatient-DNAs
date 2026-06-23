# Risk_Performance_Analysis.py
# ─────────────────────────────────────────────────────────────────────────────
# Forecast performance analysis across key clinical and demographic dimensions.
# Compares XGBoost DNA model against a DNA_Score-only logistic regression
# baseline.  Outputs per-dimension CSV tables and three-panel bar charts.
# ─────────────────────────────────────────────────────────────────────────────

import os
import pathlib

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd
import pyarrow.parquet as pq
import seaborn as sns
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.preprocessing import StandardScaler

from config import DATA_DIR

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE = pathlib.Path(DATA_DIR)
FORECAST_PATH = BASE / "OP_Historical_OP_Risk_Whipps Cross.parquet"
OUTCOMES_PATH = BASE / "OP_Historical_OP_Whipps_Cross_Outcomes.parquet"
CHART_DIR = BASE / "Charts"

try:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    # Fallback to local charts folder if network path unavailable
    CHART_DIR = pathlib.Path("Charts")
    CHART_DIR.mkdir(exist_ok=True)

# ── Load & Merge ──────────────────────────────────────────────────────────────
df = pd.read_parquet(FORECAST_PATH)

actuals = pq.read_table(
    str(OUTCOMES_PATH),
    columns=[
        "CDS OPA ID",
        "Attended or Did Not Attend Code",
        "Attended or Did Not Attend",
    ],
).to_pandas()

data = df.merge(
    actuals,
    left_on="CDS_OPA_ID",
    right_on="CDS OPA ID",
    how="left",
)

# ── Derived Columns ───────────────────────────────────────────────────────────


def DNA_Risk(prob):
    if prob < 0.15:
        return "Low"
    elif prob < 0.50:
        return "Medium"
    elif prob < 0.80:
        return "High"
    else:
        return "Very High"


def Confidence_Score_Txt(confidence):
    if confidence < 0.5:
        return "Low"
    elif confidence < 0.8:
        return "Medium"
    elif confidence < 0.9:
        return "High"
    else:
        return "Very High"


data["DNA_Flag"] = data["Attended or Did Not Attend"].apply(
    lambda x: 1 if x == "Did not attend" else 0
)
data["Risk"] = data["DNA_Prob_Forecast"].apply(DNA_Risk)
data["Confidence"] = data["Confidence_Score"].apply(Confidence_Score_Txt)
condition = (data["DNA_Prob_Forecast"] > 0.7) & (
    data["Confidence_Score"] > 0.7
)
data["High_Risk_DNA"] = condition.astype(int)
data["Probabilty"] = data["DNA_Prob_Forecast"] * 100

# Age banding
bins = [0, 17, 34, 49, 64, 79, 200]
age_labels = ["0-17", "18-34", "35-49", "50-64", "65-79", "80+"]
data["Age_Group"] = pd.cut(
    data["Age on Appointment"], bins=bins, labels=age_labels
)

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1 — High-Risk Overview
# ─────────────────────────────────────────────────────────────────────────────
total = len(data)
n_dna = int(data["DNA_Flag"].sum())
n_high_risk = int(data["Risk"].isin(["High", "Very High"]).sum())
n_very_high = int((data["Risk"] == "Very High").sum())

dnas = data[data["DNA_Flag"] == 1]
n_dna_high = int(dnas["Risk"].isin(["High", "Very High"]).sum())
n_dna_very_high = int((dnas["Risk"] == "Very High").sum())
n_hr_flag = int(data["High_Risk_DNA"].sum())

print("=" * 62)
print("SECTION 1 — HIGH-RISK OVERVIEW")
print("=" * 62)
print(f"{'Total appointments:':<35} {total:>8,}")
print(f"{'Actual DNAs:':<35} {n_dna:>8,}  ({n_dna / total * 100:.1f}%)")
print(
    f"{'Flagged High / Very High Risk:':<35} {n_high_risk:>8,}"
    f"  ({n_high_risk / total * 100:.1f}%)"
)
print(
    f"{'Flagged Very High Risk only:':<35} {n_very_high:>8,}"
    f"  ({n_very_high / total * 100:.1f}%)"
)
print()
print(f"Of actual DNAs ({n_dna:,}):")
print(
    f"  {'→ Flagged High / Very High:':<33} {n_dna_high:>8,}"
    f"  ({n_dna_high / n_dna * 100:.1f}%)"
)
print(
    f"  {'→ Flagged Very High only:':<33} {n_dna_very_high:>8,}"
    f"  ({n_dna_very_high / n_dna * 100:.1f}%)"
)
print()
print("High_Risk_DNA flag  (prob > 0.7  AND  confidence > 0.7):")
print(
    f"  {'Set for:':<33} {n_hr_flag:>8,}"
    f"  ({n_hr_flag / total * 100:.1f}% of all,"
    f"  {n_hr_flag / n_dna * 100:.1f}% of DNAs)"
)

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 2 — Baseline Logistic Regression (DNA_Score only)
# ─────────────────────────────────────────────────────────────────────────────
print("\n" + "=" * 62)
print("SECTION 2 — BASELINE LOGISTIC REGRESSION  (DNA_Score only)")
print("=" * 62)

valid = data["DNA_Score"].notna() & data["DNA_Flag"].notna()
X_base = data.loc[valid, ["DNA_Score"]]
y_fit = data.loc[valid, "DNA_Flag"]

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X_base)

lr = LogisticRegression(max_iter=500)
lr.fit(X_scaled, y_fit)

data["Baseline_Forecast"] = 0
data.loc[valid, "Baseline_Forecast"] = lr.predict(X_scaled)

y_true = data["DNA_Flag"]
y_xgb = data["DNA_Forecast"]
y_bl = data["Baseline_Forecast"]

print(f"\n{'Metric':<24} {'XGBoost':>10} {'Baseline':>10}")
print("-" * 46)
overall_metrics = {
    "Accuracy": (accuracy_score(y_true, y_xgb), accuracy_score(y_true, y_bl)),
    "Balanced Acc": (
        balanced_accuracy_score(y_true, y_xgb),
        balanced_accuracy_score(y_true, y_bl),
    ),
    "Precision": (
        precision_score(y_true, y_xgb, zero_division=0),
        precision_score(y_true, y_bl, zero_division=0),
    ),
    "Recall": (
        recall_score(y_true, y_xgb, zero_division=0),
        recall_score(y_true, y_bl, zero_division=0),
    ),
    "F1 (binary)": (
        f1_score(y_true, y_xgb, zero_division=0),
        f1_score(y_true, y_bl, zero_division=0),
    ),
    "F1 (weighted)": (
        f1_score(y_true, y_xgb, average="weighted", zero_division=0),
        f1_score(y_true, y_bl, average="weighted", zero_division=0),
    ),
}
for name, (xv, bv) in overall_metrics.items():
    print(f"  {name:<22} {xv:>10.4f} {bv:>10.4f}")

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 3 — Confusion Matrices
# ─────────────────────────────────────────────────────────────────────────────
print("\n" + "=" * 62)
print("SECTION 3 — CONFUSION MATRICES")
print("=" * 62)

fig, axes = plt.subplots(1, 2, figsize=(12, 5))
fig.suptitle(
    "Confusion Matrices — XGBoost vs Baseline", fontsize=13, fontweight="bold"
)

for ax, y_pred, title in zip(
    axes,
    [y_xgb, y_bl],
    ["XGBoost Model", "Baseline (DNA_Score LR)"],
):
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    # Normalise by row so each actual class is coloured relative to itself —
    # prevents the large TN cell washing out the DNA row
    cm_norm = confusion_matrix(y_true, y_pred, normalize="true", labels=[0, 1])

    # Draw heatmap with no seaborn annotations (newlines in annot strings
    # are unreliable across seaborn versions — we write text manually below)
    sns.heatmap(
        cm_norm,
        annot=False,
        cmap="Blues",
        vmin=0,
        vmax=1,
        ax=ax,
        xticklabels=["Pred: Attend", "Pred: DNA"],
        yticklabels=["Actual: Attend", "Actual: DNA"],
    )
    # Manually write count + row-% in each cell
    for i in range(2):
        for j in range(2):
            text_colour = "white" if cm_norm[i, j] > 0.5 else "black"
            ax.text(
                j + 0.5,
                i + 0.5,
                f"{cm[i, j]:,}\n({cm_norm[i, j] * 100:.1f}%)",
                ha="center",
                va="center",
                fontsize=11,
                fontweight="bold",
                color=text_colour,
            )
    ax.set_title(title)
    ax.set_ylabel("Actual")
    ax.set_xlabel("Predicted")

plt.tight_layout()
cm_path = str(CHART_DIR / "Confusion_Matrices.png")
plt.savefig(cm_path, dpi=150, bbox_inches="tight")
plt.show()
print(f"Saved: {cm_path}")

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 4 — Performance by Dimension
# ─────────────────────────────────────────────────────────────────────────────

MIN_N = 30
RISK_HIGH = ["High", "Very High"]


def compute_group_metrics(grp):
    """Return a Series of performance metrics for one group."""
    yt = grp["DNA_Flag"]
    yx = grp["DNA_Forecast"]
    yb = grp["Baseline_Forecast"]
    n = len(grp)
    n_dna = int(yt.sum())
    n_hr = int(grp["Risk"].isin(RISK_HIGH).sum())
    n_dna_hr = int(grp.loc[grp["DNA_Flag"] == 1, "Risk"].isin(RISK_HIGH).sum())

    return pd.Series(
        {
            "n_appointments": n,
            "n_actual_dna": n_dna,
            "dna_rate_%": round(yt.mean() * 100, 1),
            "n_flagged_high_risk": n_hr,
            "pct_high_risk_%": round(n_hr / n * 100, 1) if n else 0,
            "dna_capture_rate_%": round(n_dna_hr / n_dna * 100, 1)
            if n_dna
            else 0,
            # XGBoost
            "xgb_precision": round(
                precision_score(yt, yx, zero_division=0), 3
            ),
            "xgb_recall": round(recall_score(yt, yx, zero_division=0), 3),
            "xgb_f1": round(f1_score(yt, yx, zero_division=0), 3),
            # balanced_accuracy_score requires both classes in y_true
            "xgb_balanced_acc": round(balanced_accuracy_score(yt, yx), 3)
            if yt.nunique() > 1
            else float("nan"),
            # Baseline
            "base_precision": round(
                precision_score(yt, yb, zero_division=0), 3
            ),
            "base_recall": round(recall_score(yt, yb, zero_division=0), 3),
            "base_f1": round(f1_score(yt, yb, zero_division=0), 3),
            "base_balanced_acc": round(balanced_accuracy_score(yt, yb), 3)
            if yt.nunique() > 1
            else float("nan"),
        }
    )


def analyse_dimension(col, label, top_n=20):
    """Group by col, compute metrics, save CSV and three-panel bar chart."""
    results = (
        data.groupby(col, observed=True)
        .apply(compute_group_metrics)
        .reset_index()
        .rename(columns={col: label})
    )
    results = results[results["n_appointments"] >= MIN_N].copy()
    results = results.sort_values("dna_capture_rate_%", ascending=False)

    csv_path = str(BASE / f"Performance_by_{label}.csv")
    results.to_csv(csv_path, index=False)

    print(f"\n{'─' * 62}")
    print(f"DIMENSION: {label}  (groups ≥ {MIN_N} appointments)")
    print(f"{'─' * 62}")
    display_cols = [
        label,
        "n_appointments",
        "dna_rate_%",
        "dna_capture_rate_%",
        "xgb_precision",
        "xgb_recall",
        "base_precision",
        "base_recall",
    ]
    print(results[display_cols].to_string(index=False))
    print(f"Saved CSV → {csv_path}")

    # ── Chart ─────────────────────────────────────────────────────────────────
    plot_df = results.head(top_n).copy()
    x = list(range(len(plot_df)))
    grp_labels = plot_df[label].astype(str).tolist()
    w = 0.38

    fig, axes = plt.subplots(1, 3, figsize=(20, 6))
    fig.suptitle(
        f"Forecast Performance by {label}", fontsize=14, fontweight="bold"
    )

    # Panel 1 — DNA capture rate
    axes[0].bar(x, plot_df["dna_capture_rate_%"], color="#4472C4", width=0.6)
    axes[0].set_title(
        "DNA Capture Rate %\n(actual DNAs flagged High / Very High Risk)"
    )
    axes[0].set_ylabel("%")
    axes[0].yaxis.set_major_formatter(mtick.PercentFormatter(xmax=100))
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(grp_labels, rotation=45, ha="right", fontsize=8)

    # Panel 2 — Precision comparison
    axes[1].bar(
        [i - w / 2 for i in x],
        plot_df["xgb_precision"],
        width=w,
        label="XGBoost",
        color="#4472C4",
    )
    axes[1].bar(
        [i + w / 2 for i in x],
        plot_df["base_precision"],
        width=w,
        label="Baseline",
        color="#ED7D31",
    )
    axes[1].set_title("Precision\n(of those flagged DNA, % correct)")
    axes[1].set_ylabel("Precision")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(grp_labels, rotation=45, ha="right", fontsize=8)
    axes[1].legend()

    # Panel 3 — Recall comparison
    axes[2].bar(
        [i - w / 2 for i in x],
        plot_df["xgb_recall"],
        width=w,
        label="XGBoost",
        color="#4472C4",
    )
    axes[2].bar(
        [i + w / 2 for i in x],
        plot_df["base_recall"],
        width=w,
        label="Baseline",
        color="#ED7D31",
    )
    axes[2].set_title("Recall\n(of actual DNAs, % identified)")
    axes[2].set_ylabel("Recall")
    axes[2].set_xticks(x)
    axes[2].set_xticklabels(grp_labels, rotation=45, ha="right", fontsize=8)
    axes[2].legend()

    plt.tight_layout()
    png_path = str(CHART_DIR / f"Performance_by_{label}.png")
    plt.savefig(png_path, dpi=150, bbox_inches="tight")
    plt.show()
    print(f"Saved chart → {png_path}")


print("\n" + "=" * 62)
print("SECTION 4 — PERFORMANCE BY DIMENSION")
print("=" * 62)

DIMENSIONS = [
    ("Specialty", "Specialty", 20),
    ("Age_Group", "Age_Group", 6),
    ("Ethnicity", "Ethnicity", 15),
    ("IMD Decile", "IMD_Decile", 10),
    ("Gender", "Gender", 5),
    ("First Attendance", "First_Attendance", 5),
    ("Appointment Type", "Appointment_Type", 10),
]

for col, label, top_n in DIMENSIONS:
    if col in data.columns:
        analyse_dimension(col, label, top_n=top_n)
    else:
        print(f"\n⚠  Column '{col}' not found — skipping.")

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 5 — Risk Band Distribution by Dimension
# ─────────────────────────────────────────────────────────────────────────────
print("\n" + "=" * 62)
print("SECTION 5 — RISK BAND % DISTRIBUTION BY DIMENSION")
print("=" * 62)

RISK_ORDER = ["Low", "Medium", "High", "Very High"]

for col, label, _ in DIMENSIONS:
    if col not in data.columns:
        continue
    pivot = (
        data.groupby([col, "Risk"], observed=True)
        .size()
        .unstack("Risk", fill_value=0)
        .reindex(columns=RISK_ORDER, fill_value=0)
    )
    pivot_pct = pivot.div(pivot.sum(axis=1), axis=0).mul(100).round(1)
    print(f"\n{label} — Risk band distribution (%):")
    print(pivot_pct.to_string())

print("\n✓  Analysis complete.")
