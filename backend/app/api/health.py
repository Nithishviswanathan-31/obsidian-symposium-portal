from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.db.session import FirestoreDatabase, get_database
from app.schemas.health import LivenessResponse, ReadinessResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=LivenessResponse)
def liveness() -> LivenessResponse:
    """Report process liveness without implying dependency readiness."""
    return LivenessResponse()


@router.get("/ready", response_model=ReadinessResponse, responses={503: {"model": ReadinessResponse}})
def readiness(response: Response, database: Annotated[FirestoreDatabase, Depends(get_database)]) -> ReadinessResponse:
    reachable = database.reachable()
    response.status_code = 200 if reachable else 503
    response.headers["Cache-Control"] = "no-store"
    return ReadinessResponse(
        status="ready" if reachable else "not_ready",
        firestore_configured=database.configured,
        firestore_reachable=reachable,
    )
