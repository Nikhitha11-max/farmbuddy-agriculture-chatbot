import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.services.language import resolve_language
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.ollama_service import OllamaError, OllamaService

router = APIRouter(prefix="/api")
logger = logging.getLogger("farmbuddy")


def get_ollama(request: Request) -> OllamaService:
    return request.app.state.ollama


@router.get("/health")
async def health():
    return {"status": "ok", "service": "farmbuddy-api"}


@router.get("/ai/status")
async def ai_status(service: OllamaService = Depends(get_ollama)):
    return await service.status()


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, service: OllamaService = Depends(get_ollama)):
    try:
        # Safe localized length-limit fallbacks use the normal response contract.
        # Malformed upstream data, unavailable models and timeouts remain errors.
        return ChatResponse(response=await service.generate_answer(request), language=resolve_language(request))
    except OllamaError as exc:
        logger.warning("Chat failure code=%s status=%s", exc.code, exc.status)
        return JSONResponse(status_code=exc.status, content={"detail": exc.message, "code": exc.code})
    except Exception as exc:
        # Never log exception text, URLs, payloads, or complete conversations.
        logger.error("Unexpected local AI failure type=%s", type(exc).__name__)
        return JSONResponse(status_code=502, content={
            "detail": "FarmBuddy could not prepare an answer. Please try again.",
            "code": "invalid_ai_response",
        })
