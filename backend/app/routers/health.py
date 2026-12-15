from fastapi import APIRouter, Response

from app.core.config import settings
from app.schemas.health import HealthResponse
from app.services import health_service, llm_providers, local_explanation, medical_llm

router = APIRouter(tags=["Health"])


@router.get("/health/live")
def liveness():
    return {"status": "ok"}


@router.get("/health/ready")
def readiness(response: Response):
    # Probe the database/schema only; AI is optional for manual entry.
    ready = health_service.database_ready()
    response.status_code = 200 if ready else 503
    return {"status": "ok" if ready else "unavailable"}


@router.get("/services/explanation")
def explanation_status():
    remote_ok = (
        llm_providers.remote_configured()
        if llm_providers.enabled()
        else medical_llm.configured()
    )
    local_ok = local_explanation.status() == "ok"
    return {
        "status": "available" if (remote_ok or local_ok) else "unavailable",
        "provider": settings.llm_provider or "local_llama",
        "processing": "hybrid" if remote_ok else "local",
        "usesLlm": True,
    }


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse, "description": "Database unavailable"}},
)
def health_check(response: Response):
    result = health_service.health_check()
    if result.services.db == "down":
        response.status_code = 503
    return result


@router.get("/services/vision")
def vision_status():
    mode = health_service.vision_service.mode()
    status = (
        "available" if health_service.cached_vision_status() == "ok" else "unavailable"
    )
    vietfood_contract = (
        mode == "vietfood" or health_service.vision_service.uses_vietfood_http()
    )
    return {
        "status": status,
        "provider": mode,
        "processing": "local" if mode == "vietfood" else "external",
        "maxImages": 5,
        "supportedDishes": list(health_service.vietfood.supported_dish_labels()),
        "supports": {
            "referenceObject": not vietfood_contract,
            "portionConfidence": not vietfood_contract,
            "entityTypes": ["DISH"]
            if vietfood_contract
            else ["DISH", "INGREDIENT", "NON_FOOD"],
        },
    }
