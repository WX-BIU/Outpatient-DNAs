"""Per-specialty SHAP breakdown, for each site.

Answers the "should we split feature importance by service?" question raised
in the meeting properly: rather than retraining a separate model per specialty
(small-sample, unstable, and a different exercise from what the per-site
models already do), this reuses each site's *single* model's persisted SHAP
sample (written by `Train_XGBoost_Site.py "<site>" --evaluate`) and aggregates
each row's already-computed, jointly-modelled SHAP contribution by which
Specialty_* one-hot dummy is set - respecting interactions with Specialty
instead of ignoring them, and costing no extra training or SHAP compute.

Deliberately standalone: it does not retrain or touch the training pipeline at
all, only reads what a prior --evaluate run already persisted. Re-runnable on
its own, any time, independent of training:

    python src/analysis/Specialty_SHAP_Analysis.py
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import DATA_DIR
import shap_utils

sites = ['Whipps Cross', 'Royal London', 'Newham', 'St Barts']

decode_map = shap_utils.load_label_decode_map(DATA_DIR)

for site in sites:
    site_out_dir = os.path.join(DATA_DIR, site)
    specialty_out_dir = os.path.join(site_out_dir, "specialty_shap")

    try:
        specialty_data = shap_utils.shap_by_specialty(site_out_dir, decode_map)
    except FileNotFoundError:
        print(
            f'[{site}] No SHAP artifacts found - run '
            f'Train_XGBoost_Site.py "{site}" --evaluate first. Skipping.'
        )
        continue

    if not specialty_data:
        print(f"[{site}] No specialties had enough sampled rows to analyse. Skipping.")
        continue

    shap_utils.save_specialty_shap_outputs(specialty_data, specialty_out_dir, site)
    print(
        f"[{site}] Per-specialty SHAP breakdown for {len(specialty_data)} "
        f"specialt(y/ies) saved to {specialty_out_dir}/"
    )

print("Done.")
