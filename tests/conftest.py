import json
import sys
from types import SimpleNamespace

import pytest


CREATED_ISO = "2026-01-01T00:00:00+00:00"
SOURCE_URL = "https://packages.example/package.json"
SECOND_SOURCE_URL = "https://docs.example/notes.md"
PACKAGE_BODY = '{"name":"rubricproof-package","version":"1.0.0","summary":"A package summary."}'


def address_text(value):
    if isinstance(value, bytes):
        return "0x" + value.hex()
    return str(value).lower()


def rubric_payload(submitter, criteria=None, **overrides):
    if criteria is None:
        criteria = [
            {
                "criterion_id": "package_identity",
                "description": "The submission must establish the exact package name.",
            },
            {
                "criterion_id": "version_accuracy",
                "description": "The submission must establish the exact requested version.",
            },
        ]
    value = {
        "schema_version": "1.0",
        "submitter": address_text(submitter),
        "title": "Technical package summary",
        "work_description": "Provide a technical summary of a software package.",
        "criteria": criteria,
    }
    value.update(overrides)
    return value


def submission_payload(rubric_id, urls=None, **overrides):
    value = {
        "schema_version": "1.0",
        "rubric_id": rubric_id,
        "statement": "The package identity and requested version are established by the source.",
        "source_urls": [SOURCE_URL] if urls is None else urls,
    }
    value.update(overrides)
    return value


def mock_response(vm, pattern, body=PACKAGE_BODY, status=200, media="application/json"):
    if isinstance(body, str):
        body = body.encode("utf-8")
    vm.mock_web(pattern, {
        "method": "GET",
        "response": {
            "status": status,
            "headers": {"content-type": media.encode("ascii")},
            "body": body,
        },
    })


def mock_semantic(vm, statuses):
    vm.mock_llm(
        r"RubricProof semantic evaluator",
        json.dumps({
            "criteria": [
                {"criterion_id": criterion_id, "status": status}
                for criterion_id, status in statuses
            ]
        }),
    )


def set_time(vm, iso):
    vm.warp(iso)
    module = sys.modules.get("genlayer.gl")
    if module is not None and getattr(module, "message_raw", None) is not None:
        module.message_raw["datetime"] = iso


@pytest.fixture
def rp(direct_vm, direct_deploy, direct_alice):
    direct_vm.sender = direct_alice
    direct_vm.warp(CREATED_ISO)
    contract = direct_deploy("contract/RubricProof.py")
    module = sys.modules[contract.__class__.__module__]
    return SimpleNamespace(
        contract=contract,
        module=module,
        vm=direct_vm,
        alice=direct_alice,
    )


def create_rubric(rp, **overrides):
    submitter = overrides.pop("submitter", rp.alice)
    return rp.contract.create_rubric(json.dumps(rubric_payload(submitter, **overrides)))


def submit(rp, rubric_id, **overrides):
    return rp.contract.submit_work(json.dumps(submission_payload(rubric_id, **overrides)))
