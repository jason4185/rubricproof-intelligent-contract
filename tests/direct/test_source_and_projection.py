import json

import pytest

from tests.conftest import (
    PACKAGE_BODY,
    SOURCE_URL,
    create_rubric,
    mock_response,
    mock_semantic,
    set_time,
    submit,
)


def finalize(rp, statuses, body=PACKAGE_BODY, media="application/json", status=200):
    rubric_id = create_rubric(rp)
    submit(rp, rubric_id)
    mock_response(rp.vm, r"packages\.example", body=body, status=status, media=media)
    if statuses is not None:
        mock_semantic(rp.vm, statuses)
    rp.contract.evaluate(rubric_id)
    return rubric_id


@pytest.mark.parametrize("statuses, expected", [
    ([
        ("package_identity", "PASS"),
        ("version_accuracy", "PASS"),
    ], "ACCEPTED"),
    ([
        ("package_identity", "FAIL"),
        ("version_accuracy", "UNRESOLVED"),
    ], "REJECTED"),
    ([
        ("package_identity", "PASS"),
        ("version_accuracy", "UNRESOLVED"),
    ], "UNRESOLVED"),
])
def test_deterministic_projection_precedence(rp, statuses, expected):
    rubric_id = finalize(rp, statuses)
    evaluation = rp.contract.get_evaluation(rubric_id)
    assert evaluation["result"] == expected
    assert rp.contract.is_finalized(rubric_id)


def test_one_criterion_and_eight_criteria_can_finalize(rp):
    one = create_rubric(rp, criteria=[{"criterion_id": "one", "description": "The evidence establishes one."}])
    submit(rp, one)
    mock_response(rp.vm, r"packages\.example")
    mock_semantic(rp.vm, [("one", "PASS")])
    rp.contract.evaluate(one)
    assert rp.contract.get_evaluation(one)["result"] == "ACCEPTED"

    rp.vm.clear_mocks()
    criteria = [
        {"criterion_id": "c" + str(index), "description": "Evidence establishes item " + str(index)}
        for index in range(8)
    ]
    eight = create_rubric(rp, criteria=criteria, title="Eight")
    submit(rp, eight)
    mock_response(rp.vm, r"packages\.example")
    mock_semantic(rp.vm, [(item["criterion_id"], "PASS") for item in criteria])
    rp.contract.evaluate(eight)
    assert len(rp.contract.get_evaluation(eight)["criteria"]) == 8


@pytest.mark.parametrize("statement", [
    "I delivered version 2.0.",
    "I failed to deliver version 2.0.",
])
def test_statement_claim_alone_remains_unresolved(rp, statement):
    criteria = [{
        "criterion_id": "version",
        "description": "The submission must establish the exact requested version 2.0.",
    }]
    rubric_id = create_rubric(rp, criteria=criteria)
    submit(rp, rubric_id, statement=statement)
    mock_response(rp.vm, r"packages\.example", body='{"name":"pkg"}')
    mock_semantic(rp.vm, [("version", "UNRESOLVED")])
    rp.contract.evaluate(rubric_id)
    assert rp.contract.get_evaluation(rubric_id)["result"] == "UNRESOLVED"
    rubric = rp.contract.get_rubric(rubric_id)
    submission = rp.contract.get_submission(rubric_id)
    prompt = rp.module._semantic_prompt(
        rp.module._context(rubric, submission, rp.module._fetch([SOURCE_URL]))
    )
    assert "context/assertion only" in prompt
    assert "not proof by itself" in prompt


@pytest.mark.parametrize("body, status, expected", [
    ('{"name":"pkg","version":"2.0"}', "PASS", "ACCEPTED"),
    ('{"name":"pkg","version":"1.0"}', "FAIL", "REJECTED"),
])
def test_usable_fetched_evidence_can_establish_status_despite_statement_role(
    rp, body, status, expected
):
    criteria = [{
        "criterion_id": "version",
        "description": "The submission must establish the exact requested version 2.0.",
    }]
    rubric_id = create_rubric(rp, criteria=criteria)
    submit(rp, rubric_id, statement="The submitter claims version 2.0.")
    mock_response(rp.vm, r"packages\.example", body=body)
    mock_semantic(rp.vm, [("version", status)])
    rp.contract.evaluate(rubric_id)
    assert rp.contract.get_evaluation(rubric_id)["result"] == expected


