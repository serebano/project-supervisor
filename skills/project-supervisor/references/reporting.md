# Progress, usage, and reporting

These instructions are for the assigned reporting worker. The supervisor delegates all reading, measurement, verification, calculations, and record updates, including scheduled and fallback checks. The worker returns the evidence and proposed report. The supervisor evaluates the returned evidence and communicates the result. If no worker is available, the supervisor reports the blocker without executing the check.

## Establish a baseline

For a new thread, use the [connection guide](threads.md). Keep sender authorization, dispatch, receipt and reaction separate. Report verified directions out of 2N and list outstanding pairs. Keep this check separate from project implementation progress.

Use the skill's `<model and version> <effort> · <subject>` format for internal report and handoff titles. Use the assignee's verified metadata for a task handoff and the reporting agent's metadata for a report. Mark missing fields `unknown` and check the saved title.

Choose distinct, verifiable criteria that match the goal. Fix the denominators, weights, order, and definition of each test at the outset. Use the owner's rubric. If none exists, use equal weights and disclose that choice. Track optional items separately and count shared contributions once. Track the public release and each identifiable candidate separately.

| Technical score per criterion | Minimum evidence |
|---|---|
| 0 | Confirmed absence |
| 0.25 | Concrete technical design or implementation started |
| 0.5 | Reusable, isolated, or partial component |
| 0.75 | Project integration with documented gaps |
| 1 | Complete implementation for the stated criterion |
| ? | Insufficient evidence |

Calculate technical progress as `100 × sum(weight × score) / sum(weights)`. When some scores are unknown, give a lower bound with the weight covered by evidence, or a range. Keep the full denominator. Mark the result unknown if the denominator is missing. Record the assignee, date, revision, source, and limitations for each score. Track submitted patches separately until integration is verified.

Calculate functional verification as `100 × fully passed tests / total required tests`. Check each required user channel separately. Distinguish real use from simulations, isolated tests, generic checks, and historical evidence. Show separate counts for passed, failed, partial, blocked, and untested cases. Never combine revisions. Preserve history and reassess each affected criterion when code, dependencies, environment, or permissions change. Request targeted retesting where impact is known or uncertain. For an end-to-end claim, require evidence from the same instance and artifact, verifying their identity across steps. Test authorization, persistence, and recovery when they are part of the outcome.

## Report what the evidence supports

At the agreed interval, including hourly if requested, summarize the public release and candidate, percentages with denominators, end-to-end evidence, changes since the last delivered report, partial work, the first blocker, the assignee, the next step, and remaining resources. When nothing has changed, avoid repeating updates outside requested reports.

Keep the latest observation separate from the last delivered report. Record time, method, revisions, denominators, raw values, usage, and evidence. Compute percentage-point changes from unrounded values. Flag changes in method, denominator, scope, or usage window. Mark the difference as incomparable unless you can reconstruct the same basis. Omit changes for the first observation.

Reserve a unique ID for each report. After confirmed delivery, update history and the delivered baseline atomically. Use a transaction or write one temporary file in the same directory and rename it under a lock. Check the revision before concurrent writes. Keep the delivered baseline unchanged during interim checks. After an interruption, look up the report ID in delivery history and reconcile the outcome before resending.

## Protect the reserve

Read actual usage when available. For Codex, find the 10,080-minute window regardless of its position and calculate `100 − usedPercent`. If missing, report “unknown.” Compare progress and usage across equivalent windows and state when usage resets. Aim to keep a 30% weekly reserve. If projected usage threatens it, reuse evidence, remove duplicate work, reduce secondary tasks, and adjust the frequency of checks within the agreed scope. Treat the reserve as a target. Keep the highest priority moving while preserving safety and UI quality. Respect hard limits and pauses.

Estimate completion only from comparable periods, demonstrated progress, and dependencies of known duration. State the measurement period, assumptions, and estimated range. If the pace is unstable, data is missing, or a blocker has no known end date, report the ETA as unknown and identify the evidence needed to recalculate it.
