from ai_stack_agents import InputSanitizer


def test_sensitive_values_are_redacted_before_the_provider_seam() -> None:
    raw_values = (
        "sk-proj-AbCdEf1234567890Secret",
        "Bearer eyJhbGciOiJIUzI1NiJ9.payload.signature",
        "architect@example.com",
        "11010519491231002X",
    )
    source = "；".join(raw_values)

    sanitized = InputSanitizer().sanitize(source)

    assert {detection.kind for detection in sanitized.detections} == {
        "BEARER_TOKEN",
        "CHINA_RESIDENT_ID",
        "EMAIL",
        "OPENAI_API_KEY",
    }
    assert len(sanitized.normalized_fingerprint) == 64
    observable = sanitized.model_dump_json()
    for raw_value in raw_values:
        assert raw_value not in sanitized.redacted_text
        assert raw_value not in observable


def test_fingerprint_uses_normalized_redacted_input() -> None:
    sanitizer = InputSanitizer()

    compact = sanitizer.sanitize("业务场景=RAG；邮箱=a@example.com")
    spaced = sanitizer.sanitize("  业务场景=RAG；邮箱=a@example.com  ")

    assert compact.normalized_fingerprint == spaced.normalized_fingerprint
    assert compact.detections[0].count == 1
