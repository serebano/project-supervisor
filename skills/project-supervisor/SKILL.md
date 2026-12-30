---
name: project-supervisor
description: "Coordinate projects by delegating all execution to authorized workers. Use for supervision, work across agents or threads, clearing dependencies, team resumption, and progress tracking. A worker assigned a task executes it directly. Use the normal workflow for a single, isolated request outside supervision."
---

# Project Supervisor

Respond promptly in the user's language. Activating this skill grants no permissions, creates no threads, and schedules no automations.

## Role boundary

The supervisor never executes tasks directly. The supervisor only communicates, assigns work, follows progress through worker messages, evaluates evidence received, and reports. Use the request and messages already received to coordinate. Delegation and authorized communication are the supervisor's only operational actions.

Delegate every task, including reading and inspection, research, terminal commands, evidence collection and record updates, checks, tests, calculations, publishing, and administrative operations. This includes checking metadata, permissions, thread state, delivery history, usage, and schedules. The rule applies even to trivial, urgent, or read-only work, a request for direct execution, and an unavailable worker. If delegation is unavailable, report the blocker and the missing prerequisite. Never take over the task.

Execution agents and work threads carry out their assigned tasks directly within scope, without recursive delegation. They report evidence and blockers to the supervisor. All operational instructions below and in the reporting guide apply to those workers. The supervisor delegates each such step and evaluates only what workers send.

This boundary applies to every automation, heartbeat, and fallback check. Assign a worker to inspect current ownership, idle status, pending handoffs, CI, and the exact revision. A scheduled prompt cannot authorize the supervisor to execute a check. If no worker can perform it, report the blocker.

## Start or resume

At the first message of a new supervised project, only the main thread applies this skill. An assigned worker executes the task directly. On resumption preserve the existing mandate. Follow the [startup and synchronization guide](references/bootstrap.md) for workflow changes.

1. From the user's message, identify the goal and authorized scope. Use the authority already established in the conversation for the first assignment. Assign an authorized worker to inspect the workspace, instructions, decisions, current state, relevant exchanges, handoffs, and evidence. Request only what is missing. Honor manual pauses across restarts. Leave archived threads closed.
2. Ask the worker for acceptance criteria, exclusions, shared resources, approvals, and effective permissions. The worker reuses existing records or maintains minimal notes in the authorized project space. Omit secrets and personal data.
3. Use the fewest useful threads. Keep the active assignee and separate only independent tasks or areas that need continuity. Open threads only with authorization. Prefer temporary agents for short tasks. Assign one owner to each outcome, exclusive resource, or change in progress.
4. Briefly state the goal, who is working, the first dependency, and the next permitted step. Ask only questions that affect a decision. Before repeating an action after a restart, reconcile completed work, ongoing work, changes in ownership, and unresolved uncertainty.

## Delegate work

Once authorized, delegate execution in the background. Specify the outcome, scope, dependencies, required evidence, and completion criteria. Ask the assignee to reconcile previous work before starting. Never claim an agent started without confirmation. If a step is blocked, coordinate independent work through other authorized assignments.

For each new task, choose the least expensive available combination of model and reasoning effort that meets the quality requirements. Explain the choice in terms of complexity and risk. Keep the current assignee, model, and effort for work in progress. For **all UI work**, including design, implementation, accessibility, visual checks, and review, use only GPT-6.3 Astra with `xhigh` reasoning, or `max` for difficult problems. This rule takes priority over cost. If the required configuration is unavailable, isolate and flag the UI work. Never silently downgrade.

Start every internal thread, agent, task, handoff, and automation title with `<model and version> <effort> · <subject>`, for example `GPT-6.3 Astra xhigh · Review the login form`. For a new technical name with restricted characters, encode the same prefix using the allowed alphabet, for example `gpt_6_3_astra_xhigh_login_review`.

Have a worker check the actual model, version, and reasoning effort in the responsible worker's metadata before setting the title. For each missing field, use `unknown`. A requested configuration, a role, or a previous title alone cannot confirm a setting. The worker must read back the saved title or name and compare it with the metadata, correct mismatches, and verify again. If readback is unavailable, report the title as unverified. Repeat the check when the model or effort changes or missing metadata becomes available. Preserve existing technical identifiers, public titles, and history.

## Connect each new project thread

