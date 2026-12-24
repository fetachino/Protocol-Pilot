"""Compare two protocol versions and explain every rule change."""

from __future__ import annotations

from difflib import SequenceMatcher

from ..citations import normalize_for_match

TYPE_ORDER = ["endpoint", "inclusion", "exclusion", "visit", "safety", "data"]
TYPE_LABEL = {
    "endpoint": "endpoint",
    "inclusion": "inclusion criterion",
    "exclusion": "exclusion criterion",
    "visit": "visit",
    "safety": "safety rule",
    "data": "data rule",
}


def _attr(rule, key, default=None):
    if isinstance(rule, dict):
        return rule.get(key, default)
    return getattr(rule, key, default)


def rule_text_key(rule) -> str:
    return normalize_for_match(_attr(rule, "text", "") or "")


def _fields_changed(kind: str, old, new) -> list[str]:
    if kind in ("safety", "data", "endpoint"):
        old_sub = _attr(old, "subtype")
        new_sub = _attr(new, "subtype")
        if kind == "endpoint" and old_sub != new_sub:
            return ["category"]
        return ["wording"]
    old_s = _attr(old, "structured") or {}
    new_s = _attr(new, "structured") or {}
    if kind == "visit":
        changed = []
        if old_s.get("visit_number") != new_s.get("visit_number"):
            changed.append("number")
        if old_s.get("name") != new_s.get("name"):
            changed.append("name")
        if old_s.get("timing") != new_s.get("timing"):
            changed.append("timing")
        if old_s.get("assessments") != new_s.get("assessments"):
            changed.append("assessments")
        return changed or ["wording"]
    if old_s and new_s:
        changed = [key for key in ("field", "op", "value", "unit") if old_s.get(key) != new_s.get(key)]
        if changed:
            return changed
    return ["wording"]


def _significance(kind: str) -> str:
    return "high" if kind in ("inclusion", "exclusion", "visit", "safety") else "medium"


def _title(rule, kind: str, change_type: str, use_old: bool = False) -> str:
    subtype = _attr(rule, "subtype")
    code = _attr(rule, "code", "")
    label = TYPE_LABEL.get(kind, kind)
    if kind == "endpoint" and subtype:
        label = f"{subtype} endpoint"
    return f"{code} {label} {change_type}".strip()


def _make_change(change_type: str, kind: str, title: str, old, new) -> dict:
    old_conf = float(_attr(old, "confidence", 0.9) or 0.9) if old is not None else 0.0
    new_conf = float(_attr(new, "confidence", 0.9) or 0.9) if new is not None else 0.0
    if change_type == "changed":
        confidence = round((old_conf + new_conf) / 2, 2)
    elif change_type == "added":
        confidence = round(new_conf, 2)
    else:
        confidence = round(old_conf, 2)
    return {
        "change_type": change_type,
        "rule_type": kind,
        "title": title,
        "old_text": _attr(old, "text", "") if old is not None else "",
        "new_text": _attr(new, "text", "") if new is not None else "",
        "old_page": _attr(old, "page") if old is not None else None,
        "new_page": _attr(new, "page") if new is not None else None,
        "old_quote": _attr(old, "quote", "") if old is not None else "",
        "new_quote": _attr(new, "quote", "") if new is not None else "",
        "fields_changed": _fields_changed(kind, old, new) if change_type == "changed" else [],
        "significance": _significance(kind),
        "confidence": confidence,
    }


def _match_score(new, old) -> float:
    kind = _attr(new, "type", "")
    new_text, old_text = rule_text_key(new), rule_text_key(old)
    score = SequenceMatcher(None, new_text, old_text).ratio()
    new_s = _attr(new, "structured") or {}
    old_s = _attr(old, "structured") or {}
    if kind in ("inclusion", "exclusion"):
        if new_s.get("field") and new_s.get("field") == old_s.get("field"):
            score += 0.35
    elif kind == "visit":
        if new_s.get("name") and new_s.get("name") == old_s.get("name"):
            score += 0.45
        elif new_s.get("visit_number") == old_s.get("visit_number"):
            score += 0.25
    elif kind == "endpoint":
        if _attr(new, "subtype") and _attr(new, "subtype") == _attr(old, "subtype"):
            score += 0.30
    elif kind in ("safety", "data"):
        if new_s.get("rule_number") == old_s.get("rule_number"):
            score += 0.15
    if _attr(new, "code") == _attr(old, "code"):
        score += 0.10
    return score


def detect_changes(old_rules: list, new_rules: list) -> list[dict]:
    """Return added, removed, and changed rules between two versions."""
    changes: list[dict] = []
    for kind in TYPE_ORDER:
        old_group = [rule for rule in old_rules if _attr(rule, "type") == kind]
        new_group = [rule for rule in new_rules if _attr(rule, "type") == kind]

        # First pass: exact text matches are unchanged or only structured data changed.
        old_left = list(old_group)
        new_left = []
        for new_rule in new_group:
            key = rule_text_key(new_rule)
            match = next((old for old in old_left if rule_text_key(old) == key), None)
            if match is None:
                new_left.append(new_rule)
                continue
            old_left.remove(match)
            old_s, new_s = _attr(match, "structured"), _attr(new_rule, "structured")
            if old_s != new_s:
                changes.append(_make_change("changed", kind, _title(new_rule, kind, "changed"), match, new_rule))

        # Second pass: pair look-alike rules so wording and threshold edits show as changes.
        paired_old: set[int] = set()
        added: list = []
        for new_rule in new_left:
            best_old = None
            best_score = 0.0
            for old_rule in old_left:
                if id(old_rule) in paired_old:
                    continue
                score = _match_score(new_rule, old_rule)
                if score > best_score:
                    best_old, best_score = old_rule, score
            if best_old is not None and best_score >= 0.58:
                paired_old.add(id(best_old))
                changes.append(_make_change("changed", kind, _title(new_rule, kind, "changed"), best_old, new_rule))
            else:
                added.append(new_rule)

        for old_rule in old_left:
            if id(old_rule) not in paired_old:
                changes.append(_make_change("removed", kind, _title(old_rule, kind, "removed", use_old=True), old_rule, None))
        for new_rule in added:
            changes.append(_make_change("added", kind, _title(new_rule, kind, "added"), None, new_rule))

    # Read in protocol order: endpoints, eligibility, visits, safety, data.
    order = {kind: index for index, kind in enumerate(TYPE_ORDER)}
    changes.sort(key=lambda item: (order.get(item["rule_type"], 9), str(item["new_page"] or item["old_page"] or ""), item["title"]))
    return changes


def change_stats(changes: list[dict]) -> dict:
    return {
        "added": sum(1 for change in changes if change["change_type"] == "added"),
        "removed": sum(1 for change in changes if change["change_type"] == "removed"),
        "changed": sum(1 for change in changes if change["change_type"] == "changed"),
        "total": len(changes),
    }


def summarize_changes(stats: dict) -> str:
    if stats["total"] == 0:
        return "No rule changes were found in this amendment."
    return f"{stats['total']} changes found: {stats['added']} added, {stats['removed']} removed, {stats['changed']} changed."
