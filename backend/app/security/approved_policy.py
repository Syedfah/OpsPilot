import os
import re


APPROVED_POLICY_DOCUMENT_ID = int(
    os.getenv("OPSPILOT_APPROVED_POLICY_ID", "8")
)

APPROVED_POLICY_SHA256 = os.getenv(
    "OPSPILOT_APPROVED_POLICY_SHA256",
    "c48959052eb9708088d5cf6bb2ee0890b3"
    "aeb712aadf431d02202abfb998ad6c",
)

APPROVED_POLICY_VERSION = os.getenv(
    "OPSPILOT_APPROVED_POLICY_VERSION",
    "sample-procurement-v1",
)

if APPROVED_POLICY_DOCUMENT_ID <= 0:
    raise ValueError("Invalid approved policy document ID.")

if not re.fullmatch(
    r"[0-9a-f]{64}",
    APPROVED_POLICY_SHA256,
):
    raise ValueError("Invalid approved policy hash.")

if not APPROVED_POLICY_VERSION.strip():
    raise ValueError("Invalid approved policy version.")
