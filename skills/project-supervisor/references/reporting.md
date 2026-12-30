# Progress, usage, and reporting

These instructions are for the assigned reporting worker. The supervisor delegates all reading, measurement, verification, calculations, and record updates, including scheduled and fallback checks. The worker returns the evidence and proposed report. The supervisor evaluates the returned evidence and communicates the result. If no worker is available, the supervisor reports the blocker without executing the check.

## Deterministic reporting

Use one economical worker and the same [offline generator](../scripts/report.py) for both formats. No model performs arithmetic. Read only the current local rubric, evidence, ledger and latest relevant delivery metadata. Do not replay whole transcripts, wake peers, start permanent threads or copy the full report into a handoff. A scheduled worker acts directly. The supervisor delegates on-demand work and returns the generated report in the requesting conversation.

**Rubric.** The [generic template](rubric-v1.json) has twenty components of five points each. Expand the five criteria per component with stable unique IDs and concrete acceptance conditions. The template is not evidence. Use the owner's actual scope and weights. Keep the available public definition separate from the private snapshot. The snapshot is JSON with these fields:

- `schema_version` (1), `rubric_id`, `project`, `as_of` (ISO 8601 with offset), `components`.
- Each component has `id`, `name`, `weight` and `criteria`. Each criterion has `id`, `stage` (implementation, test or live), `points`, `criterion`, `met` (boolean), `evidence` and `gap`. Positive points sum exactly to the component weight. Weights sum to 100. An unmet criterion needs a gap. A met criterion needs evidence.
- Evidence entries have `path` relative to the snapshot, `revision` and `locator` (L1 or L1-L2). Check the cited evidence actually establishes the result and revision before marking a criterion met. The script checks file scope and nonempty line ranges, not the meaning of a claim. Never include secrets or personal details.

Freeze the scoring definition. The fingerprint includes the project, rubric ID, component and criterion identities, descriptions, stages and weights. Evidence, timestamps and status may evolve. A scoring change requires a new rubric version and a new baseline. The script rejects invalid snapshots and never compares scores across different fingerprints. Missing proof makes the global score unavailable. Do not infer missing history.

**Maintain the snapshot.** On each relevant handoff, the designated rubric owner checks only affected criteria against the new revision and evidence. Record each changed status, supporting locator and remaining gap, including regressions. Advance `as_of` only after reviewing the changes. Validate the candidate with `--check`, compare its fingerprint with the frozen definition, then replace the snapshot atomically. Preserve the previous snapshot if validation fails. A reporting worker uses the latest validated file and states the cutoff. If a newer handoff is missing from the snapshot, flag the gap and the last documented score rather than claiming a fresh measurement. Never change progress on the basis of a message alone.

**Run.** Use `python3 -B scripts/report.py --root REPORTS --rubric SNAPSHOT --check` to verify a snapshot without sampling usage. For a report, supply `--ledger LEDGER` instead of `--check`. Use a local JSON ledger with `project`, `automationId` and `observations`. Before sampling, check the current scheduled key for duplicates. Read the official 10,080-minute usage window once. Pass JSON on standard input:

```json
{"sampledAt":"2026-01-01T09:00:00+00:00","usage":{"windowDurationMins":10080,"usedPercent":10,"resetsAt":1767744000},"results":[],"versions":{},"priorities":[],"next":"Next milestone"}
```

For both modes, check for duplicate slots first, then validate the latest evidence-backed snapshot with `--check` before taking the single usage reading. Add the exact returned `validation` object to the example above. Keep subsecond precision in `sampledAt`. The report checks the snapshot, definition, evidence files and UTC ordering again. The receipt binds the input and does not certify the meaning of the evidence. A failed check calls for `"validation": null`. If the receipt fails or inputs drift, keep the actual usage, mark progress unavailable and do not resample. Older clients omitting the field retain the original checks. A receipt never refreshes the rubric cutoff.

Use actual observations. `resetsAt` is a Unix timestamp in seconds. Pass `usage: {}` if the window is unavailable. Only if independently verified, include `confirmation` for the latest pending report with `slot`, `automationId`, `threadId`, `turnId`, `messageId` and `completedAt` (Unix seconds). Inspect just the relevant official run and final message. A confirmation is not an assumption of owner receipt.

