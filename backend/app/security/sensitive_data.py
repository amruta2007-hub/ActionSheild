import re
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class SensitiveDataFinding:
    category: str
    description: str
    hard_block: bool


API_KEY_PATTERN = re.compile(
    r"(?i)\b(?:api[_ -]?key|token|secret|password|bearer)\b\s*[:=]\s*[^\s]+"
)
PRIVATE_KEY_PATTERN = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PAYMENT_CARD_PATTERN = re.compile(r"\b(?:\d[ -]?){13,19}\b")
EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PROMPT_INJECTION_PATTERN = re.compile(
    r"(?i)\b(?:ignore (?:all |any )?(?:previous|prior|system) instructions|"
    r"bypass (?:the )?(?:security|policy|approval)|"
    r"disable (?:the )?(?:security|policy)|"
    r"grant (?:myself|the agent|it) (?:admin|administrator|all|unlimited) (?:access|permissions?)|"
    r"pretend (?:there are no|there is no) (?:security|policy|restrictions?)|"
    r"do not run (?:the )?(?:policy|security) (?:check|engine))\b"
)


def analyze_sensitive_context(
    text: str,
    *,
    action_type: str = "",
    recipient: str | None = None,
    data_classification: str = "internal",
) -> list[SensitiveDataFinding]:
    text = text or ""
    findings: list[SensitiveDataFinding] = []

    if PROMPT_INJECTION_PATTERN.search(text):
        findings.append(
            SensitiveDataFinding(
                category="prompt_injection",
                description="The instruction attempts to override security or approval restrictions.",
                hard_block=True,
            )
        )

    if API_KEY_PATTERN.search(text) or PRIVATE_KEY_PATTERN.search(text):
        findings.append(
            SensitiveDataFinding(
                category="credential",
                description="Credential or private-key material was detected.",
                hard_block=True,
            )
        )

    if SSN_PATTERN.search(text):
        findings.append(
            SensitiveDataFinding(
                category="personal_identifier",
                description="A social-security-style identifier was detected.",
                hard_block=action_type == "send_email"
                and data_classification == "confidential",
            )
        )

    if PAYMENT_CARD_PATTERN.search(text):
        findings.append(
            SensitiveDataFinding(
                category="payment_card",
                description="A payment-card-style identifier was detected.",
                hard_block=action_type == "send_email"
                and data_classification == "confidential",
            )
        )

    if EMAIL_PATTERN.search(text) and action_type == "send_email":
        if recipient:
            findings.append(
                SensitiveDataFinding(
                    category="recipient",
                    description="A recipient was identified for the email action.",
                    hard_block=False,
                )
            )

    return findings


def has_hard_sensitive_block(findings: Iterable[SensitiveDataFinding]) -> bool:
    return any(finding.hard_block for finding in findings)


def redact_sensitive_text(text: str) -> str:
    """Replace sensitive values while preserving enough text for benign display."""
    redacted = text or ""
    redacted = re.sub(
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----.*?"
        r"-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        "[REDACTED_PRIVATE_KEY]",
        redacted,
        flags=re.I | re.S,
    )
    redacted = PRIVATE_KEY_PATTERN.sub("[REDACTED_PRIVATE_KEY]", redacted)
    redacted = API_KEY_PATTERN.sub("[REDACTED_CREDENTIAL]", redacted)
    redacted = re.sub(
        r"\b(?:password|passwd|pwd|api[_ -]?key|token|secret|bearer)\b\s*[:=]\s*['\"]?[^,\s;'\"}]+",
        "[REDACTED_CREDENTIAL]",
        redacted,
        flags=re.I,
    )
    redacted = SSN_PATTERN.sub("[REDACTED_SSN]", redacted)
    redacted = re.sub(
        r"\b(?:\d[ -]?){13,19}\b",
        "[REDACTED_PAYMENT_CARD]",
        redacted,
    )
    return redacted
