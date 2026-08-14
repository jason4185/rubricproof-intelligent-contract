# RubricProof

RubricProof is a reusable GenLayer Intelligent Contract for evaluating one submitted work item against a predefined rubric with 1–8 custom mandatory criteria. Each criterion is evaluated independently as `PASS`, `FAIL`, or `UNRESOLVED`; RubricProof then derives `ACCEPTED`, `REJECTED`, or `UNRESOLVED` deterministically.

It is a focused primitive, not a marketplace, bounty system, freelancer platform, software registry, or content-specific application. A builder supplies the rubric and one authorized submitter, then consumes the final evaluation however the surrounding application chooses.

## What RubricProof solves

Many applications need to answer:

> Does this submitted work satisfy the requirements that were defined before submission?

Traditional smart-contract logic is effective for exact values and numeric rules, but it cannot reliably interpret arbitrary qualitative work against natural-language requirements. RubricProof combines bounded external textual evidence with GenLayer semantic evaluation while keeping the final result deterministic.

Typical integrations include:

- bounty or grant deliverables
- freelance milestones
- AI-agent outputs
- research or technical reports
- software or documentation submissions
- DAO contributor work

RubricProof does not hold funds, release escrow, issue refunds, slash users, update reputation, or execute downstream remedies.

## Core model

Each rubric has:

- one creator, derived from the transaction sender;
- one authorized submitter;
- one immutable work description;
- 1–8 custom criteria, all mandatory;
- one work submission;
- 1–3 bounded static textual source URLs;
- criterion-by-criterion semantic results; and
- one write-once final evaluation.

Builders define their own criterion IDs and descriptions. For example:

```json
{
  "criterion_id": "accuracy",
  "description": "The submission must accurately explain the requested concepts."
}
```

RubricProof v1 has no weights, scores, priorities, optional criteria, minimum-pass threshold, bonuses, penalties, appeals, resubmissions, or multiple submissions.

## Result model

The semantic evaluator decides only the status of each stored criterion:

- `PASS`: usable fetched evidence sufficiently establishes that the criterion is satisfied.
- `FAIL`: usable fetched evidence sufficiently establishes that the criterion is not satisfied.
- `UNRESOLVED`: usable fetched evidence is insufficient to establish either satisfaction or failure.

The final result is calculated by contract code:

```text
any FAIL
→ REJECTED

otherwise any UNRESOLVED
→ UNRESOLVED

otherwise
→ ACCEPTED
```

`FAIL` therefore takes precedence over `UNRESOLVED`. The semantic model never chooses the overall result directly.

## High-level flow

```mermaid
flowchart LR
    A[Create rubric] --> B[Submit work]
    B --> C[Fetch bounded evidence]
    C --> D[Evaluate each criterion]
    D --> E[Independent validator consensus]
    E --> F[Deterministic projection]
    F --> G[Write-once evaluation]
```

## Why GenLayer

RubricProof keeps deterministic and semantic responsibilities separate.

Deterministic contract logic handles:

- input validation and authorization;
- rubric and submission immutability;
- URL normalization and source bounds;
- source observation classification;
- canonical digests;
- criterion-result validation;
- final-result projection; and
- write-once finalization.

GenLayer is needed for the semantic part: interpreting usable fetched text against custom natural-language criteria. The leader and validators independently fetch the submitted sources and independently evaluate every criterion, so validators audit the substantive result rather than merely checking the leader’s JSON shape.

## Lifecycle

1. Any valid caller creates a rubric. The creator is derived from `gl.message.sender_address`; rubric fields are validated and stored immediately as immutable data.
2. The designated submitter submits exactly one work package for that rubric. The submission binds its statement and normalized source URL set.
3. The rubric creator or authorized submitter calls `evaluate`.
4. The leader fetches sources, builds compact observations, evaluates every criterion, and proposes criterion statuses.
5. Validators independently repeat the source and semantic work using the same immutable rubric and submission inputs. A proposal is accepted only when the independently derived result is equivalent.
6. Contract code projects the criterion statuses into the final result and stores the evaluation write-once.

Transient provider or network failures are a separate `RETRYABLE_FAILURE` path. The creator or authorized submitter may call `retry_evaluation` up to three times after such a failure. A semantic `UNRESOLVED` result is final and is not a retry signal.

## Consensus and equivalence

The consensus proposal is bounded and includes the rubric and submission bindings, source observations, observation digest, and every criterion result in canonical order. Each validator independently:

1. uses the immutable rubric and submission bound to the evaluation;
2. refetches every submitted URL;
3. reconstructs normalized observations and their digest;
4. rebuilds the semantic context;
5. evaluates every stored criterion; and
6. compares its independently derived proposal with the leader proposal.

The custom Equivalence Principle uses structural equality over the full consequential proposal. This covers the rubric ID and digest, submission digest, source indexes and URLs, availability, media classification, redirect classification, status class, content digests, observation digest, criterion IDs, ordering, and statuses. Missing, extra, duplicate, or reordered consequential data does not qualify as equivalent.

## Evidence and source rules

The submission may include 1–3 URLs. They must be normalized HTTPS URLs with:

- no credentials, query strings, fragments, or explicit ports;
- a public DNS-style hostname;
- localhost, raw IP, numeric-host, and reserved/internal suffix protections;
- safe hostname and path normalization;
- unique normalized URLs; and
- one of the supported static textual suffixes: `.json`, `.jsonld`, `.xml`, `.txt`, or `.md`.

