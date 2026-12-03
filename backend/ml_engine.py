"""GlucoVision AI 2.0 - ML engine adapted from the supplied Streamlit prototype.

Implemented estimators are intentionally limited to the three models in the
source implementation. The academic synopsis' TCN/GRU/CNN-GRU/XGBoost/SHAP
work is documented as planned research, not represented as implemented here.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    ExtraTreesRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.metrics import (
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    recall_score,
)

LOW = 70.0
HIGH = 180.0
HORIZONS = {"30 minutes": 30, "60 minutes": 60}
MODEL_OPTIONS = ["Random Forest", "Extra Trees", "Gradient Boosting"]


def make_demo_data(n: int = 900, seed: int = 7) -> pd.DataFrame:
    """Generate synthetic demo data. It is not a patient record."""
    rng = np.random.default_rng(seed)
    t = pd.date_range(end=pd.Timestamp.now().floor("5min"), periods=n, freq="5min")
    hour = t.hour.to_numpy() + t.minute.to_numpy() / 60
    daily = 112 + 24 * np.sin(2 * np.pi * (hour - 6) / 24)
    meal = np.zeros(n)
    for idx in range(40, n, 72):
        meal[idx:min(idx + 18, n)] += np.linspace(0, 55, min(18, n - idx))
        if idx + 18 < n:
            meal[idx + 18:min(idx + 48, n)] += np.linspace(55, 0, min(30, n - idx - 18))
    noise = rng.normal(0, 5, n)
    glucose = np.clip(
        daily + meal + noise + np.cumsum(rng.normal(0, 0.45, n)), 52, 260
    )
    carbs = np.zeros(n)
    insulin = np.zeros(n)
    for idx in range(40, n, 72):
        carbs[idx] = rng.uniform(25, 65)
        insulin[idx + 1:min(idx + 5, n)] = rng.uniform(0.5, 1.8)
    return pd.DataFrame({
        "timestamp": t,
        "glucose": glucose.round(1),
        "insulin": insulin,
        "carbs": carbs,
    })


def infer_columns(columns: list[str]) -> dict[str, str | None]:
    lower = {c: c.lower().strip() for c in columns}
    def first(predicate):
        return next((c for c in columns if predicate(lower[c])), None)
    return {
        "timestamp": first(lambda x: any(k in x for k in ("timestamp", "datetime", "date", "time"))),
        "glucose": first(lambda x: ("glucose" in x) or x in ("bg", "cgm", "glucose_mg_dl", "sg")) or (columns[0] if columns else None),
        "insulin": first(lambda x: "insulin" in x or x in ("bolus", "basal")),
        "carbs": first(lambda x: any(k in x for k in ("carb", "meal", "cho"))),
    }


def prepare_data(
    df: pd.DataFrame,
    time_col: str | None,
    glucose_col: str,
    insulin_col: str | None,
    carbs_col: str | None,
    interval: int = 5,
) -> pd.DataFrame:
    if glucose_col not in df.columns:
        raise ValueError("The selected glucose column was not found in the CSV.")
    out = pd.DataFrame(index=df.index)
    if time_col and time_col in df.columns:
        out["timestamp"] = pd.to_datetime(df[time_col], errors="coerce")
    else:
        out["timestamp"] = pd.date_range(
            "2025-01-01", periods=len(df), freq=f"{interval}min"
        )
    out["glucose"] = pd.to_numeric(df[glucose_col], errors="coerce")
    out["insulin"] = pd.to_numeric(df[insulin_col], errors="coerce") if insulin_col and insulin_col in df.columns else 0.0
    out["carbs"] = pd.to_numeric(df[carbs_col], errors="coerce") if carbs_col and carbs_col in df.columns else 0.0
    out = out.replace([np.inf, -np.inf], np.nan).dropna(subset=["glucose", "timestamp"])
    out = out.sort_values("timestamp").drop_duplicates("timestamp", keep="last").reset_index(drop=True)
    out["insulin"] = pd.to_numeric(out["insulin"], errors="coerce").fillna(0.0)
    out["carbs"] = pd.to_numeric(out["carbs"], errors="coerce").fillna(0.0)
    out["glucose"] = out["glucose"].astype(float)
    if out.empty:
        raise ValueError("No valid glucose readings were found. Check the selected CSV column.")
    return out


def feature_frame(raw: pd.DataFrame, interval: int = 5) -> pd.DataFrame:
    x = pd.DataFrame(index=raw.index)
    g = raw["glucose"].astype(float)
    for lag in [0, 1, 2, 3, 6, 9, 12]:
        x[f"glucose_lag_{lag}"] = g.shift(lag) if lag else g
    x["glucose_mean_3"] = g.rolling(3).mean()
    x["glucose_mean_6"] = g.rolling(6).mean()
    x["glucose_std_6"] = g.rolling(6).std().fillna(0)
    insulin = raw["insulin"].astype(float)
    carbs = raw["carbs"].astype(float)
    x["insulin_recent_30m"] = insulin.rolling(max(1, int(30 / interval))).sum()
    x["insulin_recent_60m"] = insulin.rolling(max(1, int(60 / interval))).sum()
    x["carbs_recent_30m"] = carbs.rolling(max(1, int(30 / interval))).sum()
    x["carbs_recent_60m"] = carbs.rolling(max(1, int(60 / interval))).sum()
    mins = raw["timestamp"].dt.hour * 60 + raw["timestamp"].dt.minute
    x["time_sin"] = np.sin(2 * np.pi * mins / 1440)
    x["time_cos"] = np.cos(2 * np.pi * mins / 1440)
    return x.replace([np.inf, -np.inf], np.nan)


def make_model(name: str):
    if name == "Random Forest":
        return RandomForestRegressor(
            n_estimators=180, max_depth=10, min_samples_leaf=3,
            random_state=42, n_jobs=-1,
        )
    if name == "Extra Trees":
        return ExtraTreesRegressor(
            n_estimators=180, max_depth=10, min_samples_leaf=3,
            random_state=42, n_jobs=-1,
        )
    if name == "Gradient Boosting":
        # Exact estimator in the supplied source: histogram-based gradient boosting.
        return HistGradientBoostingRegressor(
            max_iter=160, learning_rate=0.06, max_leaf_nodes=15,
            l2_regularization=1.0, random_state=42,
        )
    raise ValueError("Unsupported model selection.")


def classify(value: float) -> tuple[str, str, str]:
    if value < LOW:
        return "Predicted low", "low", "Below 70 mg/dL"
    if value > HIGH:
        return "Predicted high", "high", "Above 180 mg/dL"
    return "Within reference band", "normal", "70–180 mg/dL"


def safe_importance(model, features: list[str]) -> list[dict[str, Any]]:
    vals = getattr(model, "feature_importances_", None)
    if vals is None:
        vals = getattr(model, "feature_importances", None)
    if vals is None:
        return []
    rows = sorted(
        ({"label": f.replace("_", " "), "value": float(v)} for f, v in zip(features, vals)),
        key=lambda row: row["value"], reverse=True,
    )
    return rows[:10]


def train_for_horizon(raw: pd.DataFrame, horizon_minutes: int, interval: int, model_name: str):
    steps = max(1, int(round(float(horizon_minutes) / float(interval))))
    feats = feature_frame(raw, interval)
    target = raw["glucose"].shift(-steps)
    dataset = feats.join(target.rename("target")).replace([np.inf, -np.inf], np.nan).dropna()
    if len(dataset) < 40:
        raise ValueError(
            f"Only {len(dataset)} usable training rows remain for a {horizon_minutes}-minute forecast. "
            "At least 80 valid readings are required; more data may be needed for this horizon."
        )
    X, y = dataset.drop(columns="target"), dataset["target"]
    split = int(len(dataset) * 0.8)
    split = min(max(split, 1), len(dataset) - 5)
    model = make_model(model_name)
    model.fit(X.iloc[:split], y.iloc[:split])
    pred_test = model.predict(X.iloc[split:])
    actual_test = y.iloc[split:]
    rmse = float(np.sqrt(mean_squared_error(actual_test, pred_test)))
    mae = float(mean_absolute_error(actual_test, pred_test))
    model.fit(X, y)
    latest = feats.iloc[[-1]].replace([np.inf, -np.inf], np.nan)
    if latest.isna().any().any():
        raise ValueError("The latest CGM row has incomplete forecast features. Check recent glucose readings.")
    forecast = float(model.predict(latest)[0])
    return model, forecast, rmse, mae, actual_test, pred_test, list(X.columns)


def analyze_dataframe(
    df: pd.DataFrame,
    time_col: str | None = None,
    glucose_col: str | None = None,
    insulin_col: str | None = None,
    carbs_col: str | None = None,
    interval: int = 5,
    model_name: str = "Random Forest",
    range_name: str = "All readings",
    custom_low: float = 70.0,
    custom_high: float = 180.0,
    demo_mode: bool = False,
) -> dict[str, Any]:
    if interval not in (5, 10, 15):
        raise ValueError("Sampling interval must be 5, 10, or 15 minutes.")
    if model_name not in MODEL_OPTIONS:
        raise ValueError("Choose one of the available forecasting models.")
    if len(df) < 80:
        raise ValueError(f"Only {len(df)} CSV rows were supplied. At least 80 readings are required.")
    if glucose_col is None:
        glucose_col = infer_columns(list(df.columns))["glucose"]
    if glucose_col is None:
        raise ValueError("Could not identify a glucose column. Please map it manually.")
    raw = prepare_data(df, time_col, glucose_col, insulin_col, carbs_col, interval)
    if len(raw) < 80:
        raise ValueError(f"Only {len(raw)} valid readings remain after cleaning. At least 80 are required.")
    if raw["glucose"].nunique() < 2:
        raise ValueError("The selected glucose column contains no useful variation.")
    if (raw["glucose"] < 20).any() or (raw["glucose"] > 600).any():
        sanity_warning = "Some glucose values are outside the expected 20–600 mg/dL sanity range. Verify units and column mapping."
    else:
        sanity_warning = None

    latest = float(raw["glucose"].iloc[-1])
    status, status_key, status_detail = classify(latest)
    range_map = {
        "All readings": (float("-inf"), float("inf")),
        "Below 70 mg/dL": (float("-inf"), 70.0),
        "70–99 mg/dL": (70.0, 100.0),
        "100–139 mg/dL": (100.0, 140.0),
        "140–180 mg/dL": (140.0, 181.0),
        "Above 180 mg/dL": (181.0, float("inf")),
        "Custom range": (float(custom_low), float(custom_high) + 1e-9),
    }
    if range_name not in range_map:
        range_name = "All readings"
    low_bound, high_bound = range_map[range_name]
    mask = (raw["glucose"] >= low_bound) & (raw["glucose"] < high_bound)
    selected = raw.loc[mask, "glucose"]
    range_count = int(mask.sum())
    range_percent = float(range_count / len(raw) * 100)

    results = {}
    for label, minutes in HORIZONS.items():
        results[label] = train_for_horizon(raw, minutes, interval, model_name)
    r30, r60 = results["30 minutes"], results["60 minutes"]
    mean_glucose = float(raw["glucose"].mean())
    estimated_gmi = 3.31 + 0.02392 * mean_glucose
    in_target = float(((raw["glucose"] >= LOW) & (raw["glucose"] <= HIGH)).mean() * 100)

    metrics = []
    for label, result in results.items():
        _, _, rmse, mae, actual, pred, _ = result
        actual_flags = ((actual.to_numpy() < LOW) | (actual.to_numpy() > HIGH)).astype(int)
        pred_flags = ((pred < LOW) | (pred > HIGH)).astype(int)
        metrics.append({
            "horizon": label,
            "rmse": round(rmse, 2),
            "mae": round(mae, 2),
            "precision": round(float(precision_score(actual_flags, pred_flags, zero_division=0)), 3),
            "sensitivity": round(float(recall_score(actual_flags, pred_flags, zero_division=0)), 3),
            "f1": round(float(f1_score(actual_flags, pred_flags, zero_division=0)), 3),
        })

    def forecast_status(value):
        return {"label": classify(value)[0], "key": classify(value)[1], "detail": classify(value)[2]}

    features = safe_importance(r60[0], r60[6])
    trend = [
        {"timestamp": ts.strftime("%d %b %H:%M"), "value": round(float(val), 1)}
        for ts, val in zip(raw.tail(180)["timestamp"], raw.tail(180)["glucose"])
    ]
    recent = [
        {"timestamp": ts.strftime("%Y-%m-%d %H:%M"), "glucose": round(float(g), 1),
         "insulin": round(float(i), 3), "carbs": round(float(c), 2)}
        for ts, g, i, c in zip(raw.tail(30)["timestamp"], raw.tail(30)["glucose"], raw.tail(30)["insulin"], raw.tail(30)["carbs"])
    ]
    return {
        "meta": {
            "demoMode": bool(demo_mode),
            "updated": datetime.now().strftime("%I:%M %p"),
            "model": model_name,
            "estimator": {
                "Random Forest": "RandomForestRegressor",
                "Extra Trees": "ExtraTreesRegressor",
                "Gradient Boosting": "HistGradientBoostingRegressor",
            }[model_name],
            "interval": interval,
            "count": int(len(raw)),
            "timestampStart": raw["timestamp"].iloc[0].strftime("%Y-%m-%d %H:%M"),
            "timestampEnd": raw["timestamp"].iloc[-1].strftime("%Y-%m-%d %H:%M"),
            "warnings": [sanity_warning] if sanity_warning else [],
        },
        "overview": {
            "latest": round(latest, 1),
            "status": status,
            "statusKey": status_key,
            "statusDetail": status_detail,
            "mean": round(mean_glucose, 1),
            "timeInRange": round(in_target, 1),
            "gmi": round(estimated_gmi, 2),
            "rangeCount": range_count,
            "rangePercent": round(range_percent, 1),
            "rangeName": range_name,
            "rangeAverage": round(float(selected.mean()), 1) if range_count else None,
        },
        "forecasts": {
            "30": {"value": round(r30[1], 1), "status": forecast_status(r30[1]), "rmse": round(r30[2], 2), "mae": round(r30[3], 2)},
            "60": {"value": round(r60[1], 1), "status": forecast_status(r60[1]), "rmse": round(r60[2], 2), "mae": round(r60[3], 2)},
        },
        "trend": trend,
        "features": features,
        "metrics": metrics,
        "recent": recent,
        "safety": {
            "lowThreshold": LOW,
            "highThreshold": HIGH,
            "message": "Research prototype only. Do not use predictions or flags to make treatment, food, or insulin decisions.",
        },
    }
