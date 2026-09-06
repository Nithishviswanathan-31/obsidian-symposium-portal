from fastapi import APIRouter

from app.schemas.health import LivenessResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=LivenessResponse)
def liveness() -> LivenessResponse:
    """Report process liveness without implying dependency readiness."""
    return LivenessResponse()
