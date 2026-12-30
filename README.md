# Project Supervisor

Project Supervisor is a Codex skill for coordinating projects across agents and work threads. The supervisor never executes tasks directly. It communicates, assigns work, follows worker messages, evaluates the evidence received, and reports. Workers execute their assignments without recursive delegation.

Even a read-only inspection, a quick check, an urgent fix, or a direct request to run a command requires delegation. Workers handle research, terminal commands, records, tests, administration, publication, and verification. If delegation is unavailable, the supervisor reports the blocker and leaves the task unexecuted.

Try this in a new Codex session after installation. The supervisor responds in your language.

```text
$project-supervisor Coordinate this project. Assign an authorized worker to inspect
the existing evidence and report ownership, progress, and the first blocker.
```

**You control permissions.** The supervisor can delegate only within the scope you approve. Each sender needs permission to message or resume a thread. Installing the skill starts no agents, changes no permissions, and schedules no automations.

## Install

With Git and Python 3.9 or later, run these commands in a directory that has no existing `project-supervisor` checkout.

```sh
git clone --branch v1.11.0 https://github.com/serebano/project-supervisor.git
cd project-supervisor
python3 install.py
```

On Windows, you can use `py -3` in place of `python3`. The installer copies only the twelve skill files to `~/.agents/skills/project-supervisor`. It stops if the skill already exists there or in `$CODEX_HOME/skills` (by default `~/.codex/skills`). It downloads nothing and leaves global instructions untouched.

