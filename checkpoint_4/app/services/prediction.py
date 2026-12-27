import pandas as pd

from app.ml.features import make_features
from app.ml.model import load_model
from app.schemas.prediction import PredictionRequest, PredictionResponse


def predict(request: PredictionRequest) -> PredictionResponse:
    target = request.model_dump(exclude={"others"})
    rows = pd.DataFrame([target, *(q.model_dump() for q in request.others)])
    for field in ("fixture_id", "outcome", "minutes_to_kickoff"):
        rows[field] = target[field]
    features = make_features(rows).iloc[:1]
    model, threshold = load_model()
    score = float(model.predict_proba(features)[0, 1])
    return PredictionResponse(
        anomaly_probability=score, threshold=threshold, is_anomaly=score >= threshold
    )
