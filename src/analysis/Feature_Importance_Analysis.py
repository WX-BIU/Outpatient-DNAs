import os
import sys
from pathlib import Path

import xgboost as xgb
import pandas as pd
import matplotlib

matplotlib.use("Agg")  # headless - plt.show() below would otherwise block/hang
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import DATA_DIR
import shap_utils

TOP_N = 20

sites = ['Whipps Cross', 'Royal London', 'Newham', 'St Barts']

model_path = f"{DATA_DIR}/xgboost_DNA_{{site}}.json"

# ── 1. Load top N features per site ──────────────────────────────────────────

top_features = {}   # site -> list of feature names (ranked)
all_scores    = {}  # site -> full {feature: gain} dict

for site in sites:
    model = xgb.Booster()
    model.load_model(model_path.format(site=site))

    scores = model.get_score(importance_type='gain')
    all_scores[site] = scores

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_features[site] = [f for f, _ in ranked[:TOP_N]]
    print(f"{site}: {len(scores)} features in model, top {TOP_N} extracted")

# ── 2. Features in top N for ALL sites ───────────────────────────────────────

top_sets = {site: set(features) for site, features in top_features.items()}
universal = set.intersection(*top_sets.values())

print(f"\n{'='*60}")
print(f"Features in top {TOP_N} across ALL {len(sites)} sites ({len(universal)} found):")
print(f"{'='*60}")

universal_rows = []
for feature in sorted(universal):
    row = {'Feature': feature}
    for site in sites:
        row[site] = round(all_scores[site].get(feature, 0), 2)
    universal_rows.append(row)

universal_df = pd.DataFrame(universal_rows).set_index('Feature')
universal_df['Avg Gain'] = universal_df[sites].mean(axis=1).round(2)
universal_df = universal_df.sort_values('Avg Gain', ascending=False)
print(universal_df.to_string())

# ── 3. Features in top N for exactly ONE site ─────────────────────────────────

print(f"\n{'='*60}")
print(f"Features in top {TOP_N} for only ONE site:")
print(f"{'='*60}")

unique_rows = []
for site in sites:
    unique_to_site = top_sets[site] - set.union(*[s for k, s in top_sets.items() if k != site])
    for feature in unique_to_site:
        unique_rows.append({
            'Site': site,
            'Feature': feature,
            'Gain': round(all_scores[site].get(feature, 0), 2)
        })

unique_df = pd.DataFrame(unique_rows).sort_values(['Site', 'Gain'], ascending=[True, False])
print(unique_df.to_string(index=False))

# ── 4. Full top N table per site ──────────────────────────────────────────────

print(f"\n{'='*60}")
print(f"Top {TOP_N} features per site (ranked by gain):")
print(f"{'='*60}")

ranked_dfs = {}
for site in sites:
    ranked = sorted(all_scores[site].items(), key=lambda x: x[1], reverse=True)[:TOP_N]
    ranked_dfs[site] = pd.DataFrame(ranked, columns=['Feature', 'Gain']).assign(Rank=range(1, TOP_N + 1))
    print(f"\n{site}:")
    print(ranked_dfs[site].to_string(index=False))

# ── 5. Save results to CSV ────────────────────────────────────────────────────

output_path = f"{DATA_DIR}/"

universal_df.to_csv(output_path + "feature_importance_universal.csv")
unique_df.to_csv(output_path + "feature_importance_unique_to_site.csv", index=False)

for site, df in ranked_dfs.items():
    safe_site = site.replace("'", "")
    df.to_csv(output_path + f"feature_importance_top{TOP_N}_{safe_site}.csv", index=False)

print(f"\nCSV files saved to {output_path}")

# ── 6. Plot: universal features by avg gain ───────────────────────────────────

fig, ax = plt.subplots(figsize=(10, max(4, len(universal_df) * 0.4)))
bars = ax.barh(universal_df.index, universal_df['Avg Gain'], color='#005eb8')
ax.invert_yaxis()
ax.set_xlabel('Average Gain Across All Sites')
ax.set_title(f'Features in Top {TOP_N} Across All Sites')
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'{x:,.0f}'))
plt.tight_layout()
plt.savefig(output_path + "feature_importance_universal.png", dpi=150)
plt.show()

# ── 7. Plot: top N per site as a 2x2 grid ────────────────────────────────────

fig, axes = plt.subplots(2, 2, figsize=(18, 14))
axes = axes.flatten()

for i, site in enumerate(sites):
    df = ranked_dfs[site].sort_values('Gain')
    color = ['#ae2573' if f in universal else '#005eb8' for f in df['Feature']]
    axes[i].barh(df['Feature'], df['Gain'], color=color)
    axes[i].set_title(site, fontsize=13, fontweight='bold')
    axes[i].set_xlabel('Gain')
    axes[i].xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'{x:,.0f}'))

fig.suptitle(
    f'Top {TOP_N} Features by Site  |  Pink = also universal across all sites',
    fontsize=13
)
plt.tight_layout()
plt.savefig(output_path + "feature_importance_by_site.png", dpi=150)
plt.show()

# ── 8. SHAP-based grouped importance per site (from persisted artifacts) ──────
# Reads what Train_XGBoost_Site.py "<site>" --evaluate already computed and
# saved to Data/<site>/ - never recomputes SHAP itself, so this section is
# cheap and degrades gracefully if not every site has been re-evaluated yet.

decode_map = shap_utils.load_label_decode_map(DATA_DIR)
site_grouped = {}

for site in sites:
    site_out_dir = os.path.join(DATA_DIR, site)
    try:
        artifacts = shap_utils.load_shap_artifacts(site_out_dir)
    except FileNotFoundError:
        print(
            f'[{site}] No SHAP artifacts found - run '
            f'Train_XGBoost_Site.py "{site}" --evaluate first. Skipping.'
        )
        continue
    site_grouped[site] = shap_utils.grouped_mean_abs_shap(
        artifacts["shap_values"], artifacts["feature_names"], decode_map
    )

# ── 9. Cross-site "universal SHAP drivers" — mirrors the gain-based view ──────
# Lets leads see the gain-ranking (sections 1-7) and the SHAP-ranking agree
# side by side, rather than presenting SHAP as a black-box replacement.

if len(site_grouped) == len(sites):
    universal_shap_df = shap_utils.universal_grouped_importance(site_grouped, top_n=TOP_N)
    universal_shap_df.to_csv(f"{DATA_DIR}/shap_importance_universal.csv", index=False)
    shap_utils.plot_universal_grouped_importance(
        universal_shap_df, f"{DATA_DIR}/shap_importance_universal.png",
        title=f"Features in Top {TOP_N} Across All Sites (SHAP)",
    )
    print(f"Cross-site SHAP comparison saved to {DATA_DIR}/")
else:
    print(
        f"Skipping cross-site SHAP comparison - only "
        f"{len(site_grouped)}/{len(sites)} sites have SHAP artifacts."
    )

print("Done.")
