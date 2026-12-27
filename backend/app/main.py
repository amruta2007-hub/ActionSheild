from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os

from app.api.routes.health import router as health_router
from app.api.routes.gateway import router as gateway_router
from app.api.routes.security import router as security_router
from app.api.routes.agent import router as agent_router
from app.database.database import init_database


app = FastAPI(
    title="ActionShield API",
    description="Backend foundation for AI agent security and authorization.",
    version="0.1.0",
)

cors_origins = ["http://localhost:5173"]


def get_cors_origins() -> list[str]:
    origins = ["http://localhost:5173"]
    configured_cors_origins = os.getenv("ACTIONSHIELD_CORS_ORIGINS")
    if configured_cors_origins:
        origins.extend(
            origin.strip()
            for origin in configured_cors_origins.split(",")
            if origin.strip()
        )
    return list(dict.fromkeys(origins))


cors_origins = get_cors_origins()

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(cors_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_database()


app.include_router(health_router, prefix="/api")
app.include_router(security_router, prefix="/api")
app.include_router(gateway_router, prefix="/api")
app.include_router(agent_router, prefix="/api")
