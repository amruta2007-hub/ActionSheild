from fastapi import APIRouter, Header, HTTPException, status

from app.gateway.execution_gateway import ExecutionGateway
from app.security.models import ActionRequest
from app.security.approver import resolve_trusted_approver


router = APIRouter(prefix="/gateway", tags=["gateway"])
gateway = ExecutionGateway()


@router.post("/execute", status_code=status.HTTP_200_OK)
def request_execution(request: ActionRequest) -> dict:
    return gateway.request_execution(request).to_dict()


@router.post("/approve/{request_id}")
def approve_execution(
    request_id: str,
    x_actionshield_approver_identity: str = Header(...),
    x_actionshield_approver_key: str = Header(...),
) -> dict:
    approver = resolve_trusted_approver(
        x_actionshield_approver_identity,
        x_actionshield_approver_key,
    )
    if approver is None:
        raise HTTPException(status_code=401, detail="Trusted approver identity or key is invalid.")
    if not approver.can_approve:
        raise HTTPException(status_code=403, detail="Trusted approver is not authorized to approve.")
    try:
        return gateway.approve_pending(request_id, approver).to_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/reject/{request_id}")
def reject_execution(
    request_id: str,
    x_actionshield_approver_identity: str = Header(...),
    x_actionshield_approver_key: str = Header(...),
) -> dict:
    approver = resolve_trusted_approver(
        x_actionshield_approver_identity,
        x_actionshield_approver_key,
    )
    if approver is None:
        raise HTTPException(status_code=401, detail="Trusted approver identity or key is invalid.")
    if not approver.can_reject:
        raise HTTPException(status_code=403, detail="Trusted approver is not authorized to reject.")
    try:
        return gateway.reject_pending(request_id, approver).to_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.get("/executions/{request_id}")
def get_execution(request_id: str) -> dict:
    record = gateway.get_record(request_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Execution request not found.")
    return record.to_dict()


@router.get("/executions")
def list_executions() -> dict:
    return {
        "count": len(gateway.list_records()),
        "executions": [record.to_dict() for record in gateway.list_records()],
    }


@router.get("/audit")
def list_audit_logs() -> dict:
    logs = gateway.list_audit_logs()
    return {"count": len(logs), "audit_logs": logs}


@router.get("/approvals/pending")
def list_pending_approvals() -> dict:
    approvals = gateway.list_pending_approvals()
    return {"count": len(approvals), "pending_approvals": approvals}
