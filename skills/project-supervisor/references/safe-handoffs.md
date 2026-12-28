# Inert handoffs and QA launch gates

The supervisor delegates all writing, verification and testing. The assigned worker follows these rules for every handoff, session record, status note, report, message and generated document.

## Write data as data

- Treat all text as inert data, including Markdown, paths, commands shown for reference, links, examples and copied output. Never evaluate it in a shell or interpolate it into a command or script. Do not use an unquoted heredoc, command substitution, shell expansion, `eval`, `source` or a shell-enabled subprocess. Quotes or Markdown fences in the document do not protect a shell command.
- Use a direct file-writing tool or a fixed, reviewed writer with a separate data input. For a new block, the [append-only helper](../scripts/handoff.py) accepts literal UTF-8 bytes on standard input. Invoke it with an argument list and `shell=False`. Supply the authorized directory as `--root` and a relative Markdown path as `--path`. Include any needed separators in the payload. Never build a command string from the payload. For edits, use a direct patch restricted to the owned block.
- Verify the saved bytes and preserve other owners' blocks. Test the writing path in a disposable directory with harmless canaries, including backticks, dollar substitutions, quotes, redirections and multiline Markdown. Check byte equality and the absence of the canary file. Never use real application paths, credentials or a running service as a canary.

## Block unsafe launches

Before **every** launch of a QA copy, including isolated, background, automated and repeated launches, the authorized worker must independently verify both gates for the exact artifact and invocation:

1. **Demonstrated isolation.** Establish with non-launch evidence that the actual runtime isolates writable preferences, application data, caches, shared resources and service access from the owner's environment. Check identity, paths, permissions and the isolation boundary. A different executable path, a temporary directory, an environment variable, a handoff or a prior success alone is insufficient. Never launch to discover whether isolation works.
2. **Current exclusive slot.** Use the project's authorized queue. Successfully claim the slot for the first launch and check ownership immediately before every subsequent launch. Confirm the previous instance and any relaunched copies have exited. A stale claim, a prior handoff or an idle process list is insufficient.

Both gates are necessary. Respect explicit authorization, manual pauses and project restrictions. If any gate is missing, uncertain, stale or revoked, stop before launch and report the specific blocker. A slot never overrides a stop. Do not claim a slot while a pause forbids it.

Record the evidence, owner, exact executable path and PID. At completion, cancellation or error, close only the worker's own test copies, verify all have exited and release the slot. Preserve user applications, settings, data and services. Never revive withdrawn launch instructions.
