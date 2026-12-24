"""Unit tests for citations, structured parsing, and PDF extraction."""

from __future__ import annotations

import json
from pathlib import Path

from pypdf import PdfReader

from app.citations import citation_is_valid, normalize_for_match, normalize_page_text, quote_in_page
from app.config import get_settings
from app.services.extractor import extract_protocol, parse_structured, parse_timing

DATA_DIR = get_settings().data_path


def _pages(filename: str) -> list[str]:
    reader = PdfReader(str(DATA_DIR / "protocols" / filename))
    return [(page.extract_text() or "") for page in reader.pages]


def test_citation_helpers_accept_dash_and_plus_minus_variants():
    pages = ["Visit 3 — Week 4 (Day 28 ± 3): Vital signs; HbA1c."]
    citation = {"page": 1, "quote": "Visit 3 - Week 4 (Day 28 +/- 3): Vital signs; HbA1c."}
    assert quote_in_page(pages[0], citation["quote"])
    assert citation_is_valid(citation, pages)
    assert not citation_is_valid({"page": 2, "quote": "Vital signs"}, pages)
    assert not citation_is_valid({"page": 1, "quote": "not on this page"}, pages)
    assert not citation_is_valid({"page": 1, "quote": ""}, pages)


def test_normalizers_make_equivalent_text():
    assert normalize_for_match("Age 18 years or older.") == normalize_for_match("Age 18 years or older")
    assert normalize_for_match("Day 28 ± 3") == normalize_for_match("Day 28 +/- 3")
    assert "—" not in normalize_page_text("Visit 4 — Week 12")


def test_parse_timing_windows():
    assert parse_timing("Day -14 to -7") == (-14, -7)
    assert parse_timing("Day 28 ± 3") == (25, 31)
    assert parse_timing("Day 28 +/- 3") == (25, 31)
    assert parse_timing("Day 1") == (1, 1)
    assert parse_timing("Before randomization") == (None, None)


def test_parse_structured_common_rules():
    age = parse_structured("Age 21 years or older at the time of informed consent.")
    assert (age["field"], age["op"], age["value"]) == ("age", ">=", 21)

    hba1c = parse_structured("HbA1c between 7.0% and 10.5% at screening.")
    assert hba1c["op"] == "between" and hba1c["value"] == [7.0, 10.5]

    hba1c_high = parse_structured("HbA1c greater than 10.5% at screening.")
    assert (hba1c_high["op"], hba1c_high["value"]) == (">", 10.5)

    egfr = parse_structured("Severe renal impairment (eGFR less than 30 mL/min/1.73 m2).")
    assert (egfr["field"], egfr["op"], egfr["value"]) == ("egfr", "<", 30)

    bmi = parse_structured("Body mass index (BMI) of at least 27.0 kg/m2.")
    assert (bmi["field"], bmi["op"], bmi["value"]) == ("bmi", ">=", 27.0)

    lvef = parse_structured("Left ventricular ejection fraction (LVEF) of at most 40%.")
    assert (lvef["field"], lvef["op"], lvef["value"]) == ("lvef", "<=", 40)

    fev1 = parse_structured("Post-bronchodilator FEV1 percent predicted between 30% and 70% at screening.")
    assert fev1["field"] == "fev1_percent" and fev1["op"] == "between"

    ecog = parse_structured("Eastern Cooperative Oncology Group (ECOG) performance status score of 1 or less.")
    assert (ecog["field"], ecog["op"], ecog["value"]) == ("ecog", "<=", 1)

    pack = parse_structured("Smoking history of at least 10 pack-years.")
    assert (pack["field"], pack["op"], pack["value"]) == ("pack_years", ">=", 10)

    diagnosis = parse_structured("Documented diagnosis of type 2 diabetes mellitus.")
    assert (diagnosis["field"], diagnosis["op"], diagnosis["value"]) == ("diagnosis", "==", "type 2 diabetes mellitus")

    pregnant = parse_structured("Pregnancy, breastfeeding, or planned pregnancy during the study period.")
    assert (pregnant["field"], pregnant["op"], pregnant["value"]) == ("pregnant", "==", True)

    diabetes_type = parse_structured("Known history of type 1 diabetes.")
    assert (diabetes_type["field"], diabetes_type["op"], diabetes_type["value"]) == ("diabetes_type", "==", "type 1 diabetes")

    pancreatitis = parse_structured("History of pancreatitis within the past 12 months.")
    assert pancreatitis["field"] == "pancreatitis_history" and pancreatitis["value"] is True

    alpha = parse_structured("Known alpha-1 antitrypsin deficiency.")
    assert alpha["field"] == "alpha1_deficiency"

    assert parse_structured("Investigator believes the participant is likely to adhere to the study schedule.") is None


