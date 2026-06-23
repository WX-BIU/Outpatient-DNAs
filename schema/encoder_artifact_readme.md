# Model & encoder artifacts

These binary artifacts are produced by the training pipeline and are required
at inference time, but are not stored in this repository (they live in the
private `Data/` folder, which is gitignored). This note describes their
structure so a developer can regenerate or substitute them.

## `ordinal_encoder_all_sites.pkl`
A scikit-learn `OrdinalEncoder` (`handle_unknown='use_encoded_value'`,
`unknown_value=-1`) fitted on the union of unique values, per site, for the
categorical columns listed in `label_encode` in `Train_Label_Encoder_All_Trust.py`.
Produced by `Train_Label_Encoder_All_Trust.py`.

## `DNA_Encoder.pkl`
Legacy/alternate label encoder artifact referenced by older scripts. Same
shape as above — a fitted scikit-learn encoder pickled to disk.

## `xgboost_DNA_<site>.json`
An `xgboost.XGBClassifier` model (saved via `model.save_model()`), one per
Trust site (`Whipps Cross`, `Newham`, `Royal London`, `St Barts`). Trained by
`Train_XGBoost_Site.py`. The feature names the model expects are in
`schema/model_feature_list.json`.

## `xgboost_DNA_<site>_features.csv`
A single-column CSV (`feature`) listing the exact ordered feature names the
corresponding model was trained on — used at inference time to align
incoming data to the model's expected columns. See `schema/model_feature_list.json`
for an example feature list (Whipps Cross).

## `Corrected_Column_Types.csv`
A headerless two-column CSV (`column_name, dtype`) used to coerce extracted
SQL data into the dtypes expected by the model (`int64`/`int32`, `bool`,
`date`, `float64`/`float32`). Any column not listed is left as-is.
