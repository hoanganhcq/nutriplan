import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.request_limits import RequestLimitMiddleware
from app.core.staging_access import StagingAccessMiddleware
from app.routers.assessment_explanations import router as assessment_explanations_router
from app.routers.auth import router as auth_router
from app.routers.consents import router as consents_router
from app.routers.dev import router as dev_router
from app.routers.dishes import router as dishes_router
from app.routers.events import router as events_router
from app.routers.health import router as health_router
from app.routers.households import alias_router as household_alias_router
from app.routers.households import router as households_router
from app.routers.meals import router as meals_router
from app.routers.members import router as members_router
from app.routers.menu_plans import router as menu_plans_router
from app.routers.profiles import router as profiles_router
from app.routers.rules import router as rules_router
from app.routers.sessions import router as sessions_router
from app.services import region_learning, vision_feedback

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app):
    if settings.vision_provider == "vietfood" or (
        settings.vision_provider == "http" and settings.vision_http_fallback_local
    ):
        from app.services import vietfood

        await run_in_threadpool(vietfood.initialize)
    stop = asyncio.Event()
    workers = []
    if vision_feedback.enabled():
        workers.append(asyncio.create_task(vision_feedback.run_worker(stop)))
    if settings.continuous_learning_enabled:
        workers.append(asyncio.create_task(region_learning.run_worker(stop)))
    testing_runner = None
    if settings.testing_console_enabled:
        from app.testing.runner import TestingRunner

        root = Path(__file__).resolve().parents[2]
        testing_runner = TestingRunner(root / settings.testing_console_dir)
        _app.state.testing_runner = testing_runner
    try:
        yield
    finally:
        stop.set()
        await asyncio.gather(*workers)
        if testing_runner is not None:
            await run_in_threadpool(testing_runner.close)


# 1. Khởi tạo FastAPI
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Backend API for AI Meal Analysis System",
    lifespan=lifespan,
    docs_url=None if settings.environment == "production" else "/docs",
    redoc_url=None if settings.environment == "production" else "/redoc",
)


# 2. Cấu hình CORS
app.add_middleware(RequestLimitMiddleware, max_bytes=settings.max_request_bytes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Outermost: unauthorized requests cannot bypass via CORS or multipart parsing.
app.add_middleware(
    StagingAccessMiddleware,
    enabled=settings.staging_access_enabled,
    token=(
        settings.staging_access_token.get_secret_value()
        if settings.staging_access_token is not None
        else None
    ),
)


# 3. Xử lý lỗi nghiệp vụ
@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    error = {"code": exc.code, "message": exc.message}
    if exc.details is not None:
        error["details"] = jsonable_encoder(exc.details)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": error},
    )


# 4. Xử lý lỗi HTTP
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):

    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": "HTTP_ERROR", "message": str(exc.detail)}},
        headers=exc.headers,
    )


# 5. Xử lý lỗi dữ liệu đầu vào
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    if request.url.path.startswith("/internal/testing/"):
        errors = [{"type": item["type"], "msg": item["msg"]} for item in errors]
    elif request.url.path.startswith("/auth/"):
        errors = [
            {
                key: value
                for key, value in error.items()
                if key in {"type", "loc", "msg"}
            }
            for error in errors
        ]
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request data is invalid.",
                "details": jsonable_encoder(errors),
            }
        },
    )


# 6. Xử lý lỗi server không dự kiến
@app.exception_handler(Exception)
async def unexpected_exception_handler(request: Request, exc: Exception):

    # Không log ảnh, request body hoặc dữ liệu sức khỏe cá nhân.
    logger.error("Unhandled %s at %s", type(exc).__name__, request.url.path)

    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected server error occurred.",
            }
        },
    )


# 7. Đăng ký router
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(households_router)
app.include_router(household_alias_router)
app.include_router(sessions_router)
app.include_router(profiles_router)
app.include_router(consents_router)
app.include_router(assessment_explanations_router)
app.include_router(members_router)
app.include_router(dishes_router)
app.include_router(meals_router)
app.include_router(menu_plans_router)
app.include_router(rules_router)
if settings.environment != "production":
    app.include_router(dev_router)
app.include_router(events_router)
if settings.testing_console_enabled:
    from app.routers import testing

    app.add_exception_handler(testing.QAAuthenticationRequired, testing.challenge)
    app.include_router(testing.router)
