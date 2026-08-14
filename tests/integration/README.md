# Integration reference tests

The installed integration-test skill uses `gltest` against a configured GLSim, local Studio, or StudioNet environment. This repository keeps ordinary tests offline and does not run a network or deployment automatically. A configured integration smoke test should create a rubric, submit one work item, evaluate it with fixture-backed static sources, assert transaction success, and read the finalized evaluation.

The consensus suite also uses the installed direct-test `VMContext.run_validator()` hook to execute the captured validator closure after the leader path. That proves independent refetch, semantic re-evaluation, exact proposal comparison, disagreement handling, and closure serialization locally. It is not a multi-node consensus run; live leader-plus-validator transaction execution remains a deployment-stage check and is intentionally not run by this repository's ordinary suite.
