# OpsPilot Test Report

## Final Acceptance Date

9 December 2026

## Automated Testing

A previously verified full backend regression run
reported 437 passing tests.

This is a recorded historical test result, not a new
test execution performed while generating this document.

Additional final acceptance checks were performed
against the locally deployed application.

## Final End-to-End Scenario

- Invoice document ID: 5
- Policy document ID: 1
- Extraction ID: 6
- Approval ID: 4
- Invoice amount: INR 75,000
- Execution mode: Parallel
- Required reviewer: Procurement manager

## Functional Results

| Verification | Result |
|---|---|
| Application health | PASS |
| Background workflow execution | PASS |
| Background task attempts | 1 |
| AI invoice extraction | PASS |
| Business validation | 20 of 20 passed |
| Policy evidence retrieval | PASS |
| Human approval request | PASS |
| Authorized reviewer decision | PASS |
| Persistent workflow resume | PASS |
| Completed workflow steps | 8 |
| Final workflow status | Completed |
| Approval status | Approved |
| Payment authorized | No |
| Audit history retrieval | PASS |

## Controlled Duplicate Submission

The completed invoice document was submitted again
using a newly generated idempotency key.

Expected result: HTTP 409 Conflict.

Actual result: HTTP 409 Conflict.

The original approval remained unchanged.

Result: PASS.

## Final PostgreSQL Verification

| Verification | Expected | Actual |
|---|---:|---:|
| Tasks for document 5 | 1 | 1 |
| Approved records for document 5 | 1 | 1 |
| Newly attempted duplicate task | 0 | 0 |
| Audit events for approval 4 | 2 | 2 |

The original background task completed in one attempt.

Audit events:

- approval_requested
- approval_approved

Result: PASS.

## Evidence Files

- phase14_final_duplicate_test.txt
- phase14_final_database_check.txt

Browser screenshots also demonstrated workflow completion,
validation evidence, policy evidence and audit history.

## Observed Limitations

- A workflow lookup request timed out once and succeeded
  when retried. Its root cause was not established.
- The duplicate conflict response uses the generic message
  "Task ID already used."
- The final duplicate test covers the same document.
- Comprehensive load, penetration and disaster recovery
  testing have not been established by this acceptance run.
- This test report does not certify production readiness.

## Conclusion

The final local invoice approval acceptance scenario
passed, including API-level duplicate rejection and
database-level verification that no additional task
or approval was created.
