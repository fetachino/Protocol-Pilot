"""Synthetic patient screening and human review tests."""

from __future__ import annotations

from types import SimpleNamespace

from app.services.screening import _compare, evaluate_patient


def _patient(**attrs):
    return SimpleNamespace(id=1, subject_code="SYN-TEST", age=50, sex="F", summary="test", attributes=attrs)


def _rule(**kwargs):
    base = {
        "id": 1,
        "code": "I1",
        "type": "inclusion",
        "subtype": None,
        "text": "rule text",
        "structured": None,
        "page": 3,
        "quote": "rule text",
        "section": "3. ELIGIBILITY CRITERIA",
        "confidence": 0.95,
        "needs_review": False,
        "review_reason": None,
    }
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_compare_handles_all_operators_and_missing_values():
    assert _compare(21, ">=", 18) is True
    assert _compare(17, ">=", 18) is False
    assert _compare(8.0, "between", [7.0, 10.5]) is True
    assert _compare(11.0, "between", [7.0, 10.5]) is False
    assert _compare(True, "==", True) is True
    assert _compare(False, "==", True) is False
    assert _compare("Type 2 Diabetes Mellitus", "==", "type 2 diabetes mellitus") is True
    assert _compare("A", "!=", "B") is True
    assert _compare(1, ">", 0) is True
    assert _compare(1, "<", 0) is False
    assert _compare(1, "<=", 1) is True
    assert _compare(None, ">=", 1) is None
    assert _compare("abc", ">=", 1) is None
    assert _compare(1, "??", 1) is None


def test_evaluate_patient_eligible_ineligible_review_and_missing():
    rules = [
        _rule(id=1, code="I1", type="inclusion", structured={"field": "age", "op": ">=", "value": 18}),
        _rule(id=2, code="E1", text="Pregnancy", quote="Pregnancy", type="exclusion", structured={"field": "pregnant", "op": "==", "value": True}),
    ]
    eligible = evaluate_patient(_patient(age=40, pregnant=False), rules)
    assert eligible["status"] == "eligible"
    assert all(check["result"] == "pass" for check in eligible["checks"])

    ineligible = evaluate_patient(_patient(age=16, pregnant=True), rules)
    assert ineligible["status"] == "ineligible"
    assert [check["result"] for check in ineligible["checks"]] == ["fail", "fail"]
    assert "I1" in ineligible["summary"] and "E1" in ineligible["summary"]

    missing = evaluate_patient(_patient(age=40), rules)
    assert missing["status"] == "needs_review"
    assert missing["checks"][1]["result"] == "uncertain"
    assert "no usable value" in missing["checks"][1]["rationale"]

    uncertain_rule = _rule(id=3, code="I8", text="Investigator judgment", quote="Investigator judgment", structured=None, confidence=0.6, needs_review=True)
    reviewed = evaluate_patient(_patient(age=40, pregnant=False), rules + [uncertain_rule])
    assert reviewed["status"] == "needs_review"
    assert reviewed["confidence"] <= 0.6

    # A clear fail wins over an uncertain rule.
    failed = evaluate_patient(_patient(age=16, pregnant=False), rules + [uncertain_rule])
    assert failed["status"] == "ineligible"


