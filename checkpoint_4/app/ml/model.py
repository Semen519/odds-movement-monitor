from functools import cache
from pathlib import Path

import joblib
from sklearn.pipeline import Pipeline

MODEL_PATH = Path(__file__).resolve().parents[2] / "artifacts/model.joblib"


@cache
def load_model() -> tuple[Pipeline, float]:
    pipeline, threshold = joblib.load(MODEL_PATH)
    return pipeline, threshold
