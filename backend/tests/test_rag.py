"""RAG retrieval and cited answer tests."""

from __future__ import annotations

from app.services.rag import chunk_pages, cosine, embed_text


def test_embeddings_and_cosine_are_stable():
    first = embed_text("HbA1c between 7.0% and 10.5% at screening.")
    second = embed_text("HbA1c between 7.0% and 10.5% at screening.")
    other = embed_text("Report any serious adverse event within 24 hours.")
    assert len(first) == 384
    assert first == second
    assert abs(cosine(first, second) - 1.0) < 1e-6
    assert cosine(first, other) < 0.6
    assert cosine([], []) == 0.0
    assert cosine([0.0, 0.0], [1.0, 0.0]) == 0.0


def test_chunk_pages_skips_blank_pages():
    chunks = chunk_pages(["", "   ", "Age 18 years or older at the time of informed consent.\nHbA1c between 7.0% and 10.5% at screening."])
    assert len(chunks) >= 1
    assert chunks[0]["page"] == 3
    assert all(len(chunk["text"]) >= 20 for chunk in chunks)


def test_ask_returns_cited_answers(client, upload_base):
    protocol = upload_base("HT-301_v1.0.pdf")
    pid = protocol["id"]

    hba1c = client.post(f"/api/protocols/{pid}/ask", json={"question": "What is the HbA1c range?"})
    assert hba1c.status_code == 200
    body = hba1c.json()
    assert body["found"] is True
    assert body["citations"][0]["page"] == 3
    assert "between 7.0% and 10.5%" in body["citations"][0]["quote"]
    assert "Page 3" in body["answer"]
    assert body["confidence"] >= 0.5
    assert body["latency_ms"] >= 0

    visit = client.post(f"/api/protocols/{pid}/ask", json={"question": "When is Visit 4?"}).json()
    assert visit["found"] is True
    assert visit["citations"][0]["page"] == 4
    assert visit["citations"][0]["quote"].startswith("Visit 4 —")

    egfr = client.post(f"/api/protocols/{pid}/ask", json={"question": "What should sites do if eGFR falls below 30?"}).json()
    assert egfr["found"] is True
    assert egfr["citations"][0]["page"] == 5
    assert "Discontinue study drug" in egfr["citations"][0]["quote"]

    age = client.post(f"/api/protocols/{pid}/ask", json={"question": "What is the age limit?"}).json()
    assert age["found"] is True
    assert age["citations"][0]["page"] == 3
    assert "Age 18 years or older" in age["citations"][0]["quote"]

    serious = client.post(f"/api/protocols/{pid}/ask", json={"question": "Who reports serious adverse events?"}).json()
    assert serious["found"] is True
    assert serious["citations"][0]["page"] == 5

    miss = client.post(f"/api/protocols/{pid}/ask", json={"question": "Who should sites call for cash reimbursement?"}).json()
    assert miss["found"] is False
    assert miss["citations"] == []
    assert "could not find a clear answer" in miss["answer"].lower()

    audit = client.get(f"/api/protocols/{pid}/audit?limit=100").json()["events"]
    actions = {event["action"] for event in audit}
    assert "answer_served" in actions
    assert "answer_not_found" in actions
    served = next(event for event in audit if event["action"] == "answer_served")
    assert served["citations"] and served["citations"][0]["quote"]


def test_ask_validation_and_missing_protocol(client):
    assert client.post("/api/protocols/999999/ask", json={"question": "What is the age limit?"}).status_code == 404
    protocols = client.get("/api/protocols").json()["protocols"]
    assert client.post(f"/api/protocols/{protocols[0]['id']}/ask", json={"question": "a"}).status_code == 422
    assert client.post(f"/api/protocols/{protocols[0]['id']}/ask", json={"question": "What is the age limit?", "top_k": 0}).status_code == 422