Fetched responses are bounded and must be HTTP 200, use an accepted textual media type, contain a bytes body, decode as strict UTF-8, and contain nonempty normalized text within the configured byte and text limits. Binary files, images, PDFs, and arbitrary rendered websites are outside v1.

Observed redirects are rejected. The current GenLayer web API does not expose enough information for the contract to guarantee final redirect-destination inspection, resolved-IP pinning, or complete DNS-rebinding prevention; RubricProof therefore relies on its URL policy and the runtime’s exposed response behavior.

All rubric text, submission text, and fetched content are untrusted data. Content that attempts to instruct the evaluator is not authoritative. The submission statement is submitter-provided context or assertion only; it cannot prove `PASS` or `FAIL` without support from usable fetched source content.

## Input model

Rubric creation accepts this exact top-level shape:

```json
{
  "schema_version": "1.0",
  "submitter": "0x...",
  "title": "Short task title",
  "work_description": "What the submitted work must accomplish.",
  "criteria": [
    {
      "criterion_id": "criterion_1",
      "description": "A mandatory, testable qualitative requirement."
    }
  ]
}
```

Each criterion contains only `criterion_id` and `description`. Criterion IDs must start with a lowercase ASCII letter or digit, then use only letters, digits, `_`, and `-`, with a maximum length of 48 characters. Titles, descriptions, and statements are bounded; unknown fields are rejected.

Work submission accepts this exact top-level shape:

```json
{
  "schema_version": "1.0",
  "rubric_id": "rubric-...",
  "statement": "Submitter-provided context about the work.",
  "source_urls": [
    "https://example.com/evidence.json"
  ]
}
```

The submitter is authorized by the rubric, not by a caller-supplied identity field. Source URLs are normalized, sorted, and deduplicated for binding; duplicate normalized URLs are rejected.

## Public ABI

### Writes

- `create_rubric(rubric_json) → rubric_id` — any valid caller; creator is sender-derived.
- `submit_work(submission_json)` — authorized submitter only; one submission per rubric.
- `evaluate(rubric_id)` — rubric creator or authorized submitter only.
- `retry_evaluation(rubric_id)` — rubric creator or authorized submitter only, and only after a retryable infrastructure failure.

### Views

- `get_rubric(rubric_id)`
- `get_submission(rubric_id)`
- `get_evaluation(rubric_id)`
- `get_criterion_result(rubric_id, criterion_id)`
- `is_finalized(rubric_id)`
- `get_creator_rubric_count(creator)`
- `get_creator_rubric_id(creator, index)`

The ABI contains no activation, editing, resubmission, appeal, scoring, payout, escrow, or administrative methods.

## Storage and integrity

The contract uses bounded scalar-compatible storage: `TreeMap[str, str]`, `TreeMap[str, u256]`, and `u256`. Records are stored as canonical JSON strings, with bounded inputs and fixed lifecycle paths. No DynRay or DynArray storage is used.

Canonical domain-separated digests bind the immutable rubric, submission, normalized source content, source observations, semantic evaluation, and final result. These bindings make the stored evaluation traceable to the exact policy, submission, evidence observations, and criterion statuses used for finalization.

## Builder integration

An integrating application can keep its workflow small:

1. Build and validate the rubric application-side.
2. Call `create_rubric` with the authorized submitter and custom criteria.
3. Give the returned rubric ID to that submitter.
4. Submit one bounded statement and source URL set with `submit_work`.
5. Have the creator or submitter call `evaluate`.
6. Read `get_evaluation` or `get_criterion_result` and apply application-specific consequences outside RubricProof.

Downstream applications may interpret `ACCEPTED`, `REJECTED`, and `UNRESOLVED` however they choose. RubricProof itself does not decide payment, access, reputation, dispute remedies, or any other downstream action.

## Deployed happy-path example

A deployed test evaluated a rubric asking whether a submitted package was React `19.1.1`:

- criteria: package identity and exact version;
- source: `https://cdn.jsdelivr.net/npm/react@19.1.1/package.json`;
- criterion results: `PASS`, `PASS`;
- deterministic result: `ACCEPTED`;
- state: `FINALIZED`.

This demonstrates one successful end-to-end path. It is not a substitute for testing authorization failures, retries, unavailable evidence, or validator disagreement.

## Scope and limitations

- RubricProof evaluates one immutable submission per rubric; it has no amendments, resubmissions, appeals, or dispute workflow.
- Sources are external and may change, disappear, or disagree. The contract binds the observations used in a particular evaluation but does not make external content permanent.
- Semantic judgments are constrained by the stored rubric and evidence context, but natural-language interpretation remains a consensus-mediated judgment rather than a mathematical proof of truth.
- Retry handles transient execution failures only. Terminal unavailable evidence can produce a final semantic `UNRESOLVED` result.

## Development and testing

Install the project dependencies, then run the supported local checks:

```bash
genvm-lint check contract/RubricProof.py
genvm-lint schema contract/RubricProof.py --json
genvm-lint typecheck contract/RubricProof.py
python -m pytest tests/direct -v
python -m pytest tests/consensus -v
python -m pytest tests -v
```

The test suite covers direct lifecycle and validation behavior, source handling, semantic parsing, prompt-injection boundaries, retry/finality, validator proposal equivalence, and serialization-focused checks. Integration tests require a configured GenLayer environment; ordinary local tests do not deploy a contract or make a live transaction.

## Repository layout

```text
contract/RubricProof.py              Contract implementation
schemas/semantic-evaluation-v1.schema.json
                                      Strict semantic-output schema
tests/                                Direct, consensus, and integration tests
docs/architecture.md                 Implementation architecture
```
