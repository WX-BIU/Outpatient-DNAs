"""Shared SHAP computation, decoding and plotting helpers for the per-site DNA
models, used by Train_XGBoost_Site.py (computes + persists SHAP artifacts per
site), Feature_Importance_Analysis.py (cross-site comparison from persisted
artifacts) and Specialty_SHAP_Analysis.py (per-specialty breakdown, also from
persisted artifacts - no retraining or recomputation needed).

Column lists (one_hot_encode etc.) are imported from feature_lists.py rather
than hardcoded here - see that module's docstring for why.
"""

import json
import os
import pickle
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import shap

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "forecast"))
from feature_lists import one_hot_encode as ONE_HOT_PARENT_FIELDS

SHAP_SAMPLE_SIZE = 20_000   # rows SHAP is computed on per site
PLOT_SAMPLE_SIZE = 5_000    # subsample used purely for beeswarm/strip rendering
RANDOM_STATE = 42
RISK_QUANTILE = 0.90        # top-decile predicted probability = "high DNA risk" cohort

NHS_BLUE = "#005eb8"
NHS_PINK = "#ae2573"

_ARTIFACT_FILES = {
    "X_sample": "shap_X_sample.parquet",
    "shap_values": "shap_values.npy",
    "y_proba_sample": "shap_y_proba_sample.npy",
    "meta": "shap_meta.json",
}


# ── Sampling ──────────────────────────────────────────────────────────────────

def sample_for_shap(X_test, n=SHAP_SAMPLE_SIZE, random_state=RANDOM_STATE):
    """Row sample SHAP is computed on. TreeExplainer cost scales with tree/
    feature complexity, not row count beyond this cap, so a fixed-size sample
    keeps compute time roughly constant across sites regardless of raw data size."""
    if len(X_test) <= n:
        return X_test.reset_index(drop=True)
    return X_test.sample(n=n, random_state=random_state).reset_index(drop=True)


def subsample_for_plot(X_sample, shap_values, n=PLOT_SAMPLE_SIZE, random_state=RANDOM_STATE):
    """Further subsample purely for beeswarm/strip-plot legibility - too many
    points overplots and is no more informative than a few thousand."""
    if len(X_sample) <= n:
        return X_sample, shap_values
    rng = np.random.RandomState(random_state)
    idx = np.sort(rng.choice(len(X_sample), size=n, replace=False))
    return X_sample.iloc[idx].reset_index(drop=True), shap_values[idx]


# ── SHAP computation ────────────────────────────────────────────────────────

def compute_shap_values(model, X_sample):
    """shap.TreeExplainer(model).shap_values(X_sample). Binary XGBClassifier
    returns a single (N,F) array + scalar expected_value directly (XGBoost's
    binary objective has one underlying score function, unlike e.g. a random
    forest classifier which can return a per-class list) - the isinstance
    checks below are defensive in case a future shap/model change returns the
    list form instead.

    Values are margin/log-odds space, not probability - label chart axes
    accordingly.
    """
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_sample)
    if isinstance(shap_values, list):
        shap_values = shap_values[-1]  # positive (DNA) class
    shap_values = np.asarray(shap_values, dtype=np.float32)

    expected_value = explainer.expected_value
    if isinstance(expected_value, (list, np.ndarray)):
        expected_value = np.asarray(expected_value).reshape(-1)[-1]
    return shap_values, float(expected_value)


# ── Persistence ─────────────────────────────────────────────────────────────

