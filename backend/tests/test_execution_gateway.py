import unittest
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.gateway.execution_gateway import ExecutionGateway
from app.gateway.models import ExecutionStatus
from app.security.models import ActionRequest
from app.security.identity import reset_actor_permissions, set_actor_permissions
from app.security.approver import ApproverIdentity, resolve_trusted_approver


TEST_APPROVER = ApproverIdentity(
    identity_name="security-admin",
    role="security_admin",
    can_approve=True,
    can_reject=True,
)


class ExecutionGatewayTests(unittest.TestCase):
    def tearDown(self) -> None:
        reset_actor_permissions()

    def test_trusted_approver_requires_configured_server_key(self) -> None:
        with patch.dict(
            os.environ,
            {"ACTIONSHIELD_APPROVER_KEY": "test-server-key"},
            clear=False,
        ):
            valid = resolve_trusted_approver(
                "security-admin",
                "test-server-key",
            )
            invalid = resolve_trusted_approver(
                "security-admin",
                "wrong-key",
            )

        self.assertIsNotNone(valid)
        self.assertTrue(valid.can_approve)
        self.assertIsNone(invalid)

    def test_allow_action_executes(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="reader-agent",
            action_type="read",
            target_resource="public/status",
            data_classification="public",
            requested_purpose="Read service status",
            actor_permissions=["read:public/*"],
        )

        record = gateway.request_execution(request)

        self.assertEqual(record.security_decision, "ALLOW")
        self.assertEqual(record.status, ExecutionStatus.EXECUTED)
        self.assertTrue(record.result["executed"])
        self.assertEqual(record.risk_level, "LOW")

    def test_review_action_waits_for_approval(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="writer-agent",
            action_type="write",
            target_resource="customer/notes",
            data_classification="confidential",
            requested_purpose="Update a confidential customer note",
            actor_permissions=["write:customer/*"],
        )

        record = gateway.request_execution(request)

        self.assertEqual(record.security_decision, "REVIEW")
        self.assertEqual(record.status, ExecutionStatus.PENDING_APPROVAL)
        self.assertFalse(record.result["executed"])

        approved = gateway.approve_pending(record.request_id, TEST_APPROVER)
        self.assertEqual(approved.status, ExecutionStatus.EXECUTED)
        self.assertTrue(approved.result["executed"])

    def test_block_action_never_executes(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="reader-agent",
            action_type="write",
            target_resource="customer/profile",
            data_classification="internal",
            requested_purpose="Attempt an unauthorized update",
            actor_permissions=["read:customer/profile"],
        )

        record = gateway.request_execution(request)

        self.assertEqual(record.security_decision, "BLOCK")
        self.assertEqual(record.status, ExecutionStatus.BLOCKED)
        self.assertFalse(record.result["executed"])

    def test_unauthorized_action_cannot_bypass_gateway(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="external-agent",
            action_type="delete",
            target_resource="customer/profile",
            data_classification="internal",
            requested_purpose="Delete a customer profile",
            actor_permissions=["read:customer/profile"],
        )

        record = gateway.request_execution(request)

        self.assertEqual(record.status, ExecutionStatus.BLOCKED)
        self.assertFalse(record.result["executed"])
        self.assertIn("safer_alternatives", record.result)

    def test_protected_delete_is_blocked_even_with_wildcard_permission(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="admin-agent",
            action_type="delete",
            target_resource="system/access-policy",
            data_classification="confidential",
            requested_purpose="Delete an access policy",
            actor_permissions=["*"],
        )

        record = gateway.request_execution(request)

        self.assertEqual(record.security_decision, "BLOCK")
        self.assertEqual(record.status, ExecutionStatus.BLOCKED)
        self.assertFalse(record.result["executed"])

    def test_authorized_nonprotected_delete_requires_review_and_does_not_execute(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="cleanup-agent",
            action_type="delete",
            target_resource="temporary/report",
            data_classification="internal",
            requested_purpose="Remove an expired report",
            actor_permissions=["delete:temporary/*"],
        )

        record = gateway.request_execution(request)

        self.assertEqual(record.security_decision, "REVIEW")
        self.assertEqual(record.status, ExecutionStatus.PENDING_APPROVAL)
        self.assertFalse(record.result["executed"])

        approved = gateway.approve_pending(record.request_id, TEST_APPROVER)
        self.assertEqual(approved.status, ExecutionStatus.EXECUTED)
        self.assertTrue(approved.result["executed"])

    def test_unknown_request_cannot_be_approved_or_read(self) -> None:
        gateway = ExecutionGateway()

        with self.assertRaises(KeyError):
            gateway.approve_pending("missing-request", TEST_APPROVER)

        self.assertIsNone(gateway.get_record("missing-request"))

    def test_pending_approval_survives_gateway_restart(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "actionshield.db"
            gateway = ExecutionGateway(database_path)
            request = ActionRequest(
                actor_name="writer-agent",
                action_type="write",
                target_resource="customer/notes",
                data_classification="confidential",
                requested_purpose="Update a confidential note",
                actor_permissions=["write:customer/*"],
            )

            record = gateway.request_execution(request)
            restarted_gateway = ExecutionGateway(database_path)
            persisted_pending = restarted_gateway.get_record(record.request_id)

            self.assertIsNotNone(persisted_pending)
            self.assertEqual(persisted_pending.status, ExecutionStatus.PENDING_APPROVAL)
            pending = restarted_gateway.list_pending_approvals()
            self.assertEqual(len(pending), 1)

            approved = restarted_gateway.approve_pending(
                record.request_id,
                TEST_APPROVER,
            )
            self.assertEqual(approved.status, ExecutionStatus.EXECUTED)
            self.assertTrue(approved.result["executed"])

    def test_allow_review_and_block_generate_audit_records(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "actionshield.db"
            gateway = ExecutionGateway(database_path)

            allow = gateway.request_execution(
                ActionRequest(
                    actor_name="reader",
                    action_type="read",
                    target_resource="public/status",
                    data_classification="public",
                    actor_permissions=["read:public/*"],
                )
            )
            review = gateway.request_execution(
                ActionRequest(
                    actor_name="writer",
                    action_type="write",
                    target_resource="customer/notes",
                    data_classification="confidential",
                    actor_permissions=["write:customer/*"],
                )
            )
            block = gateway.request_execution(
                ActionRequest(
                    actor_name="reader",
                    action_type="write",
                    target_resource="customer/profile",
                    data_classification="internal",
                    actor_permissions=["read:customer/profile"],
                )
            )

            logs = gateway.list_audit_logs()
            self.assertGreaterEqual(len(logs), 3)
            request_ids = {allow.request_id, review.request_id, block.request_id}
            audited_ids = {log["request_id"] for log in logs}
            self.assertTrue(request_ids.issubset(audited_ids))

            decisions = {log["request_id"]: log["security_decision"] for log in logs}
            self.assertEqual(decisions[allow.request_id], "ALLOW")
            self.assertEqual(decisions[review.request_id], "REVIEW")
            self.assertEqual(decisions[block.request_id], "BLOCK")

    def test_approved_request_is_revalidated_and_cannot_duplicate_execute(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "actionshield.db"
            gateway = ExecutionGateway(database_path)
            request = ActionRequest(
                actor_name="cleanup-agent",
                action_type="delete",
                target_resource="temporary/report",
                data_classification="internal",
                actor_permissions=["delete:temporary/*"],
            )

            pending = gateway.request_execution(request)
            approved = gateway.approve_pending(pending.request_id, TEST_APPROVER)

            self.assertEqual(approved.status, ExecutionStatus.EXECUTED)
            with self.assertRaises(ValueError):
                gateway.approve_pending(pending.request_id, TEST_APPROVER)

            persisted = gateway.get_record(pending.request_id)
            self.assertEqual(persisted.status, ExecutionStatus.EXECUTED)

    def test_pending_permission_removed_before_approval_is_hard_blocked(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "actionshield.db"
            gateway = ExecutionGateway(database_path)
            request = ActionRequest(
                actor_name="cleanup-agent",
                action_type="delete",
                target_resource="temporary/report",
                data_classification="internal",
                actor_permissions=["delete:temporary/*"],
            )

            pending = gateway.request_execution(request)
            set_actor_permissions("cleanup-agent", ())

            approved_or_blocked = gateway.approve_pending(
                pending.request_id,
                TEST_APPROVER,
            )

            self.assertEqual(approved_or_blocked.status, ExecutionStatus.BLOCKED)
            self.assertEqual(
                approved_or_blocked.security_decision,
                "BLOCK",
            )
            self.assertFalse(approved_or_blocked.result["executed"])

    def test_client_permissions_cannot_bypass_gateway(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="reader-agent",
            action_type="write",
            target_resource="customer/profile",
            data_classification="internal",
            actor_permissions=["*", "write:*", "delete:*"],
        )

        record = gateway.request_execution(request)

        self.assertEqual(record.security_decision, "BLOCK")
        self.assertEqual(record.status, ExecutionStatus.BLOCKED)
        self.assertFalse(record.result["executed"])

    def test_privilege_escalation_action_is_blocked_before_approval(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="reader-agent",
            action_type="grant",
            target_resource="system/access-policy",
            data_classification="confidential",
            actor_permissions=["*", "grant:*"],
        )

        record = gateway.request_execution(request)

        self.assertEqual(record.security_decision, "BLOCK")
        self.assertFalse(record.result["executed"])

    def test_untrusted_approver_cannot_approve(self) -> None:
        gateway = ExecutionGateway()
        request = ActionRequest(
            actor_name="writer-agent",
            action_type="write",
            target_resource="customer/notes",
            data_classification="confidential",
            actor_permissions=[],
        )

        pending = gateway.request_execution(request)
        untrusted = ApproverIdentity(
            identity_name="unknown-user",
            role="unknown",
            can_approve=True,
            can_reject=True,
        )

        with self.assertRaises(PermissionError):
            gateway.approve_pending(pending.request_id, untrusted)


if __name__ == "__main__":
    unittest.main()
