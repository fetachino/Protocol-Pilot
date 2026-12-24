"""API contract tests for read endpoints."""

from __future__ import annotations


def test_root_health_and_docs(client):
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["status"] == "ok"
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["app"] == "ProtocolPilot API"
    assert body["llm_provider"] == "offline"
    assert body["database"] in ("sqlite", "postgresql")
    assert client.get("/openapi.json").status_code == 200


def test_dashboard_shape_and_agents(client):
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert data["stats"]["protocols"] >= 4
    assert data["stats"]["patients"] == 12
    assert data["stats"]["rules"] >= 116
    assert len(data["agents"]) == 6
    assert len(data["latest_messages"]) >= 6
    assert data["latest_run"]["summary"]
    assert data["video_url"] == "demo/protocolpilot-demo.mp4"


def test_protocol_list_detail_and_rules(client):
    listed = client.get("/api/protocols")
    assert listed.status_code == 200
    protocols = listed.json()["protocols"]
    assert len(protocols) >= 4
    seeded = next(item for item in protocols if item["protocol_number"] == "HT-301" and item["version_label"] == "2.0 Amendment 1")
    assert seeded["counts"]["citation_coverage"] == 1.0

    detail = client.get(f"/api/protocols/{seeded['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["protocol_number"] == "HT-301"
    assert len(body["rules"]) == 32
    assert len(body["checklist"]) == 15
    assert len(body["patients"]) == 12
    assert body["latest_amendment"]["stats"]["total"] == 8
    assert {message["kind"] for message in body["latest_agent_run"]["messages"]} >= {"disagreement", "fix", "approval"}

    visits = client.get(f"/api/protocols/{seeded['id']}/rules?type=visit")
    assert visits.status_code == 200
    assert len(visits.json()["rules"]) == 6
    assert all(rule["type"] == "visit" for rule in visits.json()["rules"])

    bad = client.get(f"/api/protocols/{seeded['id']}/rules?type=unknown")
    assert bad.status_code == 400
    missing = client.get("/api/protocols/999999")
    assert missing.status_code == 404


def test_checklist_patients_reviews_and_amendments_for_seeded_protocol(client):
    protocols = client.get("/api/protocols").json()["protocols"]
    seeded = next(item for item in protocols if item["protocol_number"] == "HT-301" and item["version_label"] == "2.0 Amendment 1")
    pid = seeded["id"]

    checklist = client.get(f"/api/protocols/{pid}/checklist")
    assert checklist.status_code == 200
    assert len(checklist.json()["items"]) == 15

    patients = client.get(f"/api/protocols/{pid}/patients")
    assert patients.status_code == 200
    rows = patients.json()["patients"]
    assert len(rows) == 12
    assert all(row["patient"]["subject_code"].startswith("SYN-") for row in rows)

    reviews = client.get(f"/api/protocols/{pid}/reviews?status=open")
    assert reviews.status_code == 200
    assert len(reviews.json()["reviews"]) == 2
    kinds = {review["kind"] for review in reviews.json()["reviews"]}
    assert kinds == {"rule", "screening"}

    amendments = client.get(f"/api/protocols/{pid}/amendments")
    assert amendments.status_code == 200
    latest = amendments.json()["amendments"][0]
    assert latest["stats"] == {"added": 2, "removed": 0, "changed": 6, "total": 8}
    one = client.get(f"/api/amendments/{latest['id']}")
    assert one.status_code == 200
    assert len(one.json()["changes"]) == 8
    assert client.get("/api/amendments/999999").status_code == 404


def test_agents_roster_and_history(client):
    roster = client.get("/api/agents")
    assert roster.status_code == 200
    data = roster.json()
    assert [agent["short_name"] for agent in data["agents"]] == ["PM", "AR", "BE", "FE", "QA", "CA"]
    assert data["latest_run"]["id"] > 0
    protocols = client.get("/api/protocols").json()["protocols"]
    runs = client.get(f"/api/protocols/{protocols[0]['id']}/agents")
    assert runs.status_code == 200
    assert len(runs.json()["runs"]) >= 1
    assert client.get("/api/protocols/999999/agents").status_code == 404


def test_audit_metrics_and_evaluation_endpoints(client):
    protocols = client.get("/api/protocols").json()["protocols"]
    seeded = next(item for item in protocols if item["protocol_number"] == "HT-301" and item["version_label"] == "2.0 Amendment 1")
    audit = client.get(f"/api/protocols/{seeded['id']}/audit?limit=20")
    assert audit.status_code == 200
    events = audit.json()["events"]
    assert 1 <= len(events) <= 20
    actions = {event["action"] for event in events}
    assert "agent_run_completed" in actions or "compliance_decision" in actions
    assert client.get(f"/api/protocols/{seeded['id']}/audit?limit=0").status_code == 422

    export = client.get(f"/api/protocols/{seeded['id']}/audit/export")
    assert export.status_code == 200
    assert export.json()["protocol_number"] == "HT-301"
    assert len(export.json()["events"]) >= len(events)

    metrics = client.get("/api/metrics")
    assert metrics.status_code == 200
    body = metrics.json()
    assert body["documents_processed"] >= 8
    assert body["citation_coverage"] == 1.0
    assert body["cost_per_document_usd"] == 0.0
    assert body["median_pipeline_latency_ms"] >= 0

    evaluation = client.get("/api/evaluation")
    assert evaluation.status_code == 200
    assert "available" in evaluation.json() or "eligibility" in evaluation.json()

    prom = client.get("/metrics")
    assert prom.status_code == 200
    assert "protocolpilot_requests_total" in prom.text
    assert "protocolpilot_request_latency_ms" in prom.text
