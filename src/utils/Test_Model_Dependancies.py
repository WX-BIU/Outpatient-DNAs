import xgboost as xgb
import pandas as pd

sites = ['Whipps Cross', 'Royal London', 'Newham', 'St Barts']

for site in sites:
    model = xgb.XGBClassifier()
    model.load_model(f'Data/xgboost_DNA_{site}.json')
    features = model.get_booster().feature_names
    print(f"{site}: {len(features)} features")


feature_sets = {}

for site in sites:
    model = xgb.XGBClassifier()
    model.load_model(f'Data/xgboost_DNA_{site}.json')
    feature_sets[site] = set(model.get_booster().feature_names)

# Features in Whipps Cross but not Royal London
only_in_wc = feature_sets['Whipps Cross'] - feature_sets['Royal London']
print("Only in Whipps Cross:", only_in_wc)

# Features in Royal London but not Whipps Cross  
only_in_rl = feature_sets['Royal London'] - feature_sets['Whipps Cross']
print("Only in Royal London:", only_in_rl)