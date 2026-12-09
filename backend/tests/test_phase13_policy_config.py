import os
import subprocess
import sys


def run_config(overrides):

    env = os.environ.copy()

    for key in (
        "OPSPILOT_APPROVED_POLICY_ID",
        "OPSPILOT_APPROVED_POLICY_SHA256",
        "OPSPILOT_APPROVED_POLICY_VERSION",
    ):
        env.pop(key, None)

    env.update(overrides)

    return subprocess.run(
        [
            sys.executable,
            "-c",
            "from app.security.approved_policy import *; "
            "print(APPROVED_POLICY_DOCUMENT_ID)",
        ],
        env=env,
        capture_output=True,
        text=True,
    )


def test_default_policy_configuration():
    result = run_config({})
    assert result.returncode == 0
    assert result.stdout.strip() == "8"


def test_deployment_policy_id():
    result = run_config({
        "OPSPILOT_APPROVED_POLICY_ID": "1",
    })
    assert result.returncode == 0
    assert result.stdout.strip() == "1"


def test_invalid_policy_id():
    result = run_config({
        "OPSPILOT_APPROVED_POLICY_ID": "0",
    })
    assert result.returncode != 0


def test_invalid_policy_hash():
    result = run_config({
        "OPSPILOT_APPROVED_POLICY_SHA256": "invalid",
    })
    assert result.returncode != 0


def test_empty_policy_version():
    result = run_config({
        "OPSPILOT_APPROVED_POLICY_VERSION": "",
    })
    assert result.returncode != 0
