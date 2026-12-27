import pandas as pd

LAGS = (5, 10, 30)
BASE = ["p", "price", "margin", "minutes_to_kickoff"]
CATEGORIES = ["bookmaker", "outcome"]
MISSING = [f"missing_{n}m" for n in LAGS]
TEMPORAL = [f"{prefix}delta_{n}m" for prefix in ("", "abs_") for n in LAGS]
MARKET = [
    "market_mean_p",
    "market_std_p",
    "market_range_p",
    "deviation_from_others",
    "abs_deviation_from_others",
    "market_mean_delta_10m",
    "available_bookmakers",
]


def make_features(rows: pd.DataFrame) -> pd.DataFrame:
    x = rows.copy()
    for n in LAGS:
        delta = x["p"] - x[f"p_previous_{n}m"].astype(float)
        x[f"delta_{n}m"] = delta
        x[f"abs_delta_{n}m"] = delta.abs()
        x[f"missing_{n}m"] = delta.isna().astype(int)

    market = x.groupby(["fixture_id", "outcome", "minutes_to_kickoff"])
    p = market["p"]
    count = p.transform("count")
    others = (p.transform("sum") - x["p"]) / (count - 1).where(count > 1)
    x["market_mean_p"] = p.transform("mean")
    x["market_std_p"] = p.transform("std")
    x["market_range_p"] = p.transform("max") - p.transform("min")
    x["deviation_from_others"] = x["p"] - others
    x["abs_deviation_from_others"] = x["deviation_from_others"].abs()
    x["market_mean_delta_10m"] = market["delta_10m"].transform("mean")
    x["available_bookmakers"] = count
    return x[BASE + CATEGORIES + TEMPORAL + MISSING + MARKET]
