"""Amendment change detection tests."""

from __future__ import annotations

from types import SimpleNamespace

from app.services.amendments import change_stats, detect_changes, summarize_changes


def _rule(code, kind, text, structured, page=3, subtype=None, confidence=0.95):
    return SimpleNamespace(
        code=code,
        type=kind,
        subtype=subtype,
        text=text,
        structured=structured,
        page=page,
        quote=text,
        confidence=confidence,
    )


def test_detect_changes_handles_added_removed_and_changed():
    old = [
        _rule("I1", "inclusion", "Age 18 years or older at the time of informed consent.", {"field": "age", "op": ">=", "value": 18}),
        _rule("E1", "exclusion", "History of pancreatitis within the past 12 months.", {"field": "pancreatitis_history", "op": "==", "value": True}),
        _rule("S1", "safety", "Report any serious adverse event within 24 hours.", {"rule_number": 1}, page=5),
    ]
    new = [
        _rule("I1", "inclusion", "Age 21 years or older at the time of informed consent.", {"field": "age", "op": ">=", "value": 21}),
        _rule("S1", "safety", "Report any serious adverse event within 12 hours.", {"rule_number": 1}, page=5),
        _rule("S2", "safety", "Assess inhaler technique at every scheduled visit.", {"rule_number": 2}, page=5),
    ]
    changes = detect_changes(old, new)
    by_title = {change["title"]: change for change in changes}
    assert change_stats(changes) == {"added": 1, "removed": 1, "changed": 2, "total": 4}
    assert by_title["I1 inclusion criterion changed"]["fields_changed"] == ["value"]
    assert by_title["S1 safety rule changed"]["fields_changed"] == ["wording"]
    assert by_title["E1 exclusion criterion removed"]["change_type"] == "removed"
    assert by_title["E1 exclusion criterion removed"]["new_text"] == ""
    assert by_title["S2 safety rule added"]["change_type"] == "added"
    assert by_title["S2 safety rule added"]["old_text"] == ""
    assert "4 changes found: 1 added, 1 removed, 2 changed." == summarize_changes(change_stats(changes))
    assert "No rule changes" in summarize_changes({"total": 0})


def test_detect_changes_visit_timing_and_assessments():
    old = [
        _rule(
            "V4", "visit", "Visit 4 — Week 12 (Day 84 ± 5): Vital signs; HbA1c.",
            {"visit_number": 4, "name": "Week 12", "timing": "Day 84 ± 5", "assessments": ["Vital signs", "HbA1c"], "day_start": 79, "day_end": 89},
            page=4,
        )
    ]
    new_timing = [
        _rule(
            "V4", "visit", "Visit 4 — Week 12 (Day 84 ± 7): Vital signs; HbA1c.",
            {"visit_number": 4, "name": "Week 12", "timing": "Day 84 ± 7", "assessments": ["Vital signs", "HbA1c"], "day_start": 77, "day_end": 91},
            page=4,
        )
    ]
    changes = detect_changes(old, new_timing)
    assert len(changes) == 1
    assert changes[0]["change_type"] == "changed"
    assert changes[0]["fields_changed"] == ["timing"]
    assert changes[0]["significance"] == "high"

    new_assess = [
        _rule(
            "V4", "visit", "Visit 4 — Week 12 (Day 84 ± 5): Vital signs; HbA1c; ECG.",
            {"visit_number": 4, "name": "Week 12", "timing": "Day 84 ± 5", "assessments": ["Vital signs", "HbA1c", "ECG"], "day_start": 79, "day_end": 89},
            page=4,
        )
    ]
    changes = detect_changes(old, new_assess)
    assert changes[0]["fields_changed"] == ["assessments"]


def test_ht301_amendment_detects_exact_expected_changes(client, upload_base, upload_amendment):
    protocol = upload_base("HT-301_v1.0.pdf")
    pid = protocol["id"]
    base_audit = client.get(f"/api/protocols/{pid}/audit?limit=100").json()["events"]
    assert any(event["action"] == "protocol_uploaded" for event in base_audit)

    body = upload_amendment(pid, "HT-301_v2.0_amendment.pdf")
    amendment = body["amendment"]
    assert amendment["stats"] == {"added": 2, "removed": 0, "changed": 6, "total": 8}
    changes = amendment["changes"]
    titles = {change["title"] for change in changes}
    expected_titles = {
        "EP1 primary endpoint changed",
        "I1 inclusion criterion changed",
        "I4 inclusion criterion changed",
        "I8 inclusion criterion changed",
        "E7 exclusion criterion added",
        "V4 visit changed",
        "S5 safety rule added",
        "D1 data rule changed",
    }
    assert titles == expected_titles
    by_title = {change["title"]: change for change in changes}
    assert by_title["I1 inclusion criterion changed"]["fields_changed"] == ["value"]
    assert "Age 18 years" in by_title["I1 inclusion criterion changed"]["old_text"]
    assert "Age 21 years" in by_title["I1 inclusion criterion changed"]["new_text"]
    assert by_title["I1 inclusion criterion changed"]["old_page"] == 3
    assert by_title["I1 inclusion criterion changed"]["new_page"] == 3
    assert by_title["I1 inclusion criterion changed"]["significance"] == "high"
    assert by_title["V4 visit changed"]["fields_changed"] == ["timing"]
    assert by_title["E7 exclusion criterion added"]["new_page"] == 3
    assert by_title["E7 exclusion criterion added"]["fields_changed"] == []
    assert "medullary thyroid carcinoma" in by_title["E7 exclusion criterion added"]["new_text"]
    assert by_title["EP1 primary endpoint changed"]["significance"] == "medium"
    assert "Unchanged" not in titles

    # Unchanged rules must not be listed as changes.
    old_texts = {change["old_text"] for change in changes if change["old_text"]}
    assert "Documented diagnosis of type 2 diabetes mellitus." not in old_texts
    assert "Estimated glomerular filtration rate (eGFR) of at least 50 mL/min/1.73 m2." not in old_texts

    # The amendment shows up in the protocol detail and audit trail.
    detail = client.get(f"/api/protocols/{pid}").json()
    assert detail["latest_amendment"]["id"] == amendment["id"]
    assert detail["counts"]["changes"] == 8
    audit = client.get(f"/api/protocols/{pid}/audit?limit=100").json()["events"]
    actions = {event["action"] for event in audit}
    assert {"amendment_uploaded", "amendment_diffed"} <= actions

    # Screening still flags the uncertain I8 rule on the new version.
    screened = client.post(f"/api/protocols/{pid}/screen", json={"actor": "QA Test"})
    assert screened.status_code == 200
    assert screened.json()["counts"] == {"eligible": 0, "ineligible": 11, "needs_review": 1}
