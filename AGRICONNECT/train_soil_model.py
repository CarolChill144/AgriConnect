# SYNTHETIC SOIL MODEL TRAINING
# -------------------------------------------------
# Goal: create plausible soil data, train a model, save soil_model.pkl
#
# Run this locally first:
#   pip install pandas scikit-learn joblib numpy
#
# After running, you will get:
#   - soil_model.pkl  (drop this into your Hugging Face repo)
#
# Then soil_model_utils.py will be able to load that model.

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_absolute_error
import joblib
import random


# ----------------------------
# 1. helper to build soil health score
# ----------------------------

def compute_soil_health_score(ph, oc, cec):
    """
    Returns a 0-100 soil score using agronomy-ish intuition:
    - pH close to ~6.5 = good
    - higher organic carbon = good
    - higher CEC (nutrient holding) = good
    """

    # pH scoring
    dist = abs(ph - 6.5)
    ph_score_raw = 10 - 2 * dist      # 10 max, lose 2 pts per pH unit away
    ph_score_raw = max(ph_score_raw, 0)

    # OC scoring (0% -> 0, ~3% -> 10)
    oc_score_raw = (oc / 3.0) * 10
    oc_score_raw = min(max(oc_score_raw, 0), 10)

    # CEC scoring (~0 -> 0, ~40 -> 10)
    cec_score_raw = (cec / 40.0) * 10
    cec_score_raw = min(max(cec_score_raw, 0), 10)

    # Weighted blend, scale to 0-100
    final_score = (
        0.4 * ph_score_raw +
        0.3 * oc_score_raw +
        0.3 * cec_score_raw
    ) * 10.0

    # clamp 0-100
    final_score = max(0, min(100, final_score))
    return final_score


# ----------------------------
# 2. generate synthetic data
# ----------------------------

def generate_one_farmer():
    """
    Create one plausible soil sample for a smallholder field.
    We'll also attach hectares, crop, last_yield_tpha so later the app
    can estimate cost and payback. Those extra columns aren't needed
    to train the regression model, but good to store for realism.
    """

    # Soil chemistry ranges chosen to look like southern African smallholder soils:
    # - Many are acidic (pH 4.5-6.5)
    # - Organic carbon often low (<2%)
    # - CEC moderate (4-20), sometimes higher on heavier clays

    ph = np.round(np.random.uniform(4.5, 7.2), 2)

    # if pH is very low (acidic, highly weathered soil),
    # organic carbon often also depleted. We'll bias that:
    if ph < 5.2:
        oc = np.round(np.random.uniform(0.3, 1.5), 2)   # % organic C
    else:
        oc = np.round(np.random.uniform(0.5, 2.8), 2)

    # texture: pick a random sand/silt/clay combo that sums to ~100
    sand = np.random.uniform(20, 80)     # %
    clay = np.random.uniform(5, 40)      # %
    silt = 100 - sand - clay

    # keep silt >= 0. If negative, fix by re-rolling.
    if silt < 0:
        sand = np.random.uniform(20, 60)
        clay = np.random.uniform(20, 50)
        silt = 100 - sand - clay

    sand = round(sand, 1)
    silt = round(silt, 1)
    clay = round(clay, 1)

    # CEC tends to increase with clay content. We'll bias it that way.
    base_cec = 4 + (clay * np.random.uniform(0.15, 0.4))
    cec = np.round(np.clip(base_cec + np.random.uniform(-2, 2), 3, 35), 2)

    # Hectares for this farmer
    hectares = round(np.random.uniform(0.5, 5.0), 2)

    # Crop choice (simplified)
    crop = random.choice(["maize", "soya", "chillies", "groundnuts"])

    # last_yield_tpha (tons/ha).
    # maize smallholder range: ~1.0 - 4.0 t/ha
    # others: ~0.5 - 3.5 t/ha
    if crop == "maize":
        last_yield_tpha = round(np.random.uniform(1.0, 4.0), 2)
    else:
        last_yield_tpha = round(np.random.uniform(0.5, 3.5), 2)

    # Now compute soil health score
    soil_health_score = compute_soil_health_score(ph, oc, cec)

    return {
        "ph": ph,
        "oc": oc,
        "cec": cec,
        "sand": sand,
        "silt": silt,
        "clay": clay,
        "hectares": hectares,
        "crop": crop,
        "last_yield_tpha": last_yield_tpha,
        "soil_health_score": soil_health_score,
    }


# ----------------------------
# 2b. build full synthetic dataset
# ----------------------------

rows = [generate_one_farmer() for _ in range(300)]
df = pd.DataFrame(rows)

print("Synthetic head():")
print(df.head())
print("\nDescribe():")
print(df.describe())


# ----------------------------
# 3. train/test split and model training
# ----------------------------

feature_cols = ["ph", "oc", "cec", "sand", "silt", "clay"]
target_col = "soil_health_score"

X = df[feature_cols].values
y = df[target_col].values

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42
)

model = RandomForestRegressor(
    n_estimators=200,
    random_state=42
)

model.fit(X_train, y_train)

y_pred = model.predict(X_test)

r2 = r2_score(y_test, y_pred)
mae = mean_absolute_error(y_test, y_pred)

print("\nModel evaluation on synthetic data:")
print(f"R²:  {r2:.3f}   (closer to 1 is better)")
print(f"MAE: {mae:.2f}  (avg absolute error in score points out of 100)")


# ----------------------------
# 4. save model to soil_model.pkl
# ----------------------------

joblib.dump(model, "soil_model.pkl")
print("\nSaved trained model -> soil_model.pkl")


# ----------------------------
# 5. show sample predictions so you can sanity check
# ----------------------------

sample = df.head(5).copy()
sample_features = sample[feature_cols].values
sample_pred = model.predict(sample_features)

print("\nSample predictions vs true score:")
out = pd.DataFrame({
    "ph": sample["ph"],
    "oc": sample["oc"],
    "cec": sample["cec"],
    "sand": sample["sand"],
    "silt": sample["silt"],
    "clay": sample["clay"],
    "true_score": sample["soil_health_score"].round(1),
    "pred_score": np.round(sample_pred, 1),
})
print(out)