For hourly execution only, add `--slot YYYY-MM-DDTHH:00Z --automation-id JOB` and a `deliveryAttempt` object with the current official `automationId`, `threadId` and `turnId`. The script checks identity and uniqueness and appends one compact observation under a lock. A confirmed prior delivery can be reconciled in that transaction. The new record stays pending until delivery evidence exists. For on-demand work omit both arguments. Use `--baseline ID` only for an expressly requested prior observation. Without a slot, the ledger is read-only even with a supplied confirmation. `--dry-run` simulates an hourly run without writing. Verify both modes with temporary data and no live automations. If the script fails, keep the hourly report to two lines and mark missing values unavailable. For on-demand requests, deliver all eight sections and explain the blocker.

The scheduled key identifies the intended hour. A sample may arrive up to 15 minutes early or less than 60 minutes late. This local validation tolerance is not a guarantee of scheduler precision. Reject a sample that does not strictly follow the last stored observation. Match delivery evidence to the original thread and turn where recorded, reject reused final message IDs and require completion between the prior observation and the current sample. Reject an older snapshot of the same scoring definition. Store both the scoring fingerprint and snapshot digest. A score can be displayed with its original date, but comparison requires a rubric verified after the prior reading. A change in a future reset timestamp makes usage incomparable and does not prove a reset. When below reserve, show the shortfall and a zero recommended spending rate. Provide `owner` for the next action when known.

## On-demand reports