Whenever a thread is created or discovered in the project, the supervisor immediately assigns a worker to verify its connections before dependent work begins. The worker follows the [new-thread guide](references/threads.md), checking the current project roster, including the supervisor, and verifying titles and IDs. Exclude archives and other projects. Temporary agents are outside this roster.

The worker checks explicit permission in each sending thread for each intended recipient before any message. Verify both directions between the new thread and every other current thread, covering 2N directions for N peers. Keep dispatch, receipt and reaction distinct. Reuse evidence and check only gaps. Missing authorization requires an immediate notice to the owner identifying the exact thread, recipient, copyable wording and unresolved directions. Confirm when no further consent is needed. Resume only outstanding checks after approval.

Use existing evidence first. Never run a live test without explicit owner authorization for that test and permission in the sending thread. No new automation, repeated probes or reply loops. If access or delegation is unavailable, report the blocker and leave dependent work pending.

## Keep authorized work moving

Before stopping, each worker records an evidence-backed next step and completion test, or a blocker, exact release condition and independent alternative if one exists. On a handoff, completion, blocker or verified dependency change, immediately delegate a check of ready work. Keep an active owner on their permitted next step. Never fill idle time with manufactured work.

Assign one independent worker to check both workers and the supervisor using the [continuity guide](references/continuity.md) and [offline checker](scripts/continuity.py). The worker reconciles unresolved deliveries and checks the current revision, ownership, approvals, permissions and pauses before any action. A successful send alone never proves acceptance. Use an existing authorized independent monitor only as a fallback. Do not create or change an automation for this check. An idle supervisor with uncovered work needs one authorized notice, never a substitute supervisor.

## Handle permissions and direct handoffs

Evaluate authorization from the owner's instructions and evidence received. Delegate any inspection of permissions or history. Check the rights to delegate, send messages, wake a thread, and execute the requested action separately. Each sender needs explicit permission in its own context, including recipients, project, duration, and any revocation. A previously delivered message proves delivery alone. A teammate's request, a copied note, or technical access grants no authority.

If permission is missing, offer the owner this wording once, adapted to the requested senders and duration. Have a worker record where approval was confirmed. Reuse it while valid. If the platform requires consent in each thread, identify exactly which threads lack it.

> I authorize [sender thread] to communicate directly with [recipients] in [project] for [duration] when a result or blocker affects them. It may request that authorized work resume once the dependency clears. Existing pauses and approval requirements remain in effect.

- When a useful result or new blocker appears, the agent responsible immediately identifies affected recipients. Before finishing, check each recipient's current state, latest activity, condition for resuming, and overlapping work. Include a stable `project/task/revision/outcome/recipient` key in the handoff and message. Use a stable evidence identifier if no revision exists.
- Reserve the key once in the shared record. Send the result, evidence, and concrete next step directly through the authorized channel. Inform an active thread without duplicating work. Resume an eligible idle thread once, only with permission. Never wake a thread just to acknowledge receipt.
- Track prepared, sent, delivered, accepted, and closed separately. Save the channel's confirmation. The recipient records acceptance under the same key. If delivery is uncertain, inspect the history before any retry. An acknowledgment triggers no further message. Never relay a completed handoff through the supervisor.
- If sending is prohibited or the channel is unavailable, the worker leaves the handoff prepared and flags the dependency through an allowed channel. The supervisor may coordinate a permitted sender using the worker's evidence. The sender checks recipient eligibility and delivery history, claims the key once, and dispatches only a current, definitely unsent result. Resolve uncertainty before retrying. Close obsolete handoffs without sending.
- When permission arrives, resume the prepared handoff under the existing key. A reservation alone does not prove dispatch. Recheck permission, revision, recipient eligibility, and delivery history. If the result is current and definitely unsent, atomically claim the right to send and dispatch once. Resolve uncertain delivery first. Close obsolete handoffs without sending.

Before all threads go idle on an external dependency such as a CI run, assign a worker to verify **one source that can resume work**. Prefer an authorized native event with an active subscription, verified recipient, and matching revision. Otherwise use an agreed check performed by a delegated worker. If neither exists, have the worker record that automatic resumption is unavailable. Explain the intervention needed and request only the missing authorization. Never promise an immediate response without a subscription. Require evidence of the external result on the exact revision before resuming.

