# Work continuity

A handoff is a decision point. Do this immediately when a result arrives, a task ends, a dependency changes, a worker becomes idle or a permission changes. Do not wait for the hourly report.

## Who does what

1. Before yielding, the owner records the outcome, current revision or evidence ID, timestamp, evidence location, recipient, next concrete action and its observable finish condition. A worker who can continue the next step within the same authorized assignment does so immediately. A blocker needs its exact release condition and a responsible owner. Record a genuinely independent alternative as a separate ready task. If the scope is exhausted, close it. Never create work to keep a thread busy.
2. One worker maintains a compact local record of unfinished work and relevant completions. Include the remaining authorized backlog, including tasks with no owner, even when a different task is active. A blocked primary task must not hide an unrelated alternative. Do not clone the same work under multiple IDs or assign a busy owner a second task. The supervisor assigns another eligible owner only after the previous owner has released the work and any dispatch has been reconciled.
3. One independent worker checks that record against current project metadata, including the supervisor, using the [checker](../scripts/continuity.py). On each relevant event read only changed handoffs, matching delivery evidence and the current roster. Collect actual thread status and approval state. A scheduled independent monitor, if already authorized, may run one identical check as a fallback when the supervisor itself is idle. This skill creates and changes no automations. No polling, timers, loops, repeated nudges, automated replies or self-wakes. A checker without verified event delivery cannot promise immediate recovery.
4. The supervisor coordinates authorized work. The independent worker never takes over supervision. If the supervisor is idle with uncovered work, surface one current need through the permitted channel. A separate monitor does not inherit another sender's rights. Do not use a monitor to override an approval or a pause.
5. Reserve and send only after the final checks below. When all remaining waits are justified, record the dependency, evidence needed, responsible owner and verified event source once. End the turn. If no event source can resume the work, report that limitation. An idle person alone is no reason to send a message.

## One observation

From the skill directory, an authorized worker passes an explicit timezone-aware reference time and a local observation. The fixed command reads literal JSON. Never interpolate a handoff into a shell.

~~~sh
python3 -IB scripts/continuity.py --now 2026-01-01T09:02:00Z < continuity.json
~~~

~~~json
{
  "v": 1,
  "project": "example",
  "observed": "2026-01-01T09:00:00Z",
  "validUntil": "2026-01-01T09:05:00Z",
  "paused": false,
  "supervisor": "lead",
  "threads": [
    {"id":"lead","state":"active","approval":false,"send":false,"wake":false},
    {"id":"editor","state":"idle","approval":false,"send":true,"wake":true}
  ],
  "tasks": [
    {"id":"publish","owner":"editor","revision":"candidate-7","priority":0,
     "state":"waiting","authorized":true,"next":"Publish the reviewed package",
     "doneWhen":"Public checksum matches","evidence":"review.md L7",
     "resource":"release","depends":[],"resume":"CI passes on candidate-7"},
    {"id":"guide","owner":"editor","revision":"doc-3","priority":1,
     "state":"ready","authorized":true,"next":"Verify the guide against the sample",
     "doneWhen":"Example output matches","evidence":"guide.md L12",
     "resource":"","depends":[],"resume":""}
  ],
  "held": [],
  "deliveries": {}
}
~~~

The example returns one proposed resumption for `guide`. It leaves `publish` waiting. Input is UTF-8 JSON up to 2 MiB. The checker runs once with the standard library, emits a JSON plan and exits. It never reads profiles, searches transcripts, performs a network call, writes files, sends messages, changes permissions or schedules work. Invalid input exits with code 2 and produces no plan. Owner-controlled files and the actual evidence stay local.

