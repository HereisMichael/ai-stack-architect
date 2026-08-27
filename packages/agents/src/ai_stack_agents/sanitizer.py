from hashlib import sha256
import re
import unicodedata

from pydantic import BaseModel, ConfigDict, Field


class SensitiveDetection(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: str
    count: int = Field(ge=1)


class SanitizedInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    redacted_text: str = Field(min_length=1)
    detections: tuple[SensitiveDetection, ...]
    normalized_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class InputSanitizer:
    _RULES = (
        (
            "BEARER_TOKEN",
            re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"),
            "[REDACTED_BEARER_TOKEN]",
        ),
        (
            "OPENAI_API_KEY",
            re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{16,}\b"),
            "[REDACTED_API_KEY]",
        ),
        (
            "EMAIL",
            re.compile(
                r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"
            ),
            "[REDACTED_EMAIL]",
        ),
        (
            "CHINA_RESIDENT_ID",
            re.compile(r"(?<!\d)\d{17}[0-9Xx](?!\d)"),
            "[REDACTED_CHINA_RESIDENT_ID]",
        ),
    )

    def sanitize(self, source_input: str) -> SanitizedInput:
        if not source_input.strip():
            raise ValueError("source_input must not be blank")

        redacted = source_input
        detections: list[SensitiveDetection] = []
        for kind, pattern, replacement in self._RULES:
            redacted, count = pattern.subn(replacement, redacted)
            if count:
                detections.append(SensitiveDetection(kind=kind, count=count))

        normalized = " ".join(
            unicodedata.normalize("NFKC", redacted).strip().split()
        )
        return SanitizedInput(
            redacted_text=redacted.strip(),
            detections=tuple(detections),
            normalized_fingerprint=sha256(normalized.encode("utf-8")).hexdigest(),
        )
