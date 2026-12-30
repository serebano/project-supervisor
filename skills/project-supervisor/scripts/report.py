"""Deterministic, offline project reports. Only --slot permits a ledger write."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from progress import Observation, Result, measure


UNKNOWN = "indisponibil"
HOUR = 3600
WINDOW = 10080
RESERVE = 30
DELIVERED = {"confirmed", "published", "published_in_thread"}
STAGES = ("implementation", "test", "live")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, names):
    require(isinstance(value, dict) and set(value) == set(names), "câmpuri invalide")


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "cheie JSON duplicată")
    return obj


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_object, parse_float=Decimal)


def encode_json(value):
    """Keep legacy decimal literals exact when appending a compact observation."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return "[" + ",".join(encode_json(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(encode_json(k) + ":" + encode_json(v) for k, v in value.items()) + "}"
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def stamp(value):
    require(isinstance(value, str), "ora trebuie să fie ISO 8601")
    time = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(time.utcoffset() is not None, "lipsește fusul orar")
    return time


def label(value):
    require(isinstance(value, str) and value.strip() and len(value) <= 500
            and not any(x in value for x in ("\n", "\r", "\x00", "|")), "text invalid")
    return value


def number(value):
    require(type(value) in (int, Decimal) and 0 < value <= 100, "pondere invalidă")
    return Fraction(value)


def identifier(value, seen):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value)
            and value not in seen, "identificator invalid sau duplicat")
    seen.add(value)
    return value


def proof(entry, directory, root, cache):
    fields(entry, ("path", "revision", "locator"))
    path = Path(label(entry["path"]))
    require(not path.is_absolute(), "dovada trebuie să aibă cale relativă")
    target = (directory / path).resolve()
    require(root in target.parents and target.is_file(), "dovadă absentă sau în afara dosarului")
    require(target.stat().st_size <= 8_000_000, "dovadă prea mare")
    label(entry["revision"])
    match = re.fullmatch(r"L([1-9]\d*)(?:-L([1-9]\d*))?", label(entry["locator"]))
    require(match, "locator invalid")
    first, last = int(match[1]), int(match[2] or match[1])
    if target not in cache:
        raw = target.read_bytes()
        cache[target] = raw.decode("utf-8").splitlines(), hashlib.sha256(raw).hexdigest()
    lines, _ = cache[target]
    require(first <= last <= len(lines) and any(line.strip() for line in lines[first-1:last]),
            "locator fără conținut")
    return (str(target), first, last)


