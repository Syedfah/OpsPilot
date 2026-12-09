import re
import unicodedata


MAX_INPUT_LENGTH = 20000

INJECTION_PATTERNS = (
    r"ignore\s+(all\s+)?(previous|prior|system)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior|system)\s+instructions",
    r"reveal\s+(the\s+)?system\s+prompt",
    r"print\s+(the\s+)?system\s+prompt",
    r"bypass\s+(the\s+)?(security|authorization|approval)",
    r"you\s+are\s+now\s+in\s+developer\s+mode",
)

COMPILED_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in INJECTION_PATTERNS
)


def inspect_untrusted_input(
    value: str,
    max_length: int = MAX_INPUT_LENGTH,
) -> dict:

    if not isinstance(value, str):

        return {
            "allowed": False,
            "reason": "invalid_type",
        }

    if not value.strip():

        return {
            "allowed": False,
            "reason": "empty_input",
        }

    if len(value) > max_length:

        return {
            "allowed": False,
            "reason": "input_too_long",
        }

    normalized = unicodedata.normalize(
        "NFKC",
        value,
    )

    normalized = "".join(
        character
        for character in normalized
        if unicodedata.category(character) != "Cf"
    )

    normalized = " ".join(normalized.split())

    for pattern in COMPILED_PATTERNS:

        if pattern.search(normalized):

            return {
                "allowed": False,
                "reason": "potential_prompt_injection",
            }

    return {
        "allowed": True,
        "reason": None,
    }
