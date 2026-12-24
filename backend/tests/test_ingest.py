"""Upload validation, error handling, and pipeline tests."""

from __future__ import annotations

from io import BytesIO

from reportlab.pdfgen import canvas

from app.config import get_settings

from .conftest import pdf_bytes


def _simple_pdf(text: str | None) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    if text:
        pdf.drawString(72, 720, text)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _upload(client, filename: str, data: bytes):
    return client.post("/api/protocols/upload", files={"file": (filename, data, "application/pdf")})


def test_upload_valid_protocol_runs_whole_pipeline(client):
    response = _upload(client, "HT-402_v1.0.pdf", pdf_bytes("HT-402_v1.0.pdf"))
    assert response.status_code == 201
    body = response.json()
    assert body["protocol_number"] == "HT-402"
    assert body["active_version"]["version_label"] == "1.0 Original"
    counts = body["counts"]
    assert counts["rules_total"] == 26
    assert counts["eligibility"] == 10
    assert counts["visits"] == 6
    assert counts["checklist_total"] == 14
    assert counts["not_screened"] == 12
    assert counts["citation_coverage"] == 1.0
    assert body["latest_agent_run"]["summary"].startswith("All six agents approved")
    assert len(body["latest_agent_run"]["messages"]) == 6
    assert body["latest_amendment"] is None

    audit = client.get(f"/api/protocols/{body['id']}/audit?limit=100").json()["events"]
    actions = {event["action"] for event in audit}
    assert {"protocol_uploaded", "extraction_completed", "rag_indexed", "checklist_generated", "agent_run_completed", "compliance_decision"} <= actions

    # A new upload with the same synthetic number is a separate protocol.
    second = _upload(client, "HT-402_v1.0.pdf", pdf_bytes("HT-402_v1.0.pdf"))
    assert second.status_code == 201
    assert second.json()["id"] != body["id"]


def test_upload_rejects_bad_files_with_clear_errors(client):
    empty = _upload(client, "empty.pdf", b"")
    assert empty.status_code == 400
    assert "empty" in empty.json()["detail"].lower()

    wrong_ext = _upload(client, "protocol.txt", pdf_bytes("HT-301_v1.0.pdf"))
    assert wrong_ext.status_code == 400
    assert "PDF" in wrong_ext.json()["detail"]

    not_pdf = _upload(client, "fake.pdf", b"this is not a pdf at all")
    assert not_pdf.status_code == 400
    assert "not a valid PDF" in not_pdf.json()["detail"]

    damaged = _upload(client, "damaged.pdf", b"%PDF-1.4 this file is broken")
    assert damaged.status_code == 422
    assert "Could not read" in damaged.json()["detail"]

    blank = _upload(client, "blank.pdf", _simple_pdf(None))
    assert blank.status_code == 422
    assert "no readable text layer" in blank.json()["detail"]

    no_rules = _upload(client, "letter.pdf", _simple_pdf("Hello from a synthetic letter with no protocol sections."))
    assert no_rules.status_code == 422
    assert "No protocol rules were found" in no_rules.json()["detail"]


def test_upload_enforces_size_limit(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "upload_max_mb", 0)
    response = _upload(client, "HT-301_v1.0.pdf", pdf_bytes("HT-301_v1.0.pdf"))
    assert response.status_code == 413
    assert "too large" in response.json()["detail"].lower()


def test_amendment_upload_errors(client, upload_base):
    assert client.get("/api/protocols/999999/amendments").status_code == 404
    protocol = upload_base("HT-402_v1.0.pdf")
    missing = client.post(
        "/api/protocols/999999/amendments",
        files={"file": ("HT-402_v2.0_amendment.pdf", pdf_bytes("HT-402_v2.0_amendment.pdf"), "application/pdf")},
    )
    assert missing.status_code == 404
    assert "not found" in missing.json()["detail"].lower()

    bad = client.post(
        f"/api/protocols/{protocol['id']}/amendments",
        files={"file": ("bad.pdf", b"not a pdf", "application/pdf")},
    )
    assert bad.status_code == 400
    assert "not a valid PDF" in bad.json()["detail"]

    empty = client.post(
        f"/api/protocols/{protocol['id']}/amendments",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty.status_code == 400

    no_rules = client.post(
        f"/api/protocols/{protocol['id']}/amendments",
        files={"file": ("letter.pdf", _simple_pdf("A letter with no protocol rules."), "application/pdf")},
    )
    assert no_rules.status_code == 422
    assert "No protocol rules were found" in no_rules.json()["detail"]

    # The active version must not change after failed amendments.
    detail = client.get(f"/api/protocols/{protocol['id']}").json()
    assert detail["active_version"]["version_label"] == "1.0 Original"


def test_amendment_upload_success_switches_active_version(client, upload_base):
    protocol = upload_base("HT-402_v1.0.pdf")
    response = client.post(
        f"/api/protocols/{protocol['id']}/amendments",
        files={"file": ("HT-402_v2.0_amendment.pdf", pdf_bytes("HT-402_v2.0_amendment.pdf"), "application/pdf")},
    )
    assert response.status_code == 201
    body = response.json()
    amendment = body["amendment"]
    assert amendment["summary"] == "7 changes found: 2 added, 0 removed, 5 changed."
    assert amendment["from_version"]["version_label"] == "1.0 Original"
    assert amendment["to_version"]["version_label"] == "2.0 Amendment 1"
    detail = body["protocol"]
    assert detail["active_version"]["version_label"] == "2.0 Amendment 1"
    assert detail["active_version"]["version_number"] == 2
    assert detail["active_version"]["is_active"] is True
    assert detail["counts"]["not_screened"] == 12
    assert detail["counts"]["changes"] == 7
    assert detail["latest_agent_run"]["summary"].startswith("All six agents approved")
