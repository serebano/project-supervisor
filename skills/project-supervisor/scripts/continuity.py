"""Evaluate one authorized observation. Never send, reserve or modify a record."""
import argparse
from datetime import datetime, timezone
from graphlib import TopologicalSorter
import json
import sys


THREADS = {"active", "idle", "notLoaded", "paused", "archived", "unknown", "waitingOnApproval"}
TASKS = {"ready", "running", "waiting", "blocked", "done", "paused"}
DELIVERIES = {"prepared", "reserved", "sent", "delivered", "accepted", "closed", "uncertain", "failed"}
IN_FLIGHT = {"reserved", "sent", "delivered", "accepted", "uncertain"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def identifier(value):
    return (text(value) and len(value) <= 180 and "/" not in value
            and value.isprintable() and not any(c.isspace() for c in value))


def fields(row, names):
    require(isinstance(row, dict) and set(row) == set(names.split()), "Invalid fields")


def moment(value):
    require(text(value), "Missing timestamp")
    dt = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    require(dt.utcoffset() is not None, "Timestamp requires an offset")
    return dt.astimezone(timezone.utc)


def unique(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "Duplicate JSON key")
    return obj


def identifiers(values):
    require(isinstance(values, list) and all(map(identifier, values))
            and len(set(values)) == len(values), "Invalid identifier list")


def index(rows, names):
    require(isinstance(rows, list), "Expected a list")
    result = {}
    for row in rows:
        fields(row, names)
        key = row["id"]
        require(identifier(key) and key not in result, "Invalid or duplicate ID")
        result[key] = row
    return result


def validate(data):
    fields(data, "v project observed validUntil paused supervisor threads tasks held deliveries")
    require(type(data["v"]) is int and data["v"] == 1 and identifier(data["project"]), "Invalid project or format")
    require(type(data["paused"]) is bool, "Invalid pause")
    start, end = moment(data["observed"]), moment(data["validUntil"])
    require(start < end, "Invalid observation interval")
    people = index(data["threads"], "id state approval send wake")
    require(identifier(data["supervisor"]) and data["supervisor"] in people, "Missing supervisor")
    for person in people.values():
        require(person["state"] in THREADS and all(type(person[p]) is bool for p in ("approval", "send", "wake")),
                "Invalid thread state or rights")
    tasks = index(data["tasks"], "id owner revision priority state authorized next doneWhen evidence resource depends resume")
    for task in tasks.values():
        require(task["owner"] == "" or (task["owner"] in people and task["owner"] != data["supervisor"]),
                "Invalid worker")
        require(identifier(task["revision"]) and task["state"] in TASKS
                and type(task["priority"]) is int and task["priority"] >= 0
                and type(task["authorized"]) is bool, "Invalid task")
        require(all(isinstance(task[p], str) for p in ("next", "doneWhen", "evidence", "resume")),
                "Invalid handoff")
        require(task["resource"] == "" or identifier(task["resource"]), "Invalid resource")
        identifiers(task["depends"])
        require(task["id"] not in task["depends"] and all(dep in tasks for dep in task["depends"]),
                "Unknown or self dependency")
    # A dependency cycle needs a corrected handoff, never a wake-up.
    tuple(TopologicalSorter({k: t["depends"] for k, t in tasks.items()}).static_order())
    identifiers(data["held"])
    require(isinstance(data["deliveries"], dict), "Invalid delivery ledger")
    for key, status in data["deliveries"].items():
        parts = key.split("/")
        require(len(parts) == 5 and parts[0] == data["project"] and all(map(identifier, parts))
                and status in DELIVERIES, "Invalid delivery key or status")
        _, task_id, _, outcome, receiver = parts
        require(task_id in tasks and receiver in people, "Unknown delivery task or recipient")
        require((outcome == "idle" and receiver == data["supervisor"])
                or (outcome == "ready" and receiver != data["supervisor"]),
                "Invalid delivery type or recipient")
    return people, tasks, start, end


def stop_reason(person):
    if person["state"] in {"paused", "archived"}:
        return person["state"]
    if person["approval"] or person["state"] == "waitingOnApproval":
        return "approval"
    return ""


def supervisor_check(data, person, issues, fresh, direct):
    """One notice for the highest-priority unresolved coordination need."""
    state = person["state"]
    key = ""
    if issues:
        key = "/".join((data["project"], issues[0]["id"], issues[0]["revision"], "idle", person["id"]))
    prior = data["deliveries"].get(key)
    if not fresh:
        decision, reason = "revalidate", "observation"
    elif data["paused"] or stop_reason(person):
        decision, reason = "hold", "project-pause" if data["paused"] else stop_reason(person)
    elif state in {"unknown", "notLoaded"}:
        decision, reason = "revalidate", "thread-state"
    elif direct:
        decision, reason, key = "wait", "direct-owner", ""
    elif not issues:
        decision, reason = "wait", "no-uncovered-step"
    elif state == "active":
        decision, reason = "watch", "supervisor-active"
    elif prior:
        decision, reason = ("deduplicated" if prior in {"accepted", "closed"} else "revalidate"), prior
    elif any(k.split("/")[3:] == ["idle", person["id"]] and value in IN_FLIGHT
             for k, value in data["deliveries"].items()):
        decision, reason = "revalidate", "notice-pending"
    elif not (person["send"] and person["wake"]):
        decision, reason = "escalate", "no-authorized-wake"
    else:
        decision, reason = "alert", "idle-with-uncovered-step"
    return dict(state=state, decision=decision, reason=reason, key=key)


def plan(data, now):
    people, tasks, start, end = validate(data)
    fresh = start <= moment(now) < end
    supervisor = data["supervisor"]
    ledger = data["deliveries"]
    busy, held, pending, notices = set(), set(data["held"]), set(), set()
    done = {t["id"] for t in tasks.values() if t["state"] == "done" and text(t["evidence"])}
    for key, status in ledger.items():
        _, task_id, _, outcome, receiver = key.split("/")
        if outcome == "idle" and status != "closed":
            notices.add(task_id)
        if status in IN_FLIGHT and outcome == "ready":
            pending.add(task_id)
            busy.add(receiver)
    for task in tasks.values():
        if task["state"] == "running" or task["id"] in pending:
            busy.add(task["owner"])
            if task["resource"]:
                held.add(task["resource"])

    def assess(task, key):
        owner, state, resource = task["owner"], task["state"], task["resource"]
        if not fresh:
            return "revalidate", "observation"
        if state == "done":
            return ("complete", "evidence") if task["id"] in done else ("repair", "missing-evidence")
        if data["paused"] or state == "paused":
            return "hold", "project-pause" if data["paused"] else "task-pause"
        if not task["authorized"]:
            return "hold", "not-authorized"
        worker = people.get(owner)
        if worker and stop_reason(worker):
            return "hold", stop_reason(worker)
        if not all(text(task[p]) for p in ("next", "doneWhen", "evidence")):
            return "repair", "incomplete-handoff"
        if state in {"blocked", "waiting"}:
            if not text(task["resume"]):
                return "repair", "missing-resume-condition"
            if task["depends"] and all(dep in done for dep in task["depends"]):
                return "revalidate", "check-release-condition"
            return "wait", "dependency"
        if state == "running":
            if not worker:
                return "repair", "running-without-owner"
            return ("watch", "active") if worker["state"] == "active" else ("revalidate", "running-but-idle")
        if any(dep not in done for dep in task["depends"]):
            return "wait", "dependency"
        if task["id"] in notices:
            return "revalidate", "supervisor-notice"
        if key in ledger:
            previous = ledger[key]
            if previous == "closed":
                return "deduplicated", "closed"
            if previous == "accepted" and worker["state"] == "active":
                return "watch", "accepted"
            return "revalidate", previous
        if task["id"] in pending:
            return "revalidate", "previous-assignment"
        if resource and resource in held:
            return "wait", "resource-occupied"
        if not worker:
            return "assign", "missing-owner"
        if owner in busy:
            return "wait", "owner-occupied"
        if worker["state"] in {"unknown", "notLoaded"}:
            return "revalidate", "thread-state"
        if worker["state"] == "active":
            return "continue", "active-owner"
        if not worker["send"] or not worker["wake"]:
            return "escalate", "no-authorized-wake"
        return "resume", "eligible-idle"

    results, issues, available = [], [], []
    for task in sorted(tasks.values(), key=lambda t: (t["priority"], t["id"])):
        owner = task["owner"]
        key = "/".join((data["project"], task["id"], task["revision"], "ready", owner)) if owner else ""
        decision, reason = assess(task, key)
        if decision in {"resume", "continue", "escalate"}:
            busy.add(owner)
            if decision != "escalate" and task["resource"]:
                held.add(task["resource"])
        if decision in {"resume", "continue", "escalate", "assign"}:
            available.append(task["id"])
        if (decision in {"resume", "escalate", "assign", "repair"}
                or (decision == "revalidate" and reason not in {"observation", "previous-assignment", *DELIVERIES})):
            issues.append(task)
        results.append(dict(id=task["id"], owner=owner, state=task["state"], key=key,
                            decision=decision, reason=reason))
    direct = any(t["decision"] == "resume" for t in results)
    return dict(v=1, project=data["project"], observed=data["observed"], fresh=fresh,
                progress=dict(done=len(done), total=len(tasks)), available=available,
                idle=sorted(p["id"] for p in people.values() if p["id"] != supervisor
                            and p["state"] == "idle" and not stop_reason(p)),
                supervisor=supervisor_check(data, people[supervisor], issues, fresh, direct), tasks=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--now", required=True, help="Reference instant with UTC offset")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(2_097_153)
        require(len(raw) <= 2_097_152, "Input exceeds 2 MiB")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        result = plan(data, args.now)
    except (TypeError, ValueError, OverflowError, RecursionError):
        parser.error("Invalid observation. Refresh the record before taking action.")
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
