FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /service
RUN useradd --create-home --uid 10001 api
COPY pyproject.toml alembic.ini ./
COPY app/ ./app/
RUN python -m pip install --no-cache-dir .
COPY migrations/ ./migrations/
COPY artifacts/model.joblib ./artifacts/model.joblib
USER api
EXPOSE 8000
CMD ["sh", "-c", "python -m alembic upgrade head && exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1"]