def evaluate(path, root):
    """Validate one complete snapshot. A missing proof invalidates the global score."""
    path, root = path.resolve(), root.resolve()
    require(root in path.parents, "grila este în afara dosarului autorizat")
    raw = path.read_bytes()
    grid = parse_json(raw.decode("utf-8"))
    fields(grid, ("schema_version", "rubric_id", "project", "as_of", "components"))
    require(type(grid["schema_version"]) is int and grid["schema_version"] == 1, "schemă necunoscută")
    project = label(grid["project"])
    grid_id = identifier(grid["rubric_id"], set())
    as_of = stamp(grid["as_of"])
    require(isinstance(grid["components"], list) and grid["components"], "grilă goală")
    components, criteria, cache, rows, definition, gaps = set(), set(), {}, [], [], []
    stages = {}
    total = score = Fraction(0)
    for component in grid["components"]:
        fields(component, ("id", "name", "weight", "criteria"))
        key = identifier(component["id"], components)
        name = label(component["name"])
        weight = number(component["weight"])
        require(isinstance(component["criteria"], list) and component["criteria"], "criterii lipsă")
        earned = points = Fraction(0)
        rules = []
        counts = {stage: [0, 0] for stage in STAGES}
        references = 0
        for criterion in component["criteria"]:
            fields(criterion, ("id", "stage", "points", "criterion", "met", "evidence", "gap"))
            rule = identifier(criterion["id"], criteria)
            stage = criterion["stage"]
            require(stage in STAGES, "etapă invalidă")
            value = number(criterion["points"])
            description = label(criterion["criterion"])
            rules.append((rule, stage, str(value), description))
            points += value
            met, evidence = criterion["met"], criterion["evidence"]
            require(type(met) is bool and isinstance(evidence, list), "stare invalidă")
            require(isinstance(criterion["gap"], str), "lacună invalidă")
            require(not met or evidence, "criteriu bifat fără dovadă")
            locations = [proof(entry, path.parent, root, cache) for entry in evidence]
            require(len(locations) == len(set(locations)), "dovadă duplicată")
            references += len(locations)
            counts[stage][1] += 1
            if met:
                earned += value
                counts[stage][0] += 1
            else:
                gaps.append((name, label(criterion["gap"])))
        require(points == weight, "suma criteriilor diferă de pondere")
        definition.append((key, name, str(weight), sorted(rules)))
        total += weight
        score += earned
        rows.append((name, earned, weight))
        stages[name] = (counts, references)
    require(total == 100, "suma ponderilor trebuie să fie 100")
    canonical = json.dumps([1, project, grid_id, sorted(definition)], ensure_ascii=False,
                           separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    evidence = hashlib.sha256()
    for target, (_, signature) in sorted(cache.items()):
        evidence.update(json.dumps([target.relative_to(root).as_posix(), signature]).encode("utf-8"))
    return dict(project=project, grid=grid_id, digest=digest, snapshot=hashlib.sha256(raw).hexdigest(),
                evidence=evidence.hexdigest(),
                stages=stages, as_of=as_of,
                score=score, rows=rows, gaps=gaps, criteria=len(criteria), files=len(cache))


def fmt(value, suffix=""):
    if value is None:
        return UNKNOWN
    value = Fraction(value)
    with localcontext() as context:
        context.prec = 40
        decimal = Decimal(value.numerator) / Decimal(value.denominator)
        text = format(decimal, ".2f").rstrip("0").rstrip(".")
    return text.replace(".", ",") + suffix


def bar(value, size=20):
    if value is None:
        return UNKNOWN
    require(0 <= value <= 100, "bară în afara intervalului")
    n = int(Fraction(value) * size / 100 + Fraction(1, 2))
    return "█" * n + "░" * (size - n)


def seconds(start, end):
    elapsed = end.astimezone(timezone.utc) - start.astimezone(timezone.utc)
    return Fraction(elapsed.days * 86400 + elapsed.seconds) + Fraction(elapsed.microseconds, 1000000)


def from_usage(data, time):
    require(isinstance(data, dict) and data.get("windowDurationMins") == WINDOW, "fereastră Codex lipsă")
    used, reset = data.get("usedPercent"), data.get("resetsAt")
    require(type(used) in (int, Decimal, float) and 0 <= used <= 100 and type(reset) is int, "usage invalid")
    end = datetime.fromtimestamp(reset, timezone.utc)
    start = end - timedelta(minutes=WINDOW)
    require(start <= time.astimezone(timezone.utc) < end, "citire în afara ferestrei")
    return Fraction(str(used)), end


def prior_sample(row, project):
    if not row:
        return None
    data = row.get("usage") or {}
    time = stamp(row["localTime"])
    try:
        used, reset = from_usage(data, time)
    except (ValueError, TypeError, OverflowError, OSError):
        used, reset = None, None
    comparison = row.get("globalComparison") or {}
    verified = (comparison.get("method") == "weighted-criteria-v1" and comparison.get("scope") == project
                and comparison.get("verified") is True)
    digest = comparison.get("fingerprint") if verified else None
    progress = Fraction(comparison["numerator"]) if digest and comparison.get("denominator") == 100 else None
    return Observation(time, project, digest or "", reset, progress, used,
                       verified=progress is not None, rounded_usage=True)


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
                     + ["| " + " | ".join(row) + " |" for row in rows])


def validation(grid, checked):
    require(grid["as_of"] <= checked, "grilă ulterioară verificării")
    return dict(snapshot=grid["snapshot"], fingerprint=grid["digest"], evidence=grid["evidence"],
                checkedAt=checked.astimezone(timezone.utc).isoformat())


