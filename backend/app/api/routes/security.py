from fastapi import APIRouter

from app.security.engine import evaluate_action
from app.security.models import ActionRequest


router = APIRouter(prefix="/security", tags=["security"])


@router.post("/evaluate")
def evaluate_security_action(request: ActionRequest) -> dict:
    result = evaluate_action(request)
    return result.to_dict()
