from fastapi import FastAPI

from app.api.forward import router

app = FastAPI(title="Odds Movement Monitor")
app.include_router(router)
