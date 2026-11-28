import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.routers.transactions import router as api_router
from app.settings import settings

app = FastAPI(title="Spendly API", version="1.0.0")
logger = logging.getLogger(__name__)


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    return {
        "message": "Spendly API is running",
        "docs": "/docs",
        "health": "/api/health",
    }


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

app.include_router(api_router)


def error_response(
    *, code: str, message: str, status_code: int, details: object = None, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content=jsonable_encoder({
            "error": {"code": code, "message": message, "details": details}
        }),
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [
        {"field": error.get("loc", []), "message": error.get("msg", "Invalid value"), "type": error.get("type")}
        for error in exc.errors()
    ]
    return error_response(
        code="validation_error",
        message="Request validation failed",
        status_code=422,
        details=details,
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = "not_found" if exc.status_code == 404 else "http_error"
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return error_response(
        code=code,
        message=message,
        status_code=exc.status_code,
        headers=exc.headers,
    )


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Database request failed (%s)", type(exc).__name__)
    return error_response(
        code="database_unavailable",
        message="The database request could not be completed",
        status_code=503,
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled API exception (%s)", type(exc).__name__)
    return error_response(
        code="internal_error",
        message="An unexpected error occurred",
        status_code=500,
    )
