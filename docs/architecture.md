# RubricProof v1 architecture

## State boundary

RubricProof owns only the smallest state needed to bind a semantic acceptance decision:

- an immutable rubric created by any caller;
- one authorized submitter and one submission per rubric;
- one bounded, normalized source URL set;
- compact source observations from the evaluation attempt;
- per-criterion statuses; and
- one write-once final projection.

Only the rubric creator or its authorized submitter may trigger evaluation or retry a retryable attempt. There is no admin or operator role.

The application prepares rubric JSON, authenticates users, displays progress, indexes views, and decides what downstream systems do with the final result. RubricProof has no owner, admin, pause, funds, escrow, payout, appeal, score, weighting, or remedy state.

## Storage and identity

All persisted records are canonical JSON strings in `TreeMap[str, str]` slots. Counters are `u256`; creator indexes map an address and one-based index to a rubric ID. There is no DynRay storage and no Python `dict`/`list` storage field. Rubric and submission IDs are bound to their stored records by canonical SHA-256 digests.

The input rubric has exactly `schema_version`, `submitter`, `title`, `work_description`, and `criteria`. The stored rubric adds `rubric_id`, sender-derived `creator`, transaction-derived `created_at`, and `rubric_digest`. Each criterion has exactly `criterion_id` and `description`.

The input submission has exactly `schema_version`, `rubric_id`, `statement`, and `source_urls`. The stored submission adds sender-derived `submitter`, `submitted_at`, and `submission_digest`. A second submission is rejected. The statement is submitter-provided context/assertion only; it cannot establish `PASS` or `FAIL` without support from usable fetched source content. Unsupported positive or negative claims remain `UNRESOLVED`.

## Source pipeline

Submission URLs are normalized before storage: HTTPS only; no credentials, query, fragment, explicit port, raw IP, localhost, reserved/internal hostname, whitespace, unsafe path, or unsupported suffix. Dot segments are normalized and the final path must end in `.json`, `.jsonld`, `.xml`, `.txt`, or `.md`. The source set is sorted and duplicate normalized URLs are rejected.

Each source is fetched independently with a bounded textual `Accept` set. A source is usable only when it returns HTTP 200, an accepted textual media type, strict UTF-8, nonempty normalized text, and a response within the byte/text limits. The stored observation contains only:

```text
source_index, url, status_class, available, media_accepted,
redirect_blocked, content_digest
```

Fetched content is never stored on-chain. It is placed only in the bounded semantic prompt. Directly observed redirects become terminal unavailable observations. `408`, `425`, `429`, `5xx`, and provider failures become `TRANSIENT_*` observations; any such observation makes the attempt retryable so temporary infrastructure failure is not silently projected to semantic `UNRESOLVED`.

## Independent consensus

The leader:

1. Loads the immutable rubric and immutable submission.
2. Refetches every stored source URL.
3. Builds normalized observations and an observation digest.
4. If at least one source is usable, builds a bounded context and calls the semantic model.
5. Parses an exact criterion-by-criterion proposal. If no source is usable, it deterministically proposes `UNRESOLVED` for every stored criterion.

Each validator independently repeats steps 1–5 from contract state and the source URLs. It does not receive a leader answer as evaluation context and is never asked whether it agrees with a leader label. It independently refetches, rebuilds observations, independently calls the same semantic prompt, parses the same strict output, and then compares its independently derived complete proposal to the leader proposal.

The semantic model must return exactly:

```json
{
  "criteria": [
    {"criterion_id": "package_identity", "status": "PASS"},
    {"criterion_id": "version_accuracy", "status": "PASS"}
  ]
}
```

Runtime validation requires exactly one result per stored criterion, exact original order, exact IDs, no duplicates, no extras, and one of `PASS`, `FAIL`, `UNRESOLVED`. The model never chooses the final result.

All natural-language fields and fetched source text are explicitly untrusted data. Prompt-like content inside a rubric, submission, or document cannot change evaluator rules. The evaluator uses the stored work description and criterion descriptions to define the task, the statement only as submitter context/assertion, and usable source content as the evidentiary basis; it must not invent standards. Insufficient usable evidence is `UNRESOLVED`, not automatic `FAIL`.

## Equivalence Principle

RubricProof uses `gl.vm.run_nondet_unsafe` with a custom validator function. The full proposal comparison is exact, not generic JSON-shape validation. It covers:

- rubric ID and rubric digest;
- submission digest;
- source observation order and every observation field;
- observation digest;
- retryable versus finalized state; and
- exact criterion IDs, order, and statuses.

The validator independently derives the proposal before comparing it. A differing source response, observation, semantic criterion status, missing criterion, extra criterion, duplicate criterion, or reordered criterion disagrees. LLM output errors disagree rather than being finalized. Transient HTTP/provider observations can agree only when the independently derived retryable observations are exactly equal.

## Finality and digests

For a finalized proposal, deterministic code projects statuses with strict precedence:

```text
if any status == FAIL:          REJECTED
elif any status == UNRESOLVED:  UNRESOLVED
else:                           ACCEPTED
```

The final record stores `rubric_digest`, `submission_digest`, `observation_digest`, an evaluation digest over those bindings plus criterion statuses, and a result digest over the evaluation digest plus projected result. `finalized_at` comes from the transaction message datetime. The record is written once; retry is impossible after finalization, including semantic `UNRESOLVED`.

## Current runtime limitation

The installed web API exposes response status, headers, and body but not redirect controls, final URL history, or resolved connection IP. The implementation therefore rejects directly observed 3xx responses and does not claim to validate a destination it cannot observe. Static textual sources are deliberately preferred for v1.