def test_screen_patients_flags_review_and_resolves(client, upload_base, reviewer_headers):
    protocol = upload_base("HT-301_v1.0.pdf")
    pid = protocol["id"]
    before = client.get(f"/api/protocols/{pid}/reviews?status=open").json()["reviews"]
    assert len(before) == 1
    assert before[0]["kind"] == "rule"
    assert before[0]["title"] == "I8 needs human review"

    unscreened = client.get(f"/api/protocols/{pid}/patients").json()["patients"]
    assert all(row["screening"] is None for row in unscreened)

    screened = client.post(f"/api/protocols/{pid}/screen", json={"actor": "QA Test"})
    assert screened.status_code == 200
    body = screened.json()
    assert body["counts"] == {"eligible": 0, "ineligible": 11, "needs_review": 1}
    assert len(body["open_reviews"]) == 2

    rows = client.get(f"/api/protocols/{pid}/patients").json()["patients"]
    by_code = {row["patient"]["subject_code"]: row for row in rows}
    syn1 = by_code["SYN-001"]["screening"]
    assert syn1["status"] == "needs_review"
    assert syn1["summary"].startswith("Needs human review: I8")
    assert len(syn1["checks"]) == 14
    assert all("citation" in check and check["citation"]["page"] == 3 for check in syn1["checks"])
    assert all(check["citation"]["quote"] for check in syn1["checks"])
    assert by_code["SYN-002"]["screening"]["status"] == "ineligible"

    # Accept the screening review for SYN-001.
    review = next(item for item in body["open_reviews"] if item["kind"] == "screening")
    resolved = client.post(
        f"/api/reviews/{review['id']}/resolve",
        json={"decision": "accept", "reviewer": "Dr. Maya Chen", "note": "Investigator confirmed adherence is likely."},
        headers=reviewer_headers,
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["decision"] == "accept"
    assert resolved.json()["reviewer"] == "Dr. Maya Chen"
    rows = client.get(f"/api/protocols/{pid}/patients").json()["patients"]
    syn1 = next(row for row in rows if row["patient"]["subject_code"] == "SYN-001")["screening"]
    assert syn1["status"] == "eligible"
    assert syn1["confidence"] == 1.0
    assert "Human review by Dr. Maya Chen" in syn1["summary"]

    # Resolving the same item twice is rejected.
    again = client.post(
        f"/api/reviews/{review['id']}/resolve",
        json={"decision": "accept", "reviewer": "Dr. Maya Chen", "note": ""},
        headers=reviewer_headers,
    )
    assert again.status_code == 400
    assert client.post(
        "/api/reviews/999999/resolve",
        json={"decision": "accept", "reviewer": "Dr. Maya Chen"},
        headers=reviewer_headers,
    ).status_code == 404

    # Re-screening recreates the open screening review; reject it this time.
    re_screened = client.post(f"/api/protocols/{pid}/screen", json={"actor": "QA Test"})
    assert re_screened.status_code == 200
    screen_review = next(item for item in re_screened.json()["open_reviews"] if item["kind"] == "screening")
    rejected = client.post(
        f"/api/reviews/{screen_review['id']}/resolve",
        json={"decision": "reject", "reviewer": "Dr. Maya Chen", "note": "Adherence cannot be confirmed."},
        headers=reviewer_headers,
    )
    assert rejected.status_code == 200
    rows = client.get(f"/api/protocols/{pid}/patients").json()["patients"]
    syn1 = next(row for row in rows if row["patient"]["subject_code"] == "SYN-001")["screening"]
    assert syn1["status"] == "ineligible"

    # Accept the rule-level I8 review. The automatic re-screen keeps the human gate.
    reviews = client.get(f"/api/protocols/{pid}/reviews?status=open").json()["reviews"]
    rule_review = next(item for item in reviews if item["kind"] == "rule")
    rule_done = client.post(
        f"/api/reviews/{rule_review['id']}/resolve",
        json={"decision": "accept", "reviewer": "Dr. Maya Chen", "note": "The rule wording is correct."},
        headers=reviewer_headers,
    )
    assert rule_done.status_code == 200
    detail = client.get(f"/api/protocols/{pid}").json()
    i8 = next(rule for rule in detail["rules"] if rule["code"] == "I8")
    assert i8["needs_review"] is False
    assert i8["confidence"] >= 0.8
    open_reviews = client.get(f"/api/protocols/{pid}/reviews?status=open").json()["reviews"]
    assert len(open_reviews) == 1
    assert open_reviews[0]["kind"] == "screening"

    audit = client.get(f"/api/protocols/{pid}/audit?limit=100").json()["events"]
    resolved_events = [event for event in audit if event["action"] == "review_resolved"]
    assert len(resolved_events) >= 3
    assert any(event["actor"] == "Dr. Maya Chen" for event in resolved_events)
    assert any(event["action"] == "screening_run" for event in audit)


def test_reject_rule_review_keeps_rule_flagged(client, upload_base, reviewer_headers):
    protocol = upload_base("HT-301_v1.0.pdf")
    pid = protocol["id"]
    rule_review = client.get(f"/api/protocols/{pid}/reviews?status=open").json()["reviews"][0]
    response = client.post(
        f"/api/reviews/{rule_review['id']}/resolve",
        json={"decision": "reject", "reviewer": "Dr. Maya Chen", "note": "Needs a clearer machine check."},
        headers=reviewer_headers,
    )
    assert response.status_code == 200
    assert response.json()["decision"] == "reject"
    detail = client.get(f"/api/protocols/{pid}").json()
    i8 = next(rule for rule in detail["rules"] if rule["code"] == "I8")
    assert i8["needs_review"] is True
    assert "Reviewer rejected extraction" in i8["review_reason"]


def test_screen_clean_protocol_and_unknown_patient_filter(client, upload_base):
    protocol = upload_base("HT-402_v1.0.pdf")
    pid = protocol["id"]
    response = client.post(f"/api/protocols/{pid}/screen", json={"actor": "QA Test"})
    assert response.status_code == 200
    assert response.json()["counts"] == {"eligible": 2, "ineligible": 10, "needs_review": 0}
    assert response.json()["open_reviews"] == []

    none = client.post(f"/api/protocols/{pid}/screen", json={"patient_ids": [999999], "actor": "QA Test"})
    assert none.status_code == 404

    listed = client.get(f"/api/protocols/{pid}/reviews?status=all").json()["reviews"]
    assert listed == []
    resolved = client.get(f"/api/protocols/{pid}/reviews?status=resolved").json()["reviews"]
    assert resolved == []
