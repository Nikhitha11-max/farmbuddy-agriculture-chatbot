import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.chat import router
from app.core.config import get_settings
from app.services.ollama_service import OllamaService

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    async with httpx.AsyncClient(
        base_url=settings.base_url,
        timeout=httpx.Timeout(settings.timeout, connect=min(5, settings.timeout)),
        trust_env=False,
        follow_redirects=False,
    ) as client:
        app.state.ollama = OllamaService(client, settings)
        yield


app = FastAPI(title="FarmBuddy API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
)
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(status_code=422, content={
        "detail": "Invalid question or conversation history. Questions must contain 1–4,000 characters; history must contain at most 5 completed exchanges and 24,000 characters.",
        "code": "invalid_request",
    })