Whenever the owner asks for a current progress report, including 10 or 15 minutes after the last report, the supervisor delegates a fresh observation. The worker reads the existing evidence and samples actual usage once for this request. Return the report in the requesting conversation using the [eight sections and bars](#eight-sections-in-order). Deliver all eight sections even when progress is zero or data is unavailable.

1. Use the last valid completed automatic hourly report for this project as the default baseline. Verify the automation identity, completed run, published final result and matching observation. Skip pending, failed, duplicate or unverified runs. A draft, a prior on-demand response or the nominal scheduled time cannot serve as the baseline. If the owner specifies another interval, use that interval and explicitly identify its reference observation. If the requested reference is missing, state the gap instead of silently substituting another interval.
2. Show both actual local observation times with time zone, the elapsed duration and the nominal hourly slot separately. Calculate the change and rate using actual timestamps, including a partial hour. For an explicitly requested interval, distinguish the requested bounds from the actual measurements. Never infer a reading for a missing time.
3. Compare progress only on the same scope, rubric and denominator. Compare usage only within the same reset window. Show a reset separately from consumption and development gains. If no comparable baseline exists, report the current values with unavailable differences and rates. Preserve historical estimates with their dates and distinguish them from verified changes.
4. Treat the hourly data and delivery history as read-only. Do not change the hourly baseline, register, schedule, archival or notifications. Do not reserve an hourly key, reconcile delivery by writing records, start a job, send a separate notification or archive a thread. Repeated requests stay in the conversation and never replace the automatic baseline.

## Authorized hourly reporting

The independent schedule requires explicit hourly authorization. The supervisor assigns one reporting worker. The worker checks existing schedules, project, destination and permissions before making changes. Reuse the single matching independent job. If the inventory is incomplete or ambiguous, report the blocker. Create a job only with permission and confirmed absence. Keep monitors and other automations separate.

Use one local project cron job at minute 00 of every hour, every day, in local time. Run in a new thread per execution, independent of the supervisor. Enable normal notifications and deliver the report to the owner in the job result even with zero progress, missing evidence or errors. Verify the saved schedule, destination, enabled state and notification policy. Distinguish the computed next run from a scheduler-confirmed run. Continue until the owner stops reporting or the authorization expires.

Each run is an assigned worker. Use the [connection guide](threads.md) for new threads before dependent work. Preserve the supervisor's exclusive coordination role. Use existing records for independent reporting. Never initiate peer messages, tests or services to fill gaps. Check the scheduled UTC hour as a unique key, then sample usage once per interval. Preserve the actual local time and elapsed interval, including delayed runs and schedule changes. Reconcile previous delivery before repeating anything.

### Hourly output and notification

Publish only the two lines returned by the generator in a single plain text block. Align both 20-character bars. Fill completed work from the left and consumed Codex from the right. Show the remaining percentage on the same line as each bar. Use the last documented score when newer evidence awaits review. Record the cutoff and discrepancy in the worker's internal notes. Do not add headings, dates, scenarios, commentary or other figures.

```text
Treabă făcută  ████████████▓▒░░░░░░  66%   Δ +6 pp   Treabă rămasă 34%
Codex păpat    ░░░░░░░░░░░░░░░░░░▒▓   7%   Δ +7 pp   Codex rămas   93%
```

In both formats mark each complete five-point gain with ▓ and a partially changed cell or regression with ▒. Use the exact signed delta for magnitude and direction. Show Δ ? independently for each unavailable comparison. The example compares against 60% complete and 0% consumed. Section 1 of the detailed report keeps its four bars and marks the completed and consumed rows.

Use only the completed work and remaining Codex percentages in the notification. For this example, set the title to “Treabă făcută 66%” and the summary to “Codex rămas 93%”. Use the actual values in each run. If a value is unavailable, use “indisponibil” in place of its bar and percentage, including in the corresponding notification field.

## Eight sections in order

For on-demand delivery, use the owner's language, a local timestamp, the observation interval, tables and labeled bars. Include all eight sections. Show unknown values as unavailable and label historical estimates with their date. Use 20 characters per percentage bar, one filled block per five percentage points rounded to the nearest block. Show the numeric value separately. Never draw an empty bar for missing data.

1. **Project and Codex.** Four 20-character bars for project complete, project remaining, Codex consumed and Codex remaining. Show the 30% reserve, usable budget above it and the difference between available usage and remaining project work. Label that difference as a comparison of percentages, not a forecast.
2. **Hourly usage.** Show recent readings, consumption between readings, actual elapsed time and rate in percentage points per hour. Include relative rate bars for the last two intervals and recent mean. Include idle intervals, note rounding and compare rates only with a valid baseline.
3. **Development and usage changes.** Compare like-for-like observations. Show development gains, usage consumed and usage recovered at reset separately. Distinguish technical estimates, verified milestones and functional tests. Never treat a changed rubric or a reset as development progress. Report the measured efficiency and its basis as described below.
4. **Components.** Show a percentage bar per component, sorted by progress, with evidence and scope. Distinguish dated maturity estimates from certified progress. Never average unrelated scores or use passing tests as the overall project percentage.
5. **New results and versions.** Name the changes since the preceding report, version, environment, evidence and state. Distinguish public releases, candidates, local trials and simulations. State when nothing changed.
6. **Budget surplus or deficit.** Show the next reset, time remaining, usable budget, recommended daily and hourly rates, observed rate and signed variance. For a verified 168-hour cycle with a 30% reserve, planned consumption is 70 percentage points times elapsed hours divided by 168. Subtract actual consumption to find the surplus or deficit. When justified, project the reserve and exhaustion dates and compare them with reset. State assumptions.
7. **Completion scenarios.** For each rate of 1, 2, 3 and 4 usage points per development point, multiply the remaining project percentage by the rate. Subtract the cost from remaining usage and show any deficit. The maximum rate for keeping the reserve is usable budget divided by remaining development when positive. These are scenarios, not measured productivity. Show the conditional projection from section 3 separately.
8. **Verdict and priorities.** Report feasibility, blockers, owners, next milestone, next report time and evidence. Identify the missing evidence for unavailable calculations.

### Efficiency and final quota in both formats

For every new hourly observation, preserve the project scope, rubric identifier, method, weights, numerator and denominator or underlying source values, evidence, raw score, precision, actual local and UTC timestamps, `usedPercent` and `resetsAt`. Keep estimates distinct from verified scores. Explain any missing basis. Never rewrite historical observations or require an extra approval for reporting. On-demand observations remain in the conversation.

Keep the comparison in the hourly record and apply these presentation rules to the on-demand report.

**Section 3.** Use the same two observations for both changes. Report the actual interval, duration, method, evidence and limits. Compare only the whole project with the same scope, rubric, method and weights, and Codex usage within the same reset window. Never combine module scores, incompatible grids, different intervals or resets. Calculate from source values before rounding. Hypothetical gains of 7–8 points are not demonstrated progress.

- `efficiency = global progress change (pp) / Codex usage consumed (pp)`. Consumption is the increase in used percentage. With verified zero progress and positive consumption, efficiency is zero. If consumption is zero, the baseline is missing, values are incomparable or unchanged rounded readings hide the difference, mark efficiency unavailable. A rounded tie alone cannot establish stagnation.
- **Section 7.** Repeat the interval and efficiency. Only for a positive measured efficiency with sufficient evidence, assume the same efficiency continues without a future reset. Label the projection conditional. Calculate `required = (100 − current global progress) / efficiency`, `final quota = available now − required` and `reserve margin = final quota − 30`. Show negative results. If required usage exceeds available usage, give the deficit in points separately from any reserve shortfall. For a nonpositive efficiency or insufficient evidence, mark the projection and margin unavailable.

The optional [arithmetic helper](../scripts/progress.py) accepts paired observations. Supply timezone-aware datetimes for observation and reset times, and the window start when known. Compare instants in UTC, including repeated local hours. Both readings must fall within the window, including its start and excluding its reset. A stale reset cannot support a projection. Set `verified` only for evidenced global scores. Use a consistent rubric identifier covering the method and weights. Supply exact fractions when available and mark rounded values. The helper has no access to the hourly register and does not establish evidence on its own.

### Reversible archival

Only an authorized automatic hourly run may perform this cleanup. On-demand reports never perform archival.

Archival requires explicit authorization. Prepare and save the current report first. Before the final response, make one bounded cleanup pass with official thread inventory, read and archive tools. Keep the current report visible. If it is not ready, protect the latest completed report. Verify the exact automation ID from each candidate's run metadata, its earlier interval, completed final response, full history and current state. A title alone is insufficient. Exclude active, pending, human, mixed, newer or uncertain threads. Recheck each candidate immediately before archiving. Archive only previous completed reports of the same automation.

In Codex, call `set_thread_archived` with `archived=true` for each eligible ID. Check the returned ID and archive status. Verify that the archived IDs appear in the archive and disappear from the visible list, and that the current report remains visible. Record a failed or unconfirmed result as such. Never delete threads. If access, evidence, permission or time is missing, skip cleanup and deliver the report even if archival fails. Never start another job for cleanup.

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

For a detailed on-demand report, summarize the public release and candidate, percentages with denominators, end-to-end evidence, changes since the last delivered report, partial work, the first blocker, the assignee, the next step, and remaining resources. When nothing has changed, avoid repeating updates outside requested reports.

Keep the latest observation separate from the last delivered report. Record time, method, revisions, denominators, raw values, usage, and evidence. Compute percentage-point changes from unrounded values. Flag changes in method, denominator, scope, or usage window. Mark the difference as incomparable unless you can reconstruct the same basis. Omit changes for the first observation.

For automatic reports only, reserve a unique ID for each report. After confirmed delivery, update history and the delivered baseline atomically. Use a transaction or write one temporary file in the same directory and rename it under a lock. Check the revision before concurrent writes. Keep the delivered baseline unchanged during interim checks. After an interruption, look up the report ID in delivery history and reconcile the outcome before resending.

## Protect the reserve

Read actual usage when available. For Codex, find the 10,080-minute window regardless of its position and calculate `100 − usedPercent`. If missing, report “unknown.” Compare progress and usage across equivalent windows and state when usage resets. Aim to keep a 30% weekly reserve. If projected usage threatens it, reuse evidence, remove duplicate work, reduce secondary tasks, and adjust the frequency of checks within the agreed scope. Treat the reserve as a target. Keep the highest priority moving while preserving safety and UI quality. Respect hard limits and pauses.

Estimate completion only from comparable periods, demonstrated progress, and dependencies of known duration. State the measurement period, assumptions, and estimated range. If the pace is unstable, data is missing, or a blocker has no known end date, report the ETA as unknown and identify the evidence needed to recalculate it.