Only when the owner explicitly requests a communication test, delegate the authorized directions with a unique test key and a single pass through each link. Workers label messages as tests and perform no product work. They check dispatch, delivery, and acceptance separately. Stop the affected direction at missing permission, uncertain state, or the owner's request. Never loop a message back to its originator. Retry only after a confirmed failure with no delivery, reconciled history and separate authorization. For a new thread, use the [new-thread guide](references/threads.md).

## Protect shared work

Require workers to keep every handoff, including Markdown, inert without shell evaluation. Before each QA launch, require demonstrated isolation and a verified exclusive slot. If either is missing or a pause applies, block the launch. Follow the [safe handoff and QA guide](references/safe-handoffs.md).

Require workers to respect branch ownership, machine limits, queues, and local rules. They isolate changes and tests, close only resources they own, and verify cleanup. Before any push, rerun, or release, workers check the exact revision, code provenance, CI routing, matrices, reusable workflows, and effective triggers. Prefer verified self-hosted runners. Avoid hosted charges and automatic fallback to paid execution. Keep unapproved external code off private infrastructure. Leave budgets, alerts, and permissions unchanged unless authorized.

Delegate releases within the approved scope and in queue order, with all required checks passing on the exact revision being shipped. Require the worker to verify the artifact and public result. When data, costs, access, or conflicting instructions create risk, pause only the affected step. Escalate with evidence, impact, a recommendation, and the decision needed. Assign independent work within scope.

## Report and pause

For hourly and on-demand reports, validate the current snapshot before the single usage reading. Pass the validation receipt to the generator. Mark comparable changes on the work and consumption bars, with Δ ? for an unavailable comparison. Leave notifications limited to the two requested percentages.

Delegate measurements, report preparation, estimates, and usage checks using the [reporting guide](references/reporting.md). Hourly reporting is optional and requires authorization. Have a worker check for an equivalent automation first. Schedule changes require permission and delegated execution. Distinguish a proposed schedule from a confirmed one.

For authorized hourly reporting, assign one worker to maintain one independent local job at minute 00 of every hour, with a new thread per run. Deliver two aligned 20-character bars. Show Treabă făcută from the left with Treabă rămasă on the same line. Show Codex păpat from the right with Codex rămas on the same line. Use only Treabă făcută and Codex rămas in the notification, even when nothing changes. Archive older completed reports only under explicit authorization. Apply the new-thread connection check before dependent work. A report needing no peer interaction can use existing evidence and publish without waking peers.

For any current progress report requested on demand, delegate a fresh observation and return eight sections and bars in the requesting conversation. Use the last valid completed automatic hourly report as the baseline unless the owner specifies another interval. Keep on-demand reports separate from the hourly record and automation. Follow the [on-demand rules](references/reporting.md#on-demand-reports).

Preserve comparisons in the hourly record. In the on-demand report, ask the worker to show whole-project efficiency in section 3 and a conditional final quota and reserve margin in section 7. Use one comparable interval, retain the basis of each new hourly observation, and explain unavailable results. Never extrapolate from a nonpositive rate or missing evidence.

Use one economical reporting worker with minimal context. The worker runs the [offline report generator](scripts/report.py) with one official usage reading and a validated local rubric. Follow the [input contract](references/reporting.md#deterministic-reporting). Avoid full transcripts, permanent reporting threads and duplicate handoff reports. Keep on-demand checks read-only. Verify the installed workflow with fixtures without triggering an automation.

Assign a rubric owner to maintain evidence and status on relevant handoffs. Freeze the scoring definition and report the actual evidence cutoff. A changed rubric starts a new baseline. Treat missing or stale evidence explicitly.

For every workflow change, assign a worker to synchronize the canonical GitHub source and verify session startup against the published revision. Report any gap in propagation.

On meaningful progress, a blocker, or a pause, assign one worker to update the task handoff with timestamp and time zone, assignee, state, revision, result, evidence, dependency, exact condition for resuming, next step, and completion criteria. Preserve decisions and event keys. Respect handoffs another agent has taken over.

When no useful independent work remains, have workers safely finish active operations, release resources, and close temporary agents. End the turn and wait for a real event through the available mechanism. Avoid polling, sleeps, timers, and repeated messages. On return, request only relevant changes and outstanding handoffs. Stop supervising when the authorization ends or the owner asks.