- Supply every field shown. IDs are stable, nonempty tokens of up to 180 printable characters without whitespace or slashes. Use an opaque ID for a revision containing slashes. Timestamps require an offset. Set a short, explicit validity window based on when the evidence was observed. Never refresh a stale timestamp without rereading current evidence.
- Include the supervisor and all relevant project workers exactly once. Exclude unrelated projects. Use `active`, `idle`, `notLoaded`, `unknown`, `waitingOnApproval`, `paused` or `archived`. Only a verified idle thread is eligible to resume. A cold or missing thread needs a current activity check. Resolve the last turn and any pending approval before classifying a cold thread as idle. A pause or approval blocks the affected scope regardless of delivery history.
- Set `send` and `wake` for the actual sender and recipient at this observation. Both require explicit, current rights. Use false if absent or uncertain. Check authorization for delegation and execution separately. Set `authorized` only after verifying task scope, revision, owner eligibility, approvals and any project-specific limits. A global pause blocks the entire project.
- A task has state `ready`, `running`, `waiting`, `blocked`, `paused` or `done`. Use `owner:""` for unassigned work. Do not assign execution to the supervisor. Use a unique, stable task ID per outcome. An empty `resource` means no exclusive resource. List occupied resource IDs in `held`. `depends` lists task IDs with required completed evidence. A dependency cycle invalidates the observation. Never mark an unverified external result done. Record a waiting condition in `resume`. A satisfied dependency on a waiting task prompts revalidation before its state changes to ready.
- `deliveries` maps stable `project/task/revision/ready/recipient` keys to delivery states. Include outstanding claims and history for current decisions, including previous assignments. A supervisor notice uses `project/task/revision/idle/supervisor`. Retain the same key through retries, restarts and repeated events. The two event types are case-sensitive. Use known task IDs and roster members. Only the supervisor receives an idle notice, and only workers receive ready events.

## Interpret and act once

The output includes `fresh`, the observed `idle` worker IDs, `progress` as evidenced completions and total tasks in this observation, `available` task IDs, per-task decisions and the supervisor decision. These task counts describe the observed queue only. Use the separate frozen rubric for product progress. The checker can only evaluate the evidence supplied. An incomplete queue or a stale handoff can hide work.

- Outside the half-open observation window, refresh before any action. For fresh data, assess work in ascending numeric priority and then task ID. Busy workers, active reservations and occupied resources take precedence. At most one immediate choice per owner and one runnable choice per exclusive resource. Release or reconcile existing ownership before reassignment.
- `continue` is for an active owner to continue within scope, without a wake. `resume` proposes one eligible idle owner. `assign` needs a verified owner. `escalate` identifies a missing authorized route. Availability alone never grants authority. `watch`, `hold`, `wait`, `complete` and `deduplicated` do not trigger a send. `repair` and `revalidate` require evidence or an updated record. Never repeat work merely because a thread is idle.
- With uncovered work, an idle supervisor can yield `alert`. Otherwise its state calls for a wait, coordination by the active supervisor, revalidation, a hold or an escalation through an authorized route. Direct eligible owners have priority. A plan with a direct resumption suppresses supervisor alerts. A pending supervisor notice prevents a direct wake for that step until reconciliation. Do not wake both a supervisor and a worker for the same step. If the assigned worker handles it directly, record that outcome first and reassess outstanding gaps.
- Before dispatch, recheck the current revision, permissions, approvals, pauses, dependency result, recipient activity, resource ownership and prior delivery under the shared record's lock. Discard any changed proposal. Atomically claim the event key, owner and resource together. If another worker holds any of them or no atomic claim is possible, do not send. Record the result after the operation. The offline checker neither claims nor dispatches.
- Track `prepared`, `reserved`, `sent`, `delivered`, `accepted` and `closed` separately. A successful send alone never proves acceptance or execution. If delivery is uncertain use `uncertain`. Check the matching recipient history and actual work before any retry. A missing acknowledgment is not a failure. Use `failed` only for a known failure. Reopen a prepared or failed event for one attempt only after verified non-delivery, required permission and an explicit release of the old claim under the same key. Preserve the history in the durable record. Exclude only that reconciled entry from the active decision input. Close superseded events. An acknowledgment never triggers another message.
