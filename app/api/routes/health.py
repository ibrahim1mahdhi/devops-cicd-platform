from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas import HealthRead

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthRead)
def liveness() -> HealthRead:
    """Liveness probe: the process is up. Does not touch the database."""
    s = get_settings()
    return HealthRead(status="ok", version=s.app_version, environment=s.environment)


@router.get("/health/ready", response_model=HealthRead, responses={503: {"model": HealthRead}})
def readiness(db: Session = Depends(get_db)):
    """Readiness probe: the API can reach PostgreSQL. Used by Docker and the deploy script."""
    s = get_settings()
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        body = HealthRead(status="unavailable", version=s.app_version, environment=s.environment, database="down")
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body.model_dump())
    return HealthRead(status="ok", version=s.app_version, environment=s.environment, database="up")