def save_shap_artifacts(out_dir, X_sample, shap_values, y_proba_sample, expected_value, feature_names):
    os.makedirs(out_dir, exist_ok=True)
    X_sample[list(feature_names)].to_parquet(
        os.path.join(out_dir, _ARTIFACT_FILES["X_sample"]), index=False
    )
    np.save(os.path.join(out_dir, _ARTIFACT_FILES["shap_values"]), np.asarray(shap_values, dtype=np.float32))
    np.save(os.path.join(out_dir, _ARTIFACT_FILES["y_proba_sample"]), np.asarray(y_proba_sample, dtype=np.float32))

    meta = {
        "site": os.path.basename(os.path.normpath(out_dir)),
        "expected_value": float(expected_value),
        "n_rows": int(len(X_sample)),
        "feature_names": list(feature_names),
        "sample_size": SHAP_SAMPLE_SIZE,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    with open(os.path.join(out_dir, _ARTIFACT_FILES["meta"]), "w") as f:
        json.dump(meta, f, indent=2)


def load_shap_artifacts(out_dir):
    """Raises FileNotFoundError if a site hasn't been evaluated yet - callers
    must handle this to degrade gracefully when not all sites are ready."""
    paths = {key: os.path.join(out_dir, fname) for key, fname in _ARTIFACT_FILES.items()}
    missing = [p for p in paths.values() if not os.path.exists(p)]
    if missing:
        raise FileNotFoundError(f"Missing SHAP artifact(s) in {out_dir}: {missing}")

    with open(paths["meta"]) as f:
        meta = json.load(f)

    return {
        "X_sample": pd.read_parquet(paths["X_sample"]),
        "shap_values": np.load(paths["shap_values"]),
        "y_proba_sample": np.load(paths["y_proba_sample"]),
        "feature_names": meta["feature_names"],
        "expected_value": meta["expected_value"],
        "meta": meta,
    }


# ── Decoding label-encoded columns ─────────────────────────────────────────

def load_label_decode_map(data_dir="Data"):
    """Loads ordinal_encoder_all_sites.pkl; zips feature_names_in_ with
    categories_ (confirmed to be in the same order - categories_[i] decodes
    feature_names_in_[i]). Literal float nan and the string 'missing' both
    decode to a single 'Missing/Unknown' label."""
    encoder_path = os.path.join(data_dir, "ordinal_encoder_all_sites.pkl")
    with open(encoder_path, "rb") as f:
        encoder = pickle.load(f)

    decode_map = {}
    for col, categories in zip(encoder.feature_names_in_, encoder.categories_):
        labels = {}
        for code, value in enumerate(categories):
            if (isinstance(value, float) and np.isnan(value)) or (
                isinstance(value, str) and value.strip().lower() == "missing"
            ):
                labels[code] = "Missing/Unknown"
            else:
                labels[code] = str(value)
        decode_map[col] = labels
    return decode_map


# ── One-hot grouping ────────────────────────────────────────────────────────

def parent_field_of(column, parent_fields=ONE_HOT_PARENT_FIELDS):
    """Longest-prefix match against f'{field}_'; None if not a one-hot dummy."""
    for field in sorted(parent_fields, key=len, reverse=True):
        if column.startswith(f"{field}_"):
            return field
    return None


def grouped_mean_abs_shap(shap_values, feature_names, decode_map):
    """One row per logical feature: feature, mean_abs_shap, kind
    (one_hot|label_encoded|numeric). One-hot dummy columns sharing a parent
    field are summed back into a single row, so a field split across many
    dummies (e.g. RTT Status) isn't undercounted against single-column features."""
    mean_abs = np.abs(shap_values).mean(axis=0)
    rows = {}
    for feature, value in zip(feature_names, mean_abs):
        parent = parent_field_of(feature)
        if parent is not None:
            key, kind = parent, "one_hot"
        elif feature in decode_map:
            key, kind = feature, "label_encoded"
        else:
            key, kind = feature, "numeric"
        row = rows.setdefault(key, {"feature": key, "mean_abs_shap": 0.0, "kind": kind})
        row["mean_abs_shap"] += float(value)

    return (
        pd.DataFrame(rows.values())
        .sort_values("mean_abs_shap", ascending=False)
        .reset_index(drop=True)
    )


# ── Cross-group comparison (reused for both cross-site and cross-specialty) ──

def universal_grouped_importance(group_dfs, top_n=20):
    """Features present in every group's top-N, with each group's mean|SHAP|
    alongside an overall average - mirrors the existing gain-based
    universal-feature comparison in Feature_Importance_Analysis.py, generalised
    to work for any {group_name: grouped_df} dict (sites or specialties)."""
    if not group_dfs:
        return pd.DataFrame()

    top_sets = {name: set(df.head(top_n)["feature"]) for name, df in group_dfs.items()}
    universal = set.intersection(*top_sets.values())

    rows = []
    for feature in sorted(universal):
        row = {"feature": feature}
        for name, df in group_dfs.items():
            match = df.loc[df["feature"] == feature, "mean_abs_shap"]
            row[name] = float(match.iloc[0]) if len(match) else 0.0
        rows.append(row)

    result = pd.DataFrame(rows)
    if not result.empty:
        value_cols = [c for c in result.columns if c != "feature"]
        result["avg_mean_abs_shap"] = result[value_cols].mean(axis=1)
        result = result.sort_values("avg_mean_abs_shap", ascending=False).reset_index(drop=True)
    return result


def unique_to_one_group(group_dfs, top_n=20):
    """Features in exactly one group's top-N - mirrors the existing
    unique-to-one-site logic in Feature_Importance_Analysis.py."""
    top_sets = {name: set(df.head(top_n)["feature"]) for name, df in group_dfs.items()}
    rows = []
    for name, feats in top_sets.items():
        others = set.union(*(s for k, s in top_sets.items() if k != name)) if len(top_sets) > 1 else set()
        for feature in feats - others:
            match = group_dfs[name].loc[group_dfs[name]["feature"] == feature, "mean_abs_shap"]
            rows.append({
                "group": name,
                "feature": feature,
                "mean_abs_shap": float(match.iloc[0]) if len(match) else 0.0,
            })

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(["group", "mean_abs_shap"], ascending=[True, False]).reset_index(drop=True)
    return df


# ── Plots ───────────────────────────────────────────────────────────────────

def plot_shap_beeswarm(shap_plot, X_plot, out_path, site_name, max_display=20, figsize=(16, 10)):
    """Widened SHAP beeswarm (default shap output is too narrow to read the
    spread - this is the direct fix for that)."""
    shap.summary_plot(shap_plot, X_plot, max_display=max_display, show=False)
    fig = plt.gcf()
    fig.set_size_inches(*figsize)
    plt.title(f"SHAP Summary — {site_name}")
    plt.tight_layout()
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_grouped_importance_bar(grouped_df, out_path, site_name, top_n=20, title=None):
    """'Most important features' view that doesn't undercount one-hot fields
    fragmented across many dummy columns."""
    top = grouped_df.head(top_n).sort_values("mean_abs_shap")
    fig, ax = plt.subplots(figsize=(10, max(4, len(top) * 0.4)))
    ax.barh(top["feature"], top["mean_abs_shap"], color=NHS_BLUE)
    ax.set_xlabel("Mean |SHAP value|")
    ax.set_title(title or f"Most Important Features (SHAP) — {site_name}")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_categorical_shap_breakdown(shap_plot, X_plot, feature_names, decode_map, out_path, site_name,
                                     top_n_features=6, top_n_categories=10):
    """The fix for 'doesn't show which value within the encoded values is
    creating the force': for the top label-encoded features, plot the SHAP
    spread against the actual decoded category rather than a continuous
    colour-scaled integer code. X_plot must be a DataFrame with columns
    matching feature_names, in the same row order as shap_plot."""
    label_cols = [f for f in feature_names if f in decode_map]
    if not label_cols:
        return

    mean_abs = np.abs(shap_plot).mean(axis=0)
    col_index = {f: i for i, f in enumerate(feature_names)}
    ranked = sorted(label_cols, key=lambda f: mean_abs[col_index[f]], reverse=True)[:top_n_features]

    fig, axes = plt.subplots(len(ranked), 1, figsize=(14, 3.2 * len(ranked)))
    axes = [axes] if len(ranked) == 1 else axes

    for ax, feature in zip(axes, ranked):
        idx = col_index[feature]
        codes = X_plot[feature].to_numpy()
        values = shap_plot[:, idx]
        labels = decode_map[feature]
        decoded = pd.Series([labels.get(int(c), "Missing/Unknown") for c in codes])

        top_categories = decoded.value_counts().head(top_n_categories).index.tolist()
        plot_df = pd.DataFrame({"category": decoded, "shap": values})
        plot_df["category"] = plot_df["category"].where(plot_df["category"].isin(top_categories), "Other")
        order = plot_df.groupby("category")["shap"].mean().sort_values(ascending=False).index.tolist()

        sns.boxplot(data=plot_df, y="category", x="shap", order=order, ax=ax, color=NHS_BLUE, fliersize=2)
        ax.axvline(0, color="grey", linewidth=0.8)
        ax.set_title(feature)
        ax.set_xlabel("SHAP value")
        ax.set_ylabel("")

    fig.suptitle(f"Which category is driving each feature — {site_name}", y=1.0)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_high_risk_drivers(shap_values, X_sample, y_proba_sample, out_path, site_name,
                            top_n=20, risk_quantile=RISK_QUANTILE):
    """Mean signed SHAP among the highest-risk cohort vs. the population mean -
    answers 'what's leading to the highest levels of DNA prediction', distinct
    from global importance."""
    threshold = np.quantile(y_proba_sample, risk_quantile)
    high_risk_mask = y_proba_sample >= threshold
    feature_names = list(X_sample.columns)

    pop_mean = shap_values.mean(axis=0)
    cohort_mean = shap_values[high_risk_mask].mean(axis=0)
    diff = cohort_mean - pop_mean

    df = pd.DataFrame({"feature": feature_names, "diff": diff})
    top = df.reindex(df["diff"].abs().sort_values(ascending=False).index).head(top_n)
    top = top.sort_values("diff")

    colors = [NHS_PINK if v > 0 else NHS_BLUE for v in top["diff"]]
    fig, ax = plt.subplots(figsize=(10, max(4, len(top) * 0.4)))
    ax.barh(top["feature"], top["diff"], color=colors)
    ax.axvline(0, color="grey", linewidth=0.8)
    ax.set_xlabel(
        f"Mean SHAP, highest-risk {int(round((1 - risk_quantile) * 100))}% of appointments "
        "vs. population avg"
    )
    ax.set_title(f"What's Driving the Highest-Risk Predictions — {site_name}")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_observed_dna_rate_panel(X_test, y_test, decode_map, grouped_df, out_path, site_name,
                                  top_n_fields=6, top_n_categories=8, min_n=30, csv_path=None):
    """No SHAP involved - observed DNA rate by category for the top fields
    from the grouped-importance ranking, against the site baseline. No model
    literacy required to read; the chart most likely to land with non-technical
    stakeholders and be cross-checkable against their own experience."""
    y = pd.Series(np.asarray(y_test)).reset_index(drop=True)
    baseline_rate = y.mean() * 100

    candidate_fields = grouped_df.loc[grouped_df["kind"] != "numeric", "feature"].head(top_n_fields).tolist()
    if not candidate_fields:
        return

    X_test = X_test.reset_index(drop=True)
    fig, axes = plt.subplots(len(candidate_fields), 1, figsize=(10, 3.2 * len(candidate_fields)))
    axes = [axes] if len(candidate_fields) == 1 else axes
    csv_rows = []

    for ax, field in zip(axes, candidate_fields):
        if field in decode_map:
            codes = X_test[field].to_numpy()
            labels = decode_map[field]
            categories = pd.Series([labels.get(int(c), "Missing/Unknown") for c in codes])
        else:
            dummy_cols = [c for c in X_test.columns if parent_field_of(c) == field]
            sub = X_test[dummy_cols]
            categories = sub.idxmax(axis=1).str.replace(f"{field}_", "", regex=False)
            categories = categories.where(sub.sum(axis=1) > 0, "Missing/Unknown")

        rate_df = pd.DataFrame({"category": categories, "dna": y})
        counts = rate_df["category"].value_counts()
        keep = counts[counts >= min_n].head(top_n_categories).index
        rate_df["category"] = rate_df["category"].where(rate_df["category"].isin(keep), "Other")

        rates = rate_df.groupby("category")["dna"].mean().mul(100)
        n_per_category = rate_df.groupby("category").size()
        order = [c for c in rates.sort_values(ascending=False).index if c != "Other"]
        if "Other" in rates.index:
            order.append("Other")
        rates = rates.loc[order]

        for category, rate in rates.items():
            csv_rows.append({
                "field": field,
                "category": category,
                "n": int(n_per_category[category]),
                "observed_dna_rate_pct": float(rate),
                "site_baseline_dna_rate_pct": float(baseline_rate),
            })

        ax.barh(rates.index, rates.values, color=NHS_BLUE)
        ax.axvline(baseline_rate, color=NHS_PINK, linestyle="--", linewidth=1,
                   label=f"Site baseline ({baseline_rate:.1f}%)")
        ax.set_xlabel("Observed DNA rate (%)")
        ax.set_title(field)
        ax.legend(loc="lower right", fontsize=8)

    fig.suptitle(f"Observed DNA Rate by Category — {site_name}", y=1.0)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    if csv_path:
        pd.DataFrame(csv_rows).to_csv(csv_path, index=False)


def plot_universal_grouped_importance(universal_df, out_path, title="Universal SHAP Drivers"):
    if universal_df.empty:
        return
    df = universal_df.sort_values("avg_mean_abs_shap")
    fig, ax = plt.subplots(figsize=(10, max(4, len(df) * 0.4)))
    ax.barh(df["feature"], df["avg_mean_abs_shap"], color=NHS_PINK)
    ax.set_xlabel("Average mean |SHAP value|")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ── Part C: per-specialty breakdown ─────────────────────────────────────────

def shap_by_specialty(out_dir, decode_map, specialty_prefix="Specialty_", min_rows=50):
    """Reuses a site's already-persisted SHAP sample (no retraining, no extra
    SHAP compute) and splits it by which Specialty_* one-hot dummy is set -
    respecting interactions with Specialty since the model was trained
    jointly, unlike a naive re-slice of a global importance table. Specialties
    with fewer than min_rows sampled rows are skipped (too few to trust) and
    reported, not silently dropped.

    Returns {specialty_name: {"grouped": df, "X": DataFrame, "shap_values": ndarray}} -
    the grouped magnitude-only ranking plus the raw per-row data needed for a
    directional chart (beeswarm) per specialty."""
    artifacts = load_shap_artifacts(out_dir)
    X_sample = artifacts["X_sample"]
    shap_values = artifacts["shap_values"]
    feature_names = artifacts["feature_names"]

    specialty_cols = [f for f in feature_names if f.startswith(specialty_prefix)]
    if not specialty_cols:
        print(f"[shap_by_specialty] No '{specialty_prefix}*' columns found in {out_dir}")
        return {}

    specialty_data = {}
    skipped = []
    for col in specialty_cols:
        mask = X_sample[col].to_numpy().astype(bool)
        n_rows = int(mask.sum())
        specialty_name = col[len(specialty_prefix):]
        if n_rows < min_rows:
            skipped.append((specialty_name, n_rows))
            continue
        specialty_data[specialty_name] = {
            "grouped": grouped_mean_abs_shap(shap_values[mask], feature_names, decode_map),
            "X": X_sample.loc[mask].reset_index(drop=True),
            "shap_values": shap_values[mask],
        }

    if skipped:
        print(
            f"[shap_by_specialty] Skipped {len(skipped)} specialt(y/ies) with < {min_rows} "
            f"sampled rows: {skipped}"
        )
    return specialty_data


def save_specialty_shap_outputs(specialty_data, out_dir, site_name, top_n=15):
    """Per specialty: importance CSV + top-N bar chart + a directional
    beeswarm. Across all specialties in this site: a universal-drivers
    table/plot and a unique-to-one-specialty table, reusing the same
    comparison logic as the cross-site view. specialty_data is the dict
    returned by shap_by_specialty()."""
    os.makedirs(out_dir, exist_ok=True)

    for specialty_name, data in specialty_data.items():
        safe_name = re.sub(r'[\\/:*?"<>|]', "_", specialty_name).strip() or "unknown"
        grouped_df = data["grouped"]

        grouped_df.to_csv(os.path.join(out_dir, f"shap_importance_{safe_name}.csv"), index=False)
        plot_grouped_importance_bar(
            grouped_df,
            os.path.join(out_dir, f"shap_importance_{safe_name}.png"),
            site_name,
            top_n=top_n,
            title=f"Most Important Features — {site_name} / {specialty_name}",
        )

        X_plot, shap_plot = subsample_for_plot(data["X"], data["shap_values"])
        plot_shap_beeswarm(
            shap_plot, X_plot,
            os.path.join(out_dir, f"shap_beeswarm_{safe_name}.png"),
            f"{site_name} / {specialty_name}",
        )

    specialty_grouped = {name: data["grouped"] for name, data in specialty_data.items()}
    if len(specialty_grouped) < 2:
        return

    universal_df = universal_grouped_importance(specialty_grouped, top_n=top_n)
    universal_df.to_csv(
        os.path.join(out_dir, "shap_importance_universal_across_specialties.csv"), index=False
    )
    plot_universal_grouped_importance(
        universal_df,
        os.path.join(out_dir, "shap_importance_universal_across_specialties.png"),
        title=f"Universal Drivers Across Specialties — {site_name}",
    )

    unique_df = unique_to_one_group(specialty_grouped, top_n=top_n)
    unique_df.to_csv(
        os.path.join(out_dir, "shap_importance_unique_to_specialty.csv"), index=False
    )