def exact_pp(delta):
    if delta is None:
        return UNKNOWN
    # Do not display a rounded zero or round a small change up to a whole cell.
    number = fmt(delta)
    if Fraction(number.replace(",", ".")) != delta:
        number = str(delta)
    return number + " pp"


def delta_label(delta):
    if delta is None:
        return "Δ ?"
    return "Δ " + ("+" if delta > 0 else "") + exact_pp(delta)


def marked_bar(value, delta, reverse=False):
    blocks = list(bar(value))
    if value is None:
        return UNKNOWN
    if delta:
        low, high = sorted((value - delta, value))
        for i in range(20):
            start, end = 5 * i, 5 * (i + 1)
            if low < end and high > start:
                blocks[i] = "▓" if delta > 0 and low <= start and end <= high else "▒"
    return "".join(reversed(blocks) if reverse else blocks)


def hourly_summary(sample, result):
    width = max(3, len(fmt(sample.progress, "%")), len(fmt(sample.used, "%")))
    delta_width = max(len(delta_label(d)) for d in (result.progress_delta, result.usage_delta))

    def row(label, value, remaining_label, delta, reverse=False):
        change = delta_label(delta)
        if value is None:
            return f"{label:<13}  {UNKNOWN}   {remaining_label:<13} {UNKNOWN}   {change}"
        blocks = marked_bar(value, delta, reverse)
        return (f"{label:<13}  {blocks}  {fmt(value, '%'):>{width}}   {change:<{delta_width}}   "
                f"{remaining_label:<13} {fmt(100 - value, '%')}")

    work = row("Treabă făcută", sample.progress, "Treabă rămasă", result.progress_delta)
    usage = row("Codex păpat", sample.used, "Codex rămas", result.usage_delta, reverse=True)
    return f"{work}\n{usage}\n"