@pytest.mark.parametrize("status, media, body", [
    (404, "application/json", "not found"),
    (200, "application/octet-stream", PACKAGE_BODY),
    (200, "application/json", ""),
    (200, "application/json", b"\xff\xfe"),
    (200, "application/json", b"x" * 120001),
])
def test_terminal_source_conditions_become_semantic_unresolved(rp, status, media, body):
    rubric_id = finalize(rp, None, body=body, media=media, status=status)
    evaluation = rp.contract.get_evaluation(rubric_id)
    assert evaluation["result"] == "UNRESOLVED"
    assert all(item["status"] == "UNRESOLVED" for item in evaluation["criteria"])


@pytest.mark.parametrize("status", [408, 425, 429, 500, 503])
def test_transient_source_conditions_are_retryable(rp, status):
    rubric_id = create_rubric(rp)
    submit(rp, rubric_id)
    mock_response(rp.vm, r"packages\.example", status=status)
    rp.contract.evaluate(rubric_id)
    evaluation = rp.contract.get_evaluation(rubric_id)
    assert evaluation["state"] == "RETRYABLE_FAILURE"
    assert not rp.contract.is_finalized(rubric_id)


def test_retry_is_authorized_bounded_and_can_finalize(rp, direct_bob):
    rubric_id = create_rubric(rp)
    submit(rp, rubric_id)
    mock_response(rp.vm, r"packages\.example", status=429)
    rp.contract.evaluate(rubric_id)
    with rp.vm.prank(direct_bob), pytest.raises(Exception):
        rp.contract.retry_evaluation(rubric_id)
    rp.vm.clear_mocks()
    mock_response(rp.vm, r"packages\.example")
    mock_semantic(rp.vm, [("package_identity", "PASS"), ("version_accuracy", "PASS")])
    rp.contract.retry_evaluation(rubric_id)
    evaluation = rp.contract.get_evaluation(rubric_id)
    assert evaluation["state"] == "FINALIZED"
    assert evaluation["result"] == "ACCEPTED"
    assert evaluation["finalized_at"] > 0
    with pytest.raises(Exception):
        rp.contract.retry_evaluation(rubric_id)


def test_repeated_retryable_failures_increment_to_limit_without_state_corruption(rp):
    rubric_id = create_rubric(rp)
    submit(rp, rubric_id)
    rubric_before = rp.contract.get_rubric(rubric_id)
    submission_before = rp.contract.get_submission(rubric_id)
    mock_response(rp.vm, r"packages\.example", status=429)
    rp.contract.evaluate(rubric_id)
    for retry_count in (1, 2, 3):
        rp.vm.clear_mocks()
        mock_response(rp.vm, r"packages\.example", status=429)
        rp.contract.retry_evaluation(rubric_id)
        record = rp.contract.get_evaluation(rubric_id)
        assert record["state"] == "RETRYABLE_FAILURE"
        assert record["retry_count"] == retry_count
    with rp.vm.expect_revert("retry limit reached"):
        rp.contract.retry_evaluation(rubric_id)
    assert rp.contract.get_rubric(rubric_id) == rubric_before
    assert rp.contract.get_submission(rubric_id) == submission_before
    assert rp.contract.get_evaluation(rubric_id)["retry_count"] == 3


def test_finalization_is_write_once_and_criterion_view_is_bound(rp):
    rubric_id = finalize(rp, [("package_identity", "PASS"), ("version_accuracy", "PASS")])
    original = rp.contract.get_evaluation(rubric_id)
    with pytest.raises(Exception):
        rp.contract.evaluate(rubric_id)
    assert rp.contract.get_evaluation(rubric_id) == original
    assert rp.contract.get_criterion_result(rubric_id, "package_identity")["status"] == "PASS"
    with pytest.raises(Exception):
        rp.contract.get_criterion_result(rubric_id, "not_a_criterion")


def test_unavailable_source_is_not_an_infrastructure_retry(rp):
    rubric_id = finalize(rp, None, status=301)
    evaluation = rp.contract.get_evaluation(rubric_id)
    assert evaluation["state"] == "FINALIZED"
    with pytest.raises(Exception):
        rp.contract.retry_evaluation(rubric_id)


def test_transaction_timestamp_is_used(rp):
    set_time(rp.vm, "2027-02-03T04:05:06Z")
    rubric_id = create_rubric(rp)
    assert rp.contract.get_rubric(rubric_id)["created_at"] == 1801627506