def test_extract_protocol_matches_base_labels_for_all_four_protocols():
    for number in ("HT-301", "HT-402", "HT-501", "HT-601"):
        filename = f"{number}_v1.0.pdf"
        label = json.loads((DATA_DIR / "labels" / filename.replace(".pdf", ".json")).read_text(encoding="utf-8"))
        pages = _pages(filename)
        result = extract_protocol(pages)
        assert result.meta["protocol_number"] == number
        assert result.meta["version_kind"] == "base"
        assert len(result.rules) == len(label["rules"])
        assert result.meta["title"] == label["title"]

        found = {normalize_for_match(rule.text): rule for rule in result.rules}
        for gold in label["rules"]:
            rule = found[normalize_for_match(gold["text"])]
            assert rule.type == gold["type"]
            assert rule.page == gold["page"]
            assert citation_is_valid({"page": rule.page, "quote": rule.quote}, pages)
            if gold["type"] in ("inclusion", "exclusion"):
                expected = gold["structured"]
                if expected is None:
                    assert rule.structured is None
                    assert rule.needs_review is True
                    assert rule.confidence < 0.75
                else:
                    assert rule.structured["field"] == expected["field"]
                    assert rule.structured["op"] == expected["op"]
                    assert rule.structured["value"] == expected["value"]
            if gold["type"] == "visit":
                for key in ("visit_number", "name", "timing", "assessments", "day_start", "day_end"):
                    assert rule.structured[key] == gold["structured"][key]


def test_extract_protocol_reads_amendment_changes():
    pages = _pages("HT-301_v2.0_amendment.pdf")
    result = extract_protocol(pages)
    assert result.meta["version_kind"] == "amendment"
    by_code = {rule.code: rule for rule in result.rules}
    assert by_code["I1"].structured["value"] == 21
    assert by_code["I4"].structured["value"] == 50
    assert by_code["I8"].structured is None
    assert "E7" in by_code and by_code["E7"].structured["field"] == "medullary_thyroid_cancer"
    assert by_code["V4"].structured["day_end"] == 91
    assert by_code["S5"].type == "safety"


def test_extractor_handles_other_heading_and_marker_styles():
    pages = [
        "Protocol Number: HT-999\nTitle: Alternate layout protocol\nVersion: 1.0 Original\n",
        "Section 2: Study Objectives and Endpoints\n"
        "Primary endpoint — Change in weight at Week 12.\n"
        "Secondary objective: Proportion with response.\n",
        "Section 3: Eligibility Criteria\n"
        "Inclusion criterion 1: Age 21 years or older.\n"
        "Exclusion criterion 1: History of pancreatitis within the past 12 months.\n",
        "4. SCHEDULE OF ASSESSMENTS\n"
        "Visit 1 - Screening (Day -14 to -7): Vital signs;\n"
        "HbA1c.\n",
        "5. SAFETY AND DATA RULES\n"
        "Safety Rule #1 - Report serious events.\n"
        "Data Rule 1 — Store records for 15 years.\n",
    ]
    result = extract_protocol(pages)
    by_code = {rule.code: rule for rule in result.rules}
    assert by_code["EP1"].text == "Change in weight at Week 12."
    assert by_code["EP2"].subtype == "secondary"
    assert by_code["I1"].structured["field"] == "age"
    assert by_code["E1"].structured["field"] == "pancreatitis_history"
    assert by_code["V1"].structured["assessments"] == ["Vital signs", "HbA1c"]
    assert by_code["S1"].text == "Report serious events."
    assert by_code["D1"].text == "Store records for 15 years."
    for rule in result.rules:
        assert citation_is_valid({"page": rule.page, "quote": rule.quote}, pages)


def test_extractor_ignores_pages_without_headings():
    result = extract_protocol(["Some random text without protocol sections."])
    assert result.rules == []
    assert result.meta["protocol_number"] == "UNKNOWN"