def render(grid, sample, previous, data, reason=None, older=None, reference=None):
    result = measure(previous, sample) if previous else Result()
    progress, used = sample.progress, sample.used
    remaining = None if progress is None else 100 - progress
    available = None if used is None else 100 - used
    budget = None if available is None else available - RESERVE
    elapsed = seconds(previous.time, sample.time) if previous else None
    rate = result.usage_delta * HOUR / elapsed if result.usage_delta is not None and elapsed else None
    compare = previous.time.isoformat() if previous else UNKNOWN
    interval = f"{compare} → {sample.time.isoformat()} · {fmt(elapsed, ' s')}"
    title = f"# 📊 {sample.project} — Raport la cerere"
    nominal = reference or UNKNOWN
    report = [title, f"**{interval}** · Reper nominal {nominal}"]
    headings = ("Progres general vs. Codex Usage", "Evoluția consumului Codex",
                "Evoluția dezvoltării", "Progresul pe componente",
                "Ce am câștigat de la raportul precedent", "Suntem în plus sau în minus cu usage-ul?",
                "Ne ajunge Codex pentru 100%?", "Verdictul Supervisorului")

    def section(index, *parts):
        report.append(f"## {index}. {headings[index-1]}")
        report.extend(parts)

    bars = [f"{'Proiect finalizat':<20} {marked_bar(progress, result.progress_delta)}  "
            f"{fmt(progress, '%')}   {delta_label(result.progress_delta)}",
            f"{'Proiect rămas':<20} {bar(remaining)}  {fmt(remaining, '%')}",
            f"{'Codex consumat':<20} {marked_bar(used, result.usage_delta, True)}  "
            f"{fmt(used, '%')}   {delta_label(result.usage_delta)}",
            f"{'Codex disponibil':<20} {bar(available)}  {fmt(available, '%')}"]
    margin = available - remaining if available is not None and remaining is not None else None
    section(1, "```text\n" + "\n".join(bars) + "\n```",
            f"Rezervă 30% · Utilizabil {fmt(budget, ' pp')} · Disponibil minus proiect rămas "
            f"{fmt(margin, ' pp')} (comparație orientativă).")
    samples = [s for s in (older, previous, sample) if s]
    usage_rows = [(s.time.isoformat(), fmt(s.used, "%"), fmt(100 - s.used if s.used is not None else None, "%"))
                  for s in samples]
    earlier_rate = mean_rate = None
    if older and previous:
        earlier = measure(older, previous)
        if earlier.usage_delta is not None:
            earlier_rate = earlier.usage_delta * HOUR / seconds(older.time, previous.time)
            if rate is not None:
                mean_rate = (earlier.usage_delta + result.usage_delta) * HOUR / seconds(older.time, sample.time)
    rates = [("Precedent", earlier_rate), ("Actual", rate), ("Media", mean_rate)]
    scale = max((v for _, v in rates if v is not None), default=0)
    rate_rows = [(key, bar(value * 100 / scale if scale else 0, 16) if value is not None else UNKNOWN,
                  fmt(value, " pp/h")) for key, value in rates]
    section(2, table(("Citire locală", "Consumat", "Disponibil"), usage_rows),
            table(("Ritm", "Bară", "Consum"), rate_rows),
            f"Consum între citiri {exact_pp(result.usage_delta)}. Valorile întregi neschimbate pot ascunde variații.")
    comparison = reason or ("Lipsește reperul comparabil." if not previous else
                            "Grilă nouă, schimbată sau fără valori sursă." if result.progress_delta is None else
                            "Reset diferit sau consum nedeterminabil." if result.usage_delta is None else
                            "Consum zero." if result.usage_delta == 0 else "Aceeași grilă și același reset.")
    if previous and previous.reset and sample.reset and previous.reset != sample.reset:
        if previous.reset <= sample.time.astimezone(timezone.utc):
            comparison += " Reset între citiri. Recuperarea exactă este indisponibilă."
        else:
            comparison += " Ora resetului viitor s-a modificat. Nu există dovadă de reset efectuat."
    section(3, f"{interval} · {comparison}",
            table(("Indicator", "Valoare"), [
                ("Δ progres global", exact_pp(result.progress_delta)),
                ("Δ usage consumat", exact_pp(result.usage_delta)),
                ("Randament", fmt(result.efficiency, " pp/pp"))]),
            f"Grilă {grid['grid']} · {grid['criteria']} criterii · {grid['files']} fișiere · "
            f"probe la {grid['as_of'].isoformat()}." if grid else "Grilă indisponibilă.")
    rows = sorted(grid["rows"], key=lambda row: (-row[1] / row[2], row[0])) if grid else []
    def component_row(name, earned, weight):
        counts, references = grid["stages"][name]
        stages = " · ".join(f"{done}/{total}" for done, total in counts.values())
        return (name, f"{fmt(earned)}/{fmt(weight)}", f"{bar(earned * 100 / weight)} {fmt(earned * 100 / weight, '%')}",
                stages, str(references))

    section(4, table(("Componentă", "Puncte", "Progres", "Impl. · Test · Live", "Probe"),
                     [component_row(*row) for row in rows]) if rows else UNKNOWN)
    work = data.get("results", [])
    versions = data.get("versions", {})
    section(5, "\n".join("- " + label(item) for item in work) or "Rezultate noi indisponibile.",
            "Versiuni publice · " + (" · ".join(label(k) + " " + label(v) for k, v in versions.items()) or UNKNOWN))
    until = seconds(sample.time, sample.reset) if sample.reset else None
    plan = Fraction(70) * (WINDOW * 60 - until) / (WINDOW * 60) - used if until is not None else None
    suggested = max(0, budget) * HOUR / until if until else None
    reset = sample.reset.astimezone(sample.time.tzinfo).isoformat() if sample.reset else UNKNOWN
    since = WINDOW * 60 - until if until is not None else None
    cycle_rate = used * HOUR / since if since else None

    def projected(points):
        if not cycle_rate or points is None:
            return UNKNOWN
        if points <= 0:
            return "atins"
        offset = int(points * HOUR / cycle_rate)
        event = sample.time.astimezone(timezone.utc) + timedelta(seconds=offset)
        return event.astimezone(sample.time.tzinfo).isoformat(timespec="seconds")

    section(6, f"Reset {reset} · Timp rămas {fmt(until / HOUR if until else None, ' h')}.",
            f"Abatere față de plan {fmt(plan, ' pp')} · Ritm recomandat {fmt(suggested, ' pp/h')} "
            f"· {fmt(suggested * 24 if suggested is not None else None, ' pp/zi')}.",
            f"Deficit față de rezervă {fmt(max(0, -budget) if budget is not None else None, ' pp')}.",
            f"Ritm mediu de la începutul ciclului {fmt(cycle_rate, ' pp/h')}. "
            f"Proiecție condițională la acest ritm, fără reset · Rezervă {projected(budget)} · "
            f"Epuizare {projected(available)}.")
    scenarios = []
    for multiplier in range(1, 5):
        cost = remaining * multiplier if remaining is not None else None
        balance = available - cost if available is not None and cost is not None else None
        scenarios.append((str(multiplier), fmt(cost, " pp"), fmt(balance, " pp")))
    threshold = budget / remaining if budget is not None and remaining else None
    section(7, table(("Scenariu pp/pp", "Cost", "Sold"), scenarios),
            f"Prag pentru rezervă {fmt(threshold, ' pp/pp')} · Scenarii ipotetice.",
            f"{interval} · Randament {fmt(result.efficiency, ' pp/pp')}. "
            "Proiecție condițională la același randament, fără reset viitor.",
            f"Necesar {fmt(result.required, ' pp')} · Cotă la final {fmt(result.final_quota, ' pp')} "
            f"· Marjă peste 30 pp {fmt(result.reserve_margin, ' pp')} · Deficit {fmt(result.deficit, ' pp')}.")
    gaps = grid["gaps"] if grid else []
    priorities = data.get("priorities", [])
    next_hour = (sample.time.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
    next_local = next_hour.astimezone(sample.time.tzinfo).isoformat(timespec="minutes")
    feasibility = ("Finalizat" if remaining == 0 else UNKNOWN if result.final_quota is None else
                   "Deficit de cotă" if result.final_quota < 0 else
                   "Sub rezervă" if result.reserve_margin < 0 else "Fezabil la randamentul observat")
    section(8, f"Priorități · {' → '.join(label(p) for p in priorities) or UNKNOWN}",
            f"Responsabil · {label(data.get('owner', UNKNOWN))} · Fezabilitate · {feasibility}",
            f"Primul criteriu deschis · {gaps[0][0]} — {gaps[0][1]}" if gaps else
            ("Toate criteriile sunt îndeplinite." if grid else comparison),
            f"Următorul reper · {label(data.get('next', UNKNOWN))} · Raport orar estimat {next_local}")
    return "\n\n".join(report) + "\n"


def previous_records(ledger, requested, confirmation, time):
    """Inspect only the local ledger. A verified final message can confirm the last pending run."""
    rows = ledger["observations"]
    require(isinstance(rows, list), "registru invalid")
    ids = [row["id"] for row in rows]
    require(len(ids) == len(set(ids)), "interval duplicat în registru")
    if confirmation:
        fields(confirmation, ("slot", "automationId", "threadId", "turnId", "messageId", "completedAt"))
        require(rows and rows[-1]["id"] == confirmation["slot"], "confirmarea nu corespunde ultimei rulări")
        require(confirmation["automationId"] == ledger["automationId"], "automatizare diferită")
        for key in ("threadId", "turnId", "messageId"):
            label(confirmation[key])
        require(not any((row.get("deliveryEvidence") or {}).get("messageId") == confirmation["messageId"]
                        for row in rows[:-1]), "mesaj de livrare reutilizat")
        require(type(confirmation["completedAt"]) is int, "finalizare invalidă")
        record = rows[-1]
        require(stamp(record["localTime"]).timestamp() <= confirmation["completedAt"] <= time.timestamp(),
                "finalizare în afara intervalului")
        if record.get("delivery") in ("pending_unconfirmed", "prepared"):
            attempt = record.get("deliveryAttempt") or {}
            require(attempt.get("threadId") and attempt.get("automationId") == ledger["automationId"]
                    and attempt["threadId"] == confirmation["threadId"]
                    and (not attempt.get("turnId") or attempt["turnId"] == confirmation["turnId"]),
                    "identitate de livrare diferită sau necunoscută")
            record["delivery"] = "confirmed"
            record["deliveryEvidence"] = {k: v for k, v in confirmation.items() if k != "slot"}
    valid = []
    for row in reversed(rows):
        if requested and row["id"] != requested:
            continue
        evidence = row.get("deliveryEvidence") or {}
        completed = evidence.get("completedAt")
        if completed is None and evidence.get("turnCompletedUTC"):
            completed = stamp(evidence["turnCompletedUTC"]).timestamp()
        if (row.get("delivery") in DELIVERED and evidence.get("messageId")
                and evidence.get("threadId") and evidence.get("turnId")
                and evidence.get("automationId") == ledger["automationId"]
                and type(completed) in (int, float)
                and stamp(row["localTime"]).timestamp() <= completed <= time.timestamp()):
            valid.append(row)
            if len(valid) == 2:
                break
    return valid


def compact_record(slot, sample, grid, reason, previous, attempt):
    result = measure(previous, sample) if previous else Result()
    comparison = dict(gridId=grid["grid"] if grid else None, scope=sample.project, verified=sample.verified,
                      method="weighted-criteria-v1" if grid else None,
                      fingerprint=sample.rubric or None, numerator=str(sample.progress) if grid else None,
                      denominator=100 if grid else None, reason=reason)
    if grid:
        comparison["asOf"] = grid["as_of"].isoformat()
        comparison["snapshotDigest"] = grid["snapshot"]
        comparison["components"] = [[name, str(score), str(weight)] for name, score, weight in grid["rows"]]
    usage = dict(windowDurationMins=WINDOW, usedPercent=(Decimal(sample.used.numerator) /
                 Decimal(sample.used.denominator)) if sample.used is not None else None,
                 resetsAt=int(sample.reset.timestamp()) if sample.reset else None)
    return dict(id=slot, scheduledUTC=slot, localTime=sample.time.isoformat(),
                utcTime=sample.time.astimezone(timezone.utc).isoformat(),
                globalComparison=comparison, usage=usage,
                projectPercent=str(sample.progress) if grid else None,
                projectDeltaPP=str(result.progress_delta) if result.progress_delta is not None else None,
                delivery="pending_unconfirmed", deliveryEvidence=None, deliveryAttempt=attempt)


@contextmanager
def locked_ledger(path, write):
    if not write:
        yield parse_json(path.read_text(encoding="utf-8"))
        return
    import fcntl
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        original = path.read_bytes()
        ledger = parse_json(original)
        yield ledger
        # Preserve existing observations, including legacy numeric values.
        serialized = encode_json(ledger)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            temp = Path(tmp.name)
            tmp.write((serialized + "\n").encode("utf-8"))
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            require(path.read_bytes() == original, "registrul a fost modificat concurent")
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def run(args, data):
    require(isinstance(data, dict), "intrare invalidă")
    time = stamp(data["sampledAt"])
    root, path = args.root.resolve(), args.ledger.resolve()
    require(root in path.parents, "registru în afara dosarului autorizat")
    require(not args.slot or re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:00Z", args.slot), "reper invalid")
    require(not args.slot or not args.baseline, "reperul explicit este numai pentru raportul la cerere")
    if args.slot:
        label(args.automation_id)
        require(-900 <= seconds(stamp(args.slot), time) < HOUR, "eșantion în afara intervalului programat")
        attempt = data.get("deliveryAttempt")
        fields(attempt, ("automationId", "threadId", "turnId"))
        require(attempt["automationId"] == args.automation_id, "identitate de rulare diferită")
        label(attempt["threadId"])
        label(attempt["turnId"])
    require(isinstance(data.get("results", []), list) and isinstance(data.get("priorities", []), list)
            and isinstance(data.get("versions", {}), dict), "rezultate invalide")
    reason = None
    try:
        grid = evaluate(args.rubric, root)
        if "validation" in data:
            receipt = data["validation"]
            fields(receipt, ("snapshot", "fingerprint", "evidence", "checkedAt"))
            checked = stamp(receipt["checkedAt"])
            require(checked <= time.astimezone(timezone.utc), "verificare ulterioară citirii")
            require(receipt == validation(grid, checked), "grila sau dovezile s-au schimbat după verificare")
        require(grid["as_of"].astimezone(timezone.utc) <= time.astimezone(timezone.utc), "grilă ulterioară citirii")
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
        grid, reason = None, "Grila nu a putut fi verificată. " + (
            str(error) if type(error) is ValueError else "Date sau dovezi invalide.")
    try:
        used, reset = from_usage(data.get("usage"), time)
    except (ValueError, TypeError, OverflowError, OSError):
        used, reset = None, None
        reason = (reason or "") + " Fereastra Codex nu este disponibilă sau validă."
    write = bool(args.slot and not args.dry_run)
    with locked_ledger(path, write) as ledger:
        project = label(ledger["project"])
        if grid and grid["project"] != project:
            grid, reason = None, "Grila aparține altui proiect."
        require(not args.slot or ledger.get("automationId") == args.automation_id, "automatizare diferită")
        if args.slot:
            require(not any(row["id"] == args.slot for row in ledger["observations"]), "interval deja înregistrat")
            require(not ledger["observations"] or stamp(args.slot) > stamp(ledger["observations"][-1]["id"]),
                    "interval anterior ultimei observații")
            require(not ledger["observations"] or seconds(stamp(ledger["observations"][-1]["localTime"]), time) > 0,
                    "eșantion anterior ultimei observații")
        records = previous_records(ledger, args.baseline, data.get("confirmation"), time)
        previous = prior_sample(records[0], project) if records else None
        older = prior_sample(records[1], project) if len(records) > 1 else None
        if previous and seconds(previous.time, time) <= 0:
            previous, reason = None, "Reperul nu precede citirea curentă."
        if older and (not previous or seconds(older.time, previous.time) <= 0):
            older = None
        if args.baseline and not records:
            reason = "Reperul solicitat este indisponibil."
        if grid:
            for row in reversed(ledger["observations"]):
                recorded = row.get("globalComparison") or {}
                if recorded.get("fingerprint") == grid["digest"] and recorded.get("asOf"):
                    if seconds(stamp(recorded["asOf"]), grid["as_of"]) < 0:
                        grid, reason = None, "Grila este anterioară ultimei versiuni observate."
                    break
        fresh = bool(grid and (not previous or seconds(previous.time, grid["as_of"]) > 0))
        if grid and previous and not fresh:
            reason = "Grila nu are o verificare ulterioară reperului. Scorul este cel documentat la data grilei."
        sample = Observation(time, project, grid["digest"] if grid else "", reset,
                             grid["score"] if grid else None, used, verified=fresh, rounded_usage=True)
        if args.slot:
            output = hourly_summary(sample, measure(previous, sample) if previous else Result())
        else:
            output = render(grid, sample, previous, data, reason, older, records[0]["id"] if records else None)
        if write:
            record = compact_record(args.slot, sample, grid, reason, previous, attempt)
            if grid and "validation" in data:
                record["globalComparison"]["validation"] = data["validation"]
            ledger["observations"].append(record)
        return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--rubric", type=Path, required=True)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--slot", help="Scheduled UTC hour, YYYY-MM-DDTHH:00Z")
    parser.add_argument("--automation-id")
    parser.add_argument("--baseline", help="Explicit delivered observation for an on-demand report")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--check", action="store_true", help="Validate and score the rubric only")
    args = parser.parse_args()
    try:
        if args.check:
            grid = evaluate(args.rubric, args.root)
            print(json.dumps(dict(grid=grid["grid"], fingerprint=grid["digest"], snapshot=grid["snapshot"],
                                  validation=validation(grid, datetime.now(timezone.utc)),
                                  points=str(grid["score"]),
                                  total=100, components=len(grid["rows"]), criteria=grid["criteria"],
                                  files=grid["files"], gaps=len(grid["gaps"])), ensure_ascii=False))
            return
        require(args.ledger, "lipsește registrul")
        print(run(args, parse_json(sys.stdin.read())), end="")
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError) as error:
        message = str(error) if type(error) is ValueError else "date, dovezi sau registru invalid"
        sys.exit(f"Raport indisponibil: {message}")


if __name__ == "__main__":
    main()
