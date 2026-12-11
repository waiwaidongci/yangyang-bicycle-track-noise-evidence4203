"""Use structured domain evidence and preserve exact quoted provenance."""
from . import releases


def common_record(raw, required):
    releases.fields(raw, ("heading", "quotation", *required))
    return {"heading": releases.text(raw["heading"], 150), "quotation": releases.text(raw["quotation"], 1800)}


def common_query(raw, required):
    releases.fields(raw, ("words", *required))
    value = raw["words"]
    if not isinstance(value, str) or len(value) > 160:
        raise ValueError("words must be a string up to 160 characters")
    return {"words": releases.text(value, 160) if value.strip() else ""}


def choice(raw, choices):
    if raw not in choices:
        raise ValueError("Unknown value. Expected one of " + ", ".join(choices))
    return raw


def keys(raw, parser=releases.key, minimum=1, maximum=20):
    if not isinstance(raw, list) or not minimum <= len(raw) <= maximum:
        raise ValueError(f"Use between {minimum} and {maximum} list entries")
    normalized = [parser(item) for item in raw]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Duplicate list entry")
    return sorted(normalized)


def interval(raw, low=0, high=3600):
    if not isinstance(raw, list) or len(raw) != 2:
        raise ValueError("Use a two-endpoint interval")
    left = releases.integer(raw[0], low, high - 1)
    return [left, releases.integer(raw[1], left + 1, high)]


def result(status, issuable, **details):
    return {"state": status, "issuable": issuable} | details


def unverified():
    return result("evidence_unavailable", False), []


def compile_answer(query, ranked, reader, channel, hidden, clock):
    decision, citations = decide(query, ranked, reader, channel, hidden, clock)
    eligible = {row["document"]: row for _, row in ranked}
    distinct = {row["document"]: row for row in citations}
    if any(eligible.get(name) != row for name, row in distinct.items()):
        raise RuntimeError("Citation must come from the visible evidence set")
    if len(distinct) > 64:
        return result("refinement_required", False), []
    if decision["issuable"] and not distinct:
        raise RuntimeError("An issuable decision requires at least one citation")
    return decision, list(distinct.values())


def union_spans(spans):
    """Coalesce ordered, half-open intervals for observed coverage and gap checks."""
    merged = []
    for left, right in sorted(spans):
        if merged and left <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], right)
        else:
            merged.append([left, right])
    return merged


def span_length(spans):
    return sum(right - left for left, right in spans)


def intersection(first, second):
    left, right = max(first[0], second[0]), min(first[1], second[1])
    return [left, right] if left < right else None


def diagnosis(metric, expected, observed, checks):
    return {"metric": metric, "expected": expected, "observed": observed,
            "failed": [name for name, valid in checks if not valid],
            "violation_count": sum(not valid for _, valid in checks)}

import math

CHANNELS = ("study-desk", "public-commentary")
KINDS = ("campaign-plan", "sound-sample")
CLASSES = ("training", "meet", "maintenance")


def validate(raw):
    base = common_record(raw, ("track", "study", "grid", "classification", "campaign", "kind", "details"))
    kind, detail = choice(raw["kind"], KINDS), raw["details"]
    if kind == "sound-sample":
        releases.fields(detail, ("window", "db_a10", "instrument"))
        values = {"window": interval(detail["window"], 0, 3600), "db_a10": releases.integer(detail["db_a10"], 100, 1300),
                  "instrument": releases.key(detail["instrument"])}
    else:
        releases.fields(detail, ("window", "required_seconds", "max_db_a10", "instruments"))
        window = interval(detail["window"], 0, 3600)
        values = {"window": window, "required_seconds": releases.integer(detail["required_seconds"], 1, window[1]-window[0]),
                  "max_db_a10": releases.integer(detail["max_db_a10"], 100, 1300), "instruments": keys(detail["instruments"])}
    return base | {name: releases.key(raw[name]) for name in ("track", "study", "grid")} | {
        "kind": kind, "classification": choice(raw["classification"], CLASSES),
        "campaign": releases.integer(raw["campaign"], 1, 999), "details": values}


def query(raw):
    base = common_query(raw, ("track", "study", "grid", "classification"))
    return base | {name: releases.key(raw[name]) for name in ("track", "study", "grid")} | {
        "classification": choice(raw["classification"], CLASSES)}


def search_fields(record):
    return [(record["track"], 4), (record["study"], 6), (record["grid"], 7),
            (record["classification"], 5), (str(record["campaign"]), 3), (record["details"].get("instrument", ""), 2)]


def relevance(question, row, clock):
    if any(question[key] != row[key] for key in ("track", "study", "grid", "classification")):
        return None
    return row["campaign"]


def narrow(scored):
    if not scored:
        return []
    latest = max(weight for weight, _ in scored)
    return [(weight, row) for weight, row in scored if weight == latest]


def _series(plan, samples):
    clipped, wrong, power = [], [], []
    for row in samples:
        detail = row["payload"]["details"]
        span = intersection(detail["window"], plan["window"])
        if span is None:
            continue
        if detail["instrument"] not in plan["instruments"]:
            wrong.append(row["document"])
            continue
        clipped.append(span)
        power.append((span[1]-span[0]) * 10**(detail["db_a10"]/100))
    summed = span_length(clipped)
    coverage = span_length(union_spans(clipped))
    double = summed - coverage
    exact = None if not summed or double else 100 * math.log10(math.fsum(power)/summed)
    level = round(exact, 3) if exact is not None else None
    return diagnosis("campaign-leq-coverage", {"required_seconds": plan["required_seconds"], "max_db_a10": plan["max_db_a10"]},
        {"covered_seconds": coverage, "duplicate_seconds": double, "unlisted_instrument_documents": sorted(wrong), "leq_db_a10": level}, [
            ("usable_coverage", coverage >= plan["required_seconds"]), ("disjoint_measurements", not double),
            ("campaign_instruments", not wrong), ("energy_ceiling", exact is not None and exact <= plan["max_db_a10"] + 1e-9),
        ])


def decide(question, ranked, reader, channel, hidden, clock):
    if channel not in CHANNELS or hidden or not ranked:
        return unverified()
    campaign = ranked[0][0]
    plans = [row for _, row in ranked if row["payload"]["kind"] == "campaign-plan"]
    measurements = [row for _, row in ranked if row["payload"]["kind"] == "sound-sample"]
    if len(plans) != 1:
        return result("campaign_reference_missing", False, campaign=campaign), plans
    report = _series(plans[0]["payload"]["details"], measurements)
    sources = plans + measurements
    if report["failed"]:
        return result("noise_study_reconciliation_hold", False, campaign=campaign, diagnostic=report), sources
    return result("track_noise_citation_ready", True, campaign=campaign, grid=question["grid"],
                  classification=question["classification"], diagnostic=report), sources
