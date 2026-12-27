import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.ml.features import (
    BASE,
    CATEGORIES,
    LAGS,
    MARKET,
    MISSING,
    TEMPORAL,
    make_features,
)
from app.ml.model import MODEL_PATH

DATA = MODEL_PATH.parents[2] / "checkpoint_3/data/transformed"


def dataset() -> pd.DataFrame:
    columns = BASE + CATEGORIES + ["fixture_id", "split", "y"]
    rows = pd.concat(
        pd.read_csv(DATA / f"epl_{outcome}_labeled_10min.csv.gz", usecols=columns)
        for outcome in ("home", "draw", "away", "over_2.5")
    ).reset_index(drop=True)
    rows = rows.sort_values("minutes_to_kickoff", ascending=False)
    history = rows.groupby(["fixture_id", "bookmaker", "outcome"])["p"]
    for n in LAGS:
        rows[f"p_previous_{n}m"] = history.shift(n // 5)
    return rows.sort_index()


def train() -> None:
    rows = dataset()
    x = make_features(rows)
    y = rows["y"]
    train_mask = y.notna() & rows["split"].eq("train")
    val = y.notna() & rows["split"].eq("validation")
    test = y.notna() & rows["split"].eq("test")

    numeric = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    preprocess = ColumnTransformer(
        [
            ("base", StandardScaler(), BASE),
            ("categories", OneHotEncoder(sparse_output=False), CATEGORIES),
            ("temporal", numeric, TEMPORAL),
            ("missing", "passthrough", MISSING),
            ("market", numeric, MARKET),
        ]
    )
    model = make_pipeline(preprocess, LogisticRegression(C=0.0001, max_iter=1000))
    model.fit(x[train_mask], y[train_mask])
    scores = model.predict_proba(x[val])[:, 1]
    p, r, thresholds = precision_recall_curve(y[val], scores)
    f1 = 2 * p * r / (p + r + 1e-10)
    threshold = float(thresholds[f1[:-1].argmax()])
    ap = average_precision_score(y[test], model.predict_proba(x[test])[:, 1])
    print(f"threshold={threshold:.6f} test AP={ap:.6f}")
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump((model, threshold), MODEL_PATH, compress=3)


if __name__ == "__main__":
    train()