Alternatively, download the [v1.11.0 ZIP](https://github.com/serebano/project-supervisor/releases/download/v1.11.0/project-supervisor.zip) and compare its SHA-256 digest with the [published checksum](https://github.com/serebano/project-supervisor/releases/download/v1.11.0/SHA256SUMS). Extract it into a temporary directory. Move the `project-supervisor` folder into `~/.agents/skills/` only if you have no existing installation in either location.

Open a new session and try the prompt above. If the skill is missing, restart Codex and check [how Codex discovers skills](https://developers.openai.com/codex/skills/).

## Optional startup instructions

Codex can select the skill from its description. To apply it from the first message of each new project, manually add the [startup text](skills/project-supervisor/references/bootstrap.md) to your existing global instructions. The main thread coordinates and assigned workers execute directly. Active projects keep their mandate. The installer leaves global instructions untouched.

The global file is usually `~/.codex/AGENTS.md`. If you set `CODEX_HOME`, look there instead. A nonempty global `AGENTS.override.md` takes precedence. Back up the effective file, then add the startup text once in a clearly marked section or update the existing section. Preserve unrelated instructions. Start a new session and verify its startup rules. To remove the preference, delete only the section you added. See [how Codex reads instructions](https://developers.openai.com/codex/guides/agents-md/).

## Work with a team

- Start each internal thread, agent, task, handoff, and automation title with `<model and version> <effort> · <subject>`, for example `GPT-6.3 Astra xhigh · Review the login form`. New technical names with restricted characters use a compatible prefix such as `gpt_6_3_astra_xhigh_login_review`. Preserve existing identifiers, public titles, and history.
- Have a worker check metadata before assigning a title, use `unknown` for each missing field, read back the saved title, and verify it again when the model or effort changes. Report unavailable readback as unverified.
- Keep the current assignee, model, and effort for ongoing work. All UI tasks require GPT-6.3 Astra with `xhigh` reasoning or `max` for difficult problems. Flag unavailable configurations.
- State the priority, boundaries, and permitted actions. Ask a worker to verify model availability and the relevant project state.
- To resume work automatically when an external dependency clears, you need a configured event or an authorized periodic check. Without one, return to the thread and ask the supervisor to assign a worker to verify the result and coordinate resumption.
- For a progress report, ask for implementation progress, functional test results, and the first blocker separately. The [reporting guide](skills/project-supervisor/references/reporting.md) explains estimates and the weekly usage reserve.

## Keep authorized work moving

Before a worker stops, record the next concrete step and its owner, or the blocker and exact condition for resuming. When a result arrives, check the ready queue immediately. One independent worker checks the team and supervisor with the [offline continuity check](skills/project-supervisor/references/continuity.md). It reads one small observation and suggests at most one next step per worker. It sends no messages and starts no timers. A successful dispatch still needs evidence of acceptance. An already authorized independent monitor can use the same check as a fallback.

## Hourly reports and cleanup

For a current report on demand, including a 10- or 15-minute check, request a fresh observation in the conversation. Use eight sections and bars. Compare actual observation times with the last valid completed automatic hourly report unless the owner specifies another interval. Show elapsed time and resets separately. Leave the hourly baseline, register, schedule, archival and notifications untouched. See [on-demand reports](skills/project-supervisor/references/reporting.md#on-demand-reports).

Only with owner authorization, assign a worker to check for an existing report job. Reuse one independent local job at minute 00 of every hour, with a fresh thread per run and normal notifications even without progress. The [reporting guide](skills/project-supervisor/references/reporting.md) specifies two aligned hourly bars. Treabă făcută fills from the left with Treabă rămasă on the same line. Codex păpat fills from the right with Codex rămas on the same line. Notifications show only Treabă făcută and Codex rămas. With separate permission, archive only earlier completed reports from that same automation. Preserve the latest report, active and human conversations. Publish even when archival fails.

The on-demand report shows measured whole-project progress per Codex point in section 3. Section 7 projects the final quota and margin above the 30-point reserve only with a positive comparable rate and no future reset. Use the [reporting guide](skills/project-supervisor/references/reporting.md#efficiency-and-final-quota-in-both-formats) and the optional [arithmetic helper](skills/project-supervisor/scripts/progress.py).

## Deterministic reports

Run `report.py --check` on the latest snapshot before reading usage. Include the returned `validation` object with the sample. The two primary bars mark changes relative to the confirmed baseline. A missing comparison shows Δ ?. Notifications still contain only the completed and available percentages.

Use one economical worker and the [offline report generator](skills/project-supervisor/scripts/report.py) for both formats. It reads a local rubric and ledger, validates evidence references, computes the result and renders the two hourly lines or all eight on-demand sections. The [generic rubric](skills/project-supervisor/references/rubric-v1.json) is a template without private evidence. Follow the [input and ledger contract](skills/project-supervisor/references/reporting.md#deterministic-reporting) for a project-specific snapshot.

The worker uses a single official usage sample and only the relevant delivery metadata. An on-demand run is read-only. Validate the installation with disposable fixtures and `python3 test_install.py`. These tests create no schedules or messages.

## Safe handoffs and QA

Use the [safe handoff and QA guide](skills/project-supervisor/references/safe-handoffs.md). Write Markdown as inert data without shell evaluation, using a direct file tool or the [literal append helper](skills/project-supervisor/scripts/handoff.py). Test with harmless canaries in disposable directories. Block each QA launch until the assigned worker verifies demonstrated isolation and the exclusive slot. Respect pauses and preserve the owner's running applications.

## Workflow changes

For every workflow change, delegate synchronization with the canonical GitHub source and verification of session startup against the published revision. Follow the [startup and synchronization guide](skills/project-supervisor/references/bootstrap.md). Keep private and machine-specific data out of the repository. Record unresolved publication, installation or startup checks separately.

## When a thread joins the project

On creation or discovery, the supervisor immediately assigns a worker to verify the new thread's connections before dependent work. The worker checks the current project roster, titles and IDs, including the supervisor and idle peers. Archives and other projects stay out of scope.

The worker verifies explicit permission in each sending thread for its intended recipients. Existing evidence can cover both directions with a peer. For N peers, check 2N directions. A successful send, a matching receipt and a reaction are separate observations. The supervisor tells you immediately where to give missing permission, provides text to paste and lists the unresolved directions. After consent, the worker resumes only the gaps.

For example, with eight peers the new thread needs 16 directional checks. If all 16 have matching evidence, no test messages are needed. If you explicitly authorize a test, each permitted sender may send one minimal message per missing direction, with no reply or loop. A delay, a technical failure and a refusal are distinct outcomes. See the [new-thread guide](skills/project-supervisor/references/threads.md) for the ledger and consent wording.

## Update or roll back

Review local changes before switching versions. In a clean checkout, select a tag from [Releases](https://github.com/serebano/project-supervisor/releases). The following example updates to `v1.11.0`.

```sh
git status --short
git fetch origin --tags
git switch --detach v1.11.0
python3 install.py --update
```

The installer updates the existing location. If it finds two separate installations, it stops for manual review. It backs up the previous folder in `project-supervisor-backups` beside the `skills` directory and prints the backup path. Upgrading from v1.0.0 replaces the Romanian reporting guide with the English one and preserves the original in the backup. Repeating an update with identical files leaves them untouched.

To roll back, switch to the previous tag and repeat the update. Recover any personal changes from the backup. Run `python3 test_install.py` to test the installer in temporary directories.

[Changelog](CHANGELOG.md)
