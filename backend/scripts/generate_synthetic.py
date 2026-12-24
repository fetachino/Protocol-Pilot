"""Create the labeled synthetic protocol dataset.

Run from the backend folder:

    python scripts/generate_synthetic.py

Outputs:
  data/protocols/*.pdf      Synthetic protocol PDFs (base and amendment)
  data/labels/*.json        Ground truth labels for evaluation
  data/patients.json        Synthetic patient records
  data/manifest.json        Ordered list of documents and amendments

Everything here is synthetic. No real patient or trial data is used.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
PROTOCOL_DIR = DATA_DIR / "protocols"
LABEL_DIR = DATA_DIR / "labels"

INK = HexColor("#17231D")
MOSS = HexColor("#315C45")
CLAY = HexColor("#C45335")
MUTED = HexColor("#5E6B66")

SECTION_PAGES = {"endpoints": 2, "eligibility": 3, "visits": 4, "safety": 5, "data": 6}
TYPE_LABELS = {
    "endpoint": "Endpoint",
    "inclusion": "Inclusion criterion",
    "exclusion": "Exclusion criterion",
    "visit": "Visit",
    "safety": "Safety rule",
    "data": "Data rule",
}


# ---------------------------------------------------------------------------
# Small helpers for structured rules
# ---------------------------------------------------------------------------

def ge(field: str, value, unit: str | None = None) -> dict:
    return {"field": field, "op": ">=", "value": value, "unit": unit}


def le(field: str, value, unit: str | None = None) -> dict:
    return {"field": field, "op": "<=", "value": value, "unit": unit}


def lt(field: str, value, unit: str | None = None) -> dict:
    return {"field": field, "op": "<", "value": value, "unit": unit}


def gt(field: str, value, unit: str | None = None) -> dict:
    return {"field": field, "op": ">", "value": value, "unit": unit}


def between(field: str, low, high, unit: str | None = None) -> dict:
    return {"field": field, "op": "between", "value": [low, high], "unit": unit}


def eq(field: str, value) -> dict:
    return {"field": field, "op": "==", "value": value}


def inc(text: str, structured: dict | None = None) -> dict:
    return {"text": text, "structured": structured}


def exc(text: str, structured: dict | None = None) -> dict:
    return {"text": text, "structured": structured}


def ep(category: str, text: str) -> dict:
    return {"category": category, "text": text}


def visit(number: int, name: str, timing: str, assessments: list[str], day_start: int, day_end: int) -> dict:
    return {"number": number, "name": name, "timing": timing, "assessments": assessments, "day_start": day_start, "day_end": day_end}


def norm(text: str) -> str:
    value = text.lower()
    value = re.sub(r"[^a-z0-9.%/<>=+-]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


# ---------------------------------------------------------------------------
# Protocol definitions
# ---------------------------------------------------------------------------

def base_301() -> dict:
    return {
        "protocol_number": "HT-301",
        "title": "A Phase 2b Study of GLX-301 in Adults With Type 2 Diabetes",
        "short_title": "GLX-301 Type 2 Diabetes Study",
        "sponsor": "Harborlight Therapeutics (synthetic)",
        "phase": "Phase 2b",
        "indication": "Type 2 diabetes",
        "synopsis": "A randomized, double-blind, placebo-controlled study of GLX-301 in adults with type 2 diabetes over 24 weeks.",
        "version_label": "1.0 Original",
        "date": "12 December 2026",
        "background": [
            "GLX-301 is an investigational once-weekly therapy designed to improve glycemic control in adults with type 2 diabetes. This synthetic protocol exists only for the ProtocolPilot demo.",
            "The study will assess change in HbA1c from baseline and collect safety data at scheduled visits. Sites must follow the eligibility, safety, and data rules in this document.",
        ],
        "endpoints": [
            ep("primary", "Change from baseline in HbA1c at Week 24."),
            ep("secondary", "Proportion of participants with HbA1c below 7.0% at Week 24."),
            ep("secondary", "Change from baseline in body weight at Week 24."),
        ],
        "inclusion": [
            inc("Age 18 years or older at the time of informed consent.", ge("age", 18, "years")),
            inc("Documented diagnosis of type 2 diabetes mellitus.", eq("diagnosis", "type 2 diabetes mellitus")),
            inc("HbA1c between 7.0% and 10.5% at screening.", between("hba1c", 7.0, 10.5, "%")),
            inc("Estimated glomerular filtration rate (eGFR) of at least 45 mL/min/1.73 m2.", ge("egfr", 45, "mL/min/1.73 m2")),
            inc("Body mass index (BMI) of at least 27.0 kg/m2.", ge("bmi", 27.0, "kg/m2")),
            inc("Stable dose of metformin for at least 8 weeks before screening.", ge("metformin_weeks", 8, "weeks")),
            inc("Willing and able to provide written informed consent.", eq("consent_capable", True)),
            inc("Investigator believes the participant is likely to adhere to the study schedule.", None),
        ],
        "exclusion": [
            exc("Known history of type 1 diabetes.", eq("diabetes_type", "type 1 diabetes")),
            exc("Pregnancy, breastfeeding, or planned pregnancy during the study period.", eq("pregnant", True)),
            exc("Severe renal impairment (eGFR less than 30 mL/min/1.73 m2).", lt("egfr", 30, "mL/min/1.73 m2")),
            exc("History of pancreatitis within the past 12 months.", eq("pancreatitis_history", True)),
            exc("Current use of insulin or another injectable glucose-lowering drug.", eq("insulin_use", True)),
            exc("Known allergy to the study drug or its excipients.", eq("study_drug_allergy", True)),
        ],
        "visits": [
            visit(1, "Screening", "Day -14 to -7", ["Informed consent", "Demographics", "Vital signs", "Safety labs"], -14, -7),
            visit(2, "Randomization and First Dose", "Day 1", ["Eligibility review", "Randomization", "First dose", "Electrocardiogram"], 1, 1),
            visit(3, "Week 4 Follow-up", "Day 28 ± 3", ["Vital signs", "HbA1c", "Adverse event review"], 25, 31),
            visit(4, "Week 12 Follow-up", "Day 84 ± 5", ["Vital signs", "HbA1c", "Lipid panel", "Adherence check"], 79, 89),
            visit(5, "Week 24 End of Treatment", "Day 168 ± 7", ["HbA1c", "Body weight", "Safety labs", "Patient survey"], 161, 175),
            visit(6, "Week 28 Safety Follow-up", "Day 196 ± 7", ["Safety labs", "Adverse event review", "Final visit"], 189, 203),
        ],
        "safety": [
            "Report any serious adverse event to the sponsor within 24 hours of awareness.",
            "Hold study drug if alanine aminotransferase exceeds 3 times the upper limit of normal.",
            "Discontinue study drug if eGFR falls below 30 mL/min/1.73 m2 on two tests.",
            "Obtain a pregnancy test for participants of childbearing potential before every dose.",
        ],
        "data": [
            "Enter all visit data in the electronic data capture system within 3 business days of the visit.",
            "Resolve any missing HbA1c value query within 5 business days.",
            "Store source documents in the trial master file for at least 15 years.",
        ],
    }


def base_402() -> dict:
    return {
        "protocol_number": "HT-402",
        "title": "A Phase 3 Study of Cardiavex in Adults With Heart Failure and Reduced Ejection Fraction",
        "short_title": "Cardiavex Heart Failure Study",
        "sponsor": "Northline Biopharma (synthetic)",
        "phase": "Phase 3",
        "indication": "Heart failure with reduced ejection fraction",
        "synopsis": "A randomized, placebo-controlled study of Cardiavex in adults with heart failure and reduced ejection fraction over 52 weeks.",
        "version_label": "1.0 Original",
        "date": "12 December 2026",
        "background": [
            "Cardiavex is an investigational oral therapy for adults with heart failure and reduced ejection fraction. This synthetic protocol exists only for the ProtocolPilot demo.",
            "The study will compare Cardiavex with placebo on cardiovascular outcomes and quality of life. Sites must follow all eligibility, safety, and data rules.",
        ],
        "endpoints": [
            ep("primary", "Composite of cardiovascular death or heart failure hospitalization through Week 52."),
            ep("secondary", "Change from baseline in Kansas City Cardiomyopathy Questionnaire score at Week 26."),
            ep("secondary", "Change from baseline in N-terminal pro-B-type natriuretic peptide at Week 12."),
        ],
        "inclusion": [
            inc("Age 18 years or older at the time of informed consent.", ge("age", 18, "years")),
            inc("Documented diagnosis of heart failure with reduced ejection fraction.", eq("diagnosis", "heart failure with reduced ejection fraction")),
            inc("Left ventricular ejection fraction (LVEF) of at most 40%.", le("lvef", 40, "%")),
            inc("Estimated glomerular filtration rate (eGFR) of at least 30 mL/min/1.73 m2.", ge("egfr", 30, "mL/min/1.73 m2")),
            inc("Stable dose of a beta-blocker for at least 4 weeks before screening.", ge("beta_blocker_weeks", 4, "weeks")),
            inc("Willing and able to provide written informed consent.", eq("consent_capable", True)),
        ],
        "exclusion": [
            exc("Pregnancy, breastfeeding, or planned pregnancy during the study period.", eq("pregnant", True)),
            exc("Hospitalization for heart failure within the past 30 days.", eq("hf_hospitalization_recent", True)),
            exc("Severe renal impairment (eGFR less than 20 mL/min/1.73 m2).", lt("egfr", 20, "mL/min/1.73 m2")),
            exc("Known allergy to the study drug or its excipients.", eq("study_drug_allergy", True)),
        ],
        "visits": [
            visit(1, "Screening", "Day -21 to -7", ["Informed consent", "Demographics", "Vital signs", "Echocardiogram", "Safety labs"], -21, -7),
            visit(2, "Randomization and First Dose", "Day 1", ["Eligibility review", "Randomization", "First dose", "Vital signs"], 1, 1),
            visit(3, "Week 4 Follow-up", "Day 28 ± 3", ["Vital signs", "Safety labs", "Adverse event review"], 25, 31),
            visit(4, "Week 12 Follow-up", "Day 84 ± 5", ["Vital signs", "NT-proBNP", "Safety labs", "Adherence check"], 79, 89),
            visit(5, "Week 26 Follow-up", "Day 182 ± 7", ["Kansas City Cardiomyopathy Questionnaire", "Vital signs", "Safety labs"], 175, 189),
            visit(6, "Week 52 End of Treatment", "Day 364 ± 7", ["Vital signs", "Safety labs", "Adverse event review", "Final visit"], 357, 371),
        ],
        "safety": [
            "Report any serious adverse event to the sponsor within 24 hours of awareness.",
            "Hold study drug if systolic blood pressure falls below 90 mmHg confirmed on two readings.",
            "Check serum potassium within 7 days after any dose increase.",
            "Discontinue study drug if eGFR falls below 20 mL/min/1.73 m2 confirmed on two tests.",
        ],
        "data": [
            "Enter all visit data in the electronic data capture system within 3 business days of the visit.",
            "Resolve any missing NT-proBNP value query within 5 business days.",
            "Store source documents in the trial master file for at least 15 years.",
        ],
    }


def base_501() -> dict:
    return {
        "protocol_number": "HT-501",
        "title": "A Phase 1/2 Study of OncoRise in Adults With Advanced Solid Tumors",
        "short_title": "OncoRise Solid Tumor Study",
        "sponsor": "Meridian Oncology (synthetic)",
        "phase": "Phase 1/2",
        "indication": "Advanced solid tumors",
        "synopsis": "An open-label study of OncoRise in adults with advanced solid tumors to assess safety and early anti-tumor activity.",
        "version_label": "1.0 Original",
        "date": "12 December 2026",
        "background": [
            "OncoRise is an investigational therapy for adults with advanced solid tumors. This synthetic protocol exists only for the ProtocolPilot demo.",
            "The study will measure treatment-emergent adverse events and early response. Sites must follow all eligibility, safety, and data rules.",
        ],
        "endpoints": [
            ep("primary", "Incidence of treatment-emergent adverse events through Week 12."),
            ep("secondary", "Objective response rate by RECIST version 1.1 at Week 12."),
            ep("secondary", "Duration of response through Week 52."),
        ],
        "inclusion": [
            inc("Age 18 years or older at the time of informed consent.", ge("age", 18, "years")),
            inc("Documented diagnosis of advanced solid tumor.", eq("diagnosis", "advanced solid tumor")),
            inc("Eastern Cooperative Oncology Group (ECOG) performance status score of 1 or less.", le("ecog", 1, "score")),
            inc("Life expectancy of at least 12 months.", ge("life_expectancy_months", 12, "months")),
            inc("Measurable disease by RECIST version 1.1.", eq("measurable_disease", True)),
            inc("Willing and able to provide written informed consent.", eq("consent_capable", True)),
        ],
        "exclusion": [
            exc("Pregnancy, breastfeeding, or planned pregnancy during the study period.", eq("pregnant", True)),
            exc("Known active brain metastases.", eq("active_brain_mets", True)),
            exc("History of organ transplant.", eq("organ_transplant", True)),
            exc("Known allergy to the study drug or its excipients.", eq("study_drug_allergy", True)),
        ],
        "visits": [
            visit(1, "Screening", "Day -28 to -7", ["Informed consent", "Demographics", "Tumor imaging", "Safety labs"], -28, -7),
            visit(2, "Cycle 1 Day 1", "Day 1", ["Eligibility review", "First dose", "Vital signs", "Safety labs"], 1, 1),
            visit(3, "Cycle 1 Day 15", "Day 15 ± 3", ["Vital signs", "Safety labs", "Adverse event review"], 12, 18),
            visit(4, "Cycle 2 Day 1", "Day 29 ± 3", ["Vital signs", "Safety labs", "Tumor marker review"], 26, 32),
            visit(5, "Cycle 4 Day 1", "Day 85 ± 5", ["Tumor imaging", "Vital signs", "Safety labs"], 80, 90),
            visit(6, "End of Treatment", "Day 169 ± 7", ["Safety labs", "Adverse event review", "Final visit"], 162, 176),
        ],
        "safety": [
            "Report any serious adverse event to the sponsor within 24 hours of awareness.",
            "Hold study drug if absolute neutrophil count falls below 1.0 x 10^9/L.",
            "Discontinue study drug if a severe infusion reaction occurs.",
            "Obtain a pregnancy test for participants of childbearing potential before every dose.",
        ],
        "data": [
            "Enter all visit data in the electronic data capture system within 3 business days of the visit.",
            "Report any dose-limiting toxicity to the medical monitor within 24 hours.",
            "Store source documents in the trial master file for at least 15 years.",
        ],
    }


def base_601() -> dict:
    return {
        "protocol_number": "HT-601",
        "title": "A Phase 3 Study of Bronchiva in Adults With Moderate to Severe COPD",
        "short_title": "Bronchiva COPD Study",
        "sponsor": "Cedarline Respiratory (synthetic)",
        "phase": "Phase 3",
        "indication": "Chronic obstructive pulmonary disease",
        "synopsis": "A randomized, double-blind study of Bronchiva in adults with moderate to severe chronic obstructive pulmonary disease over 52 weeks.",
        "version_label": "1.0 Original",
        "date": "12 December 2026",
        "background": [
            "Bronchiva is an investigational maintenance therapy for adults with chronic obstructive pulmonary disease. This synthetic protocol exists only for the ProtocolPilot demo.",
            "The study will measure COPD exacerbations, lung function, and quality of life. Sites must follow all eligibility, safety, and data rules.",
        ],
        "endpoints": [
            ep("primary", "Annual rate of moderate or severe COPD exacerbations through Week 52."),
            ep("secondary", "Change from baseline in pre-bronchodilator forced expiratory volume in 1 second at Week 26."),
            ep("secondary", "Change from baseline in St. George's Respiratory Questionnaire total score at Week 52."),
        ],
        "inclusion": [
            inc("Age 40 years or older at the time of informed consent.", ge("age", 40, "years")),
            inc("Documented diagnosis of chronic obstructive pulmonary disease.", eq("diagnosis", "chronic obstructive pulmonary disease")),
            inc("Post-bronchodilator FEV1 percent predicted between 30% and 70% at screening.", between("fev1_percent", 30, 70, "%")),
            inc("Smoking history of at least 10 pack-years.", ge("pack_years", 10, "pack-years")),
            inc("Willing and able to provide written informed consent.", eq("consent_capable", True)),
        ],
        "exclusion": [
            exc("Pregnancy, breastfeeding, or planned pregnancy during the study period.", eq("pregnant", True)),
            exc("Long-term oxygen therapy for more than 15 hours per day.", eq("oxygen_use", True)),
            exc("History of asthma.", eq("asthma_history", True)),
            exc("COPD exacerbation within the past 4 weeks.", eq("recent_copd_exacerbation", True)),
            exc("Known allergy to the study drug or its excipients.", eq("study_drug_allergy", True)),
        ],
        "visits": [
            visit(1, "Screening", "Day -21 to -7", ["Informed consent", "Demographics", "Spirometry", "Safety labs"], -21, -7),
            visit(2, "Randomization and First Dose", "Day 1", ["Eligibility review", "Randomization", "First dose", "Vital signs"], 1, 1),
            visit(3, "Week 4 Follow-up", "Day 28 ± 3", ["Vital signs", "Adverse event review", "Adherence check"], 25, 31),
            visit(4, "Week 13 Follow-up", "Day 91 ± 5", ["Spirometry", "Vital signs", "Adverse event review"], 86, 96),
            visit(5, "Week 26 Follow-up", "Day 182 ± 7", ["Spirometry", "Respiratory questionnaire", "Safety labs"], 175, 189),
            visit(6, "Week 52 End of Treatment", "Day 364 ± 7", ["Spirometry", "Safety labs", "Adverse event review", "Final visit"], 357, 371),
        ],
        "safety": [
            "Report any serious adverse event to the sponsor within 24 hours of awareness.",
            "Hold study drug if a COPD exacerbation requires hospitalization.",
            "Discontinue study drug if there is a confirmed increase in resting heart rate above 120 beats per minute.",
            "Assess inhaler technique at every scheduled visit.",
        ],
        "data": [
            "Enter all visit data in the electronic data capture system within 3 business days of the visit.",
            "Resolve any missing spirometry value query within 5 business days.",
            "Store source documents in the trial master file for at least 15 years.",
        ],
    }


# ---------------------------------------------------------------------------
# Amendments
# ---------------------------------------------------------------------------

def amend_301(base: dict) -> dict:
    s = copy.deepcopy(base)
    s["version_label"] = "2.0 Amendment 1"
    s["date"] = "20 December 2026"
    s["endpoints"][0] = ep("primary", "Change from baseline in HbA1c at Week 24 compared with placebo.")
    s["inclusion"][0] = inc("Age 21 years or older at the time of informed consent.", ge("age", 21, "years"))
    s["inclusion"][3] = inc("Estimated glomerular filtration rate (eGFR) of at least 50 mL/min/1.73 m2.", ge("egfr", 50, "mL/min/1.73 m2"))
    s["inclusion"][7] = inc("Investigator believes the participant is likely to adhere to the study schedule and visit plan.", None)
    s["exclusion"].append(exc("Known history of medullary thyroid carcinoma.", eq("medullary_thyroid_cancer", True)))
    s["visits"][3] = visit(4, "Week 12 Follow-up", "Day 84 ± 7", ["Vital signs", "HbA1c", "Lipid panel", "Adherence check"], 77, 91)
    s["safety"].append("Report any suspected pancreatitis event to the sponsor within 24 hours.")
    s["data"][0] = "Enter all visit data in the electronic data capture system within 2 business days of the visit."
    return s


def amend_402(base: dict) -> dict:
    s = copy.deepcopy(base)
    s["version_label"] = "2.0 Amendment 1"
    s["date"] = "20 December 2026"
    s["endpoints"].append(ep("secondary", "Change from baseline in 6-minute walk distance at Week 26."))
    s["inclusion"][3] = inc("Estimated glomerular filtration rate (eGFR) of at least 45 mL/min/1.73 m2.", ge("egfr", 45, "mL/min/1.73 m2"))
    s["inclusion"][4] = inc("Stable dose of a beta-blocker for at least 6 weeks before screening.", ge("beta_blocker_weeks", 6, "weeks"))
    s["exclusion"].append(exc("Known history of severe aortic stenosis.", eq("severe_aortic_stenosis", True)))
    s["visits"][4] = visit(5, "Week 26 Follow-up", "Day 182 ± 10", ["Kansas City Cardiomyopathy Questionnaire", "Vital signs", "Safety labs"], 172, 192)
    s["safety"][2] = "Check serum potassium within 3 days after any dose increase."
    s["data"][0] = "Enter all visit data in the electronic data capture system within 2 business days of the visit."
    return s


def amend_501(base: dict) -> dict:
    s = copy.deepcopy(base)
    s["version_label"] = "2.0 Amendment 1"
    s["date"] = "20 December 2026"
    s["endpoints"][2] = ep("secondary", "Duration of response through Week 104.")
    s["inclusion"][2] = inc("Eastern Cooperative Oncology Group (ECOG) performance status score of 0 or less.", le("ecog", 0, "score"))
    s["exclusion"].append(exc("Known history of interstitial lung disease.", eq("interstitial_lung_disease", True)))
    s["visits"][2] = visit(3, "Cycle 1 Day 15", "Day 15 ± 5", ["Vital signs", "Safety labs", "Adverse event review"], 10, 20)
    s["safety"][1] = "Hold study drug if absolute neutrophil count falls below 1.5 x 10^9/L."
    s["safety"].append("Hold study drug if total bilirubin exceeds 2 times the upper limit of normal.")
    s["data"][1] = "Report any dose-limiting toxicity to the medical monitor within 12 hours."
    return s


def amend_601(base: dict) -> dict:
    s = copy.deepcopy(base)
    s["version_label"] = "2.0 Amendment 1"
    s["date"] = "20 December 2026"
    s["endpoints"][0] = ep("primary", "Annual rate of moderate or severe COPD exacerbations through Week 52 compared with placebo.")
    s["inclusion"][0] = inc("Age 45 years or older at the time of informed consent.", ge("age", 45, "years"))
    s["inclusion"][2] = inc("Post-bronchodilator FEV1 percent predicted between 35% and 70% at screening.", between("fev1_percent", 35, 70, "%"))
    s["exclusion"].append(exc("Known alpha-1 antitrypsin deficiency.", eq("alpha1_deficiency", True)))
    s["visits"][3] = visit(4, "Week 13 Follow-up", "Day 91 ± 7", ["Spirometry", "Vital signs", "Adverse event review"], 84, 98)
    s["safety"][1] = "Hold study drug if a COPD exacerbation requires hospitalization or an emergency room visit."
    s["safety"].append("Report any suspected pneumonia event to the sponsor within 24 hours.")
    s["data"][0] = "Enter all visit data in the electronic data capture system within 2 business days of the visit."
    return s


# ---------------------------------------------------------------------------
# Label building
# ---------------------------------------------------------------------------

def build_rules(spec: dict) -> list[dict]:
    """Turn a spec into rule dicts with codes, pages, and structured checks."""
    rules: list[dict] = []
    for index, item in enumerate(spec["endpoints"], start=1):
        rules.append(
            {
                "code": f"EP{index}",
                "type": "endpoint",
                "subtype": item["category"],
                "text": item["text"],
                "structured": {"category": item["category"]},
                "page": SECTION_PAGES["endpoints"],
            }
        )
    for prefix, kind, items in (("I", "inclusion", spec["inclusion"]), ("E", "exclusion", spec["exclusion"])):
        for index, item in enumerate(items, start=1):
            rules.append(
                {
                    "code": f"{prefix}{index}",
                    "type": kind,
                    "subtype": None,
                    "text": item["text"],
                    "structured": item["structured"],
                    "page": SECTION_PAGES["eligibility"],
                }
            )
    for v in spec["visits"]:
        rules.append(
            {
                "code": f"V{v['number']}",
                "type": "visit",
                "subtype": None,
                "text": f"Visit {v['number']} — {v['name']} ({v['timing']}): {'; '.join(v['assessments'])}.",
                "structured": {
                    "visit_number": v["number"],
                    "name": v["name"],
                    "timing": v["timing"],
                    "assessments": v["assessments"],
                    "day_start": v["day_start"],
                    "day_end": v["day_end"],
                },
                "page": SECTION_PAGES["visits"],
            }
        )
    for index, text in enumerate(spec["safety"], start=1):
        rules.append(
            {
                "code": f"S{index}",
                "type": "safety",
                "subtype": None,
                "text": text,
                "structured": {"rule_number": index},
                "page": SECTION_PAGES["safety"],
            }
        )
    for index, text in enumerate(spec["data"], start=1):
        rules.append(
            {
                "code": f"D{index}",
                "type": "data",
                "subtype": None,
                "text": text,
                "structured": {"rule_number": index},
                "page": SECTION_PAGES["data"],
            }
        )
    return rules


def fields_changed(old: dict, new: dict) -> list[str]:
    """Describe which parts of a changed rule differ."""
    kind = new["type"]
    if kind in ("safety", "data", "endpoint"):
        return ["wording"]
    if kind == "visit":
        old_s, new_s = old["structured"], new["structured"]
        changed = []
        if old_s.get("name") != new_s.get("name"):
            changed.append("name")
        if old_s.get("timing") != new_s.get("timing"):
            changed.append("timing")
        if old_s.get("assessments") != new_s.get("assessments"):
            changed.append("assessments")
        return changed or ["wording"]
    old_s, new_s = old.get("structured"), new.get("structured")
    if old_s is None or new_s is None:
        return ["wording"]
    changed = [key for key in ("field", "op", "value", "unit") if old_s.get(key) != new_s.get(key)]
    return changed or ["wording"]


def significance_for(kind: str) -> str:
    return "high" if kind in ("eligibility", "visit", "safety") else "medium"


def build_changes(base_spec: dict, amend_spec: dict) -> list[dict]:
    """Build expected changes by comparing base and amendment rules by code."""
    old_rules = build_rules(base_spec)
    new_rules = build_rules(amend_spec)
    changes: list[dict] = []
    for rule_type in ("endpoint", "inclusion", "exclusion", "visit", "safety", "data"):
        old_list = [r for r in old_rules if r["type"] == rule_type]
        new_list = [r for r in new_rules if r["type"] == rule_type]
        old_map = {r["code"]: r for r in old_list}
        new_map = {r["code"]: r for r in new_list}
        ordered_codes = [r["code"] for r in new_list] + [r["code"] for r in old_list if r["code"] not in new_map]
        for code in ordered_codes:
            old = old_map.get(code)
            new = new_map.get(code)
            if old is None and new is not None:
                changes.append(
                    {
                        "rule_type": rule_type,
                        "change_type": "added",
                        "title": f"{code} {new['subtype'] or TYPE_LABELS[rule_type]} added",
                        "old_text": "",
                        "new_text": new["text"],
                        "old_page": None,
                        "new_page": new["page"],
                        "fields_changed": [],
                        "significance": significance_for(rule_type),
                    }
                )
            elif new is None and old is not None:
                changes.append(
                    {
                        "rule_type": rule_type,
                        "change_type": "removed",
                        "title": f"{code} {old['subtype'] or TYPE_LABELS[rule_type]} removed",
                        "old_text": old["text"],
                        "new_text": "",
                        "old_page": old["page"],
                        "new_page": None,
                        "fields_changed": [],
                        "significance": significance_for(rule_type),
                    }
                )
            elif old is not None and new is not None:
                if norm(old["text"]) != norm(new["text"]) or old["structured"] != new["structured"]:
                    changes.append(
                        {
                            "rule_type": rule_type,
                            "change_type": "changed",
                            "title": f"{code} {new['subtype'] or TYPE_LABELS[rule_type]} changed",
                            "old_text": old["text"],
                            "new_text": new["text"],
                            "old_page": old["page"],
                            "new_page": new["page"],
                            "fields_changed": fields_changed(old, new),
                            "significance": significance_for(rule_type),
                        }
                    )
    return changes


def labels_for(spec: dict, filename: str) -> dict:
    rules = build_rules(spec)
    return {
        "protocol_number": spec["protocol_number"],
        "title": spec["title"],
        "short_title": spec["short_title"],
        "sponsor": spec["sponsor"],
        "phase": spec["phase"],
        "indication": spec["indication"],
        "synopsis": spec["synopsis"],
        "version_label": spec["version_label"],
        "date": spec["date"],
        "pdf": filename,
        "page_count": 7,
        "rules": rules,
        "visits": [r for r in rules if r["type"] == "visit"],
    }


# ---------------------------------------------------------------------------
# PDF rendering
# ---------------------------------------------------------------------------

def build_styles() -> dict:
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=9.6, leading=13, textColor=INK, spaceAfter=4)
    return {
        "cover_kicker": ParagraphStyle("cover_kicker", parent=base, fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=CLAY, spaceAfter=18, tracking=1),
        "title": ParagraphStyle("title", parent=base, fontName="Helvetica-Bold", fontSize=21, leading=25, textColor=INK, spaceAfter=12),
        "meta": ParagraphStyle("meta", parent=base, fontSize=9.6, leading=13.5, spaceAfter=1),
        "synopsis": ParagraphStyle("synopsis", parent=base, fontSize=9.8, leading=13.5, textColor=MOSS, spaceAfter=8),
        "h1": ParagraphStyle("h1", parent=base, fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=MOSS, spaceBefore=8, spaceAfter=9),
        "h2": ParagraphStyle("h2", parent=base, fontName="Helvetica-Bold", fontSize=9.4, leading=12, textColor=CLAY, spaceBefore=5, spaceAfter=3),
        "body": base,
        "item": ParagraphStyle("item", parent=base, leftIndent=16, firstLineIndent=-16, spaceAfter=3.2),
        "small": ParagraphStyle("small", parent=base, fontSize=8, leading=11, textColor=MUTED, spaceAfter=3),
    }


def _pdf_safe(value):
    """Replace characters that base PDF fonts may not round-trip in text extraction."""
    if isinstance(value, str):
        return (
            value.replace("—", "-")
            .replace("–", "-")
            .replace("−", "-")
            .replace("±", "+/-")
            .replace("’", "'")
            .replace("“", '"')
            .replace("”", '"')
        )
    if isinstance(value, list):
        return [_pdf_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: _pdf_safe(item) for key, item in value.items()}
    return value


def make_on_page(spec: dict):
    header = f"PROTOCOL {spec['protocol_number']}  |  VERSION {spec['version_label']}  |  SYNTHETIC - NOT FOR CLINICAL USE"

    def on_page(canvas, doc):
        width, height = letter
        canvas.saveState()
        canvas.setFillColor(INK)
        canvas.rect(0, height - 14, width, 14, fill=1, stroke=0)
        canvas.setFillColor(CLAY)
        canvas.rect(0, height - 14, 118, 14, fill=1, stroke=0)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7.2)
        canvas.drawString(0.75 * inch, height - 32, header)
        canvas.drawRightString(width - 0.75 * inch, height - 32, "ProtocolPilot synthetic dataset")
        canvas.setStrokeColor(HexColor("#CFC6B2"))
        canvas.setLineWidth(0.5)
        canvas.line(0.75 * inch, height - 38, width - 0.75 * inch, height - 38)
        canvas.line(0.75 * inch, 42, width - 0.75 * inch, 42)
        canvas.setFont("Helvetica", 7.2)
        canvas.drawString(0.75 * inch, 30, "Synthetic data only. Not for clinical or regulatory use.")
        canvas.drawRightString(width - 0.75 * inch, 30, f"Page {doc.page}")
        canvas.restoreState()

    return on_page


def render_pdf(spec: dict, target: Path) -> None:
    spec = _pdf_safe(spec)
    styles = build_styles()
    doc = SimpleDocTemplate(
        str(target),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.72 * inch,
        bottomMargin=0.72 * inch,
        title=spec["title"],
        author="ProtocolPilot synthetic dataset",
        subject=f"Synthetic protocol {spec['protocol_number']} {spec['version_label']}",
    )
    story = []
    p = lambda text, style="body": Paragraph(escape(text), styles[style])

    # Page 1: cover and background.
    story.append(p("SYNTHETIC CLINICAL PROTOCOL  /  PROTOCOLPILOT DEMO", "cover_kicker"))
    story.append(p(spec["title"], "title"))
    story.append(p(f"Protocol Number: {spec['protocol_number']}", "meta"))
    story.append(p(f"Title: {spec['title']}", "meta"))
    story.append(p(f"Sponsor: {spec['sponsor']}", "meta"))
    story.append(p(f"Phase: {spec['phase']}", "meta"))
    story.append(p(f"Indication: {spec['indication']}", "meta"))
    story.append(p(f"Version: {spec['version_label']}", "meta"))
    story.append(p(f"Date: {spec['date']}", "meta"))
    story.append(Spacer(1, 8))
    story.append(p(f"Synopsis: {spec['synopsis']}", "synopsis"))
    story.append(p("1. BACKGROUND AND RATIONALE", "h1"))
    for paragraph in spec["background"]:
        story.append(p(paragraph, "body"))
        story.append(Spacer(1, 3))
    story.append(p("All names, compounds, and study details in this document are fictional and were created for the ProtocolPilot demo. The document contains no real patient data.", "small"))

    # Page 2: endpoints.
    story.append(PageBreak())
    story.append(p("2. STUDY OBJECTIVES AND ENDPOINTS", "h1"))
    story.append(p("The study objectives are met by measuring the endpoints below. Each endpoint is listed with its role.", "body"))
    for item in spec["endpoints"]:
        label = "Primary endpoint" if item["category"] == "primary" else "Secondary endpoint"
        story.append(p(f"{label}: {item['text']}", "item"))

    # Page 3: eligibility.
    story.append(PageBreak())
    story.append(p("3. ELIGIBILITY CRITERIA", "h1"))
    story.append(p("Participants must meet every inclusion criterion and must not meet any exclusion criterion before randomization.", "body"))
    story.append(p("INCLUSION CRITERIA", "h2"))
    for index, item in enumerate(spec["inclusion"], start=1):
        story.append(Paragraph(f"<b>I{index}.</b> {escape(item['text'])}", styles["item"]))
    story.append(p("EXCLUSION CRITERIA", "h2"))
    for index, item in enumerate(spec["exclusion"], start=1):
        story.append(Paragraph(f"<b>E{index}.</b> {escape(item['text'])}", styles["item"]))

    # Page 4: visits.
    story.append(PageBreak())
    story.append(p("4. STUDY SCHEDULE AND ASSESSMENTS", "h1"))
    story.append(p("The visit schedule below lists each visit, its day window, and the assessments required at that visit.", "body"))
    for v in spec["visits"]:
        text = f"Visit {v['number']} — {v['name']} ({v['timing']}): {'; '.join(v['assessments'])}."
        story.append(Paragraph(escape(text), styles["item"]))

    # Page 5: safety rules.
    story.append(PageBreak())
    story.append(p("5. SAFETY RULES", "h1"))
    story.append(p("Sites must follow these safety rules for every participant. Report all serious adverse events as described below.", "body"))
    for index, text in enumerate(spec["safety"], start=1):
        story.append(Paragraph(f"<b>Safety rule {index}:</b> {escape(text)}", styles["item"]))

    # Page 6: data rules.
    story.append(PageBreak())
    story.append(p("6. DATA MANAGEMENT RULES", "h1"))
    story.append(p("These rules apply to data entry, query handling, and records retention for every site.", "body"))
    for index, text in enumerate(spec["data"], start=1):
        story.append(Paragraph(f"<b>Data rule {index}:</b> {escape(text)}", styles["item"]))

    # Page 7: site operations and document control.
    story.append(PageBreak())
    story.append(p("7. SITE OPERATIONS AND DOCUMENT CONTROL", "h1"))
    story.append(p(f"Protocol {spec['protocol_number']} is a synthetic document for the ProtocolPilot demo. It must not be used for real clinical care, patient screening, or regulatory submissions.", "body"))
    story.append(p(f"Version control: This document is version {spec['version_label']}, dated {spec['date']}. Sites must replace older copies when a new amendment is issued.", "body"))
    story.append(p("Training: All site staff must complete protocol training before performing any study activity. Training records are kept in the site file.", "body"))
    story.append(p("Questions: Send protocol questions to the synthetic study team at the sponsor. Do not send real patient data by email.", "body"))
    story.append(Spacer(1, 22))
    story.append(p("Sponsor signatory: ______________________________    Date: ______________", "meta"))
    story.append(Spacer(1, 12))
    story.append(p("Principal investigator: __________________________    Date: ______________", "meta"))
    story.append(Spacer(1, 28))
    story.append(p("END OF SYNTHETIC PROTOCOL DOCUMENT", "cover_kicker"))

    doc.build(story, onFirstPage=make_on_page(spec), onLaterPages=make_on_page(spec))


# ---------------------------------------------------------------------------
# Synthetic patients
# ---------------------------------------------------------------------------

def make_patients() -> list[dict]:
    base = {
        "diagnosis": "",
        "hba1c": 6.0,
        "egfr": 80,
        "bmi": 25.0,
        "metformin_weeks": 0,
        "consent_capable": True,
        "diabetes_type": "none",
        "pregnant": False,
        "pancreatitis_history": False,
        "insulin_use": False,
        "study_drug_allergy": False,
        "medullary_thyroid_cancer": False,
        "lvef": 60,
        "beta_blocker_weeks": 0,
        "hf_hospitalization_recent": False,
        "severe_aortic_stenosis": False,
        "ecog": 0,
        "life_expectancy_months": 24,
        "measurable_disease": False,
        "active_brain_mets": False,
        "organ_transplant": False,
        "interstitial_lung_disease": False,
        "fev1_percent": 85,
        "pack_years": 0,
        "recent_copd_exacerbation": False,
        "oxygen_use": False,
        "asthma_history": False,
        "alpha1_deficiency": False,
    }

    rows = [
        ("SYN-001", 54, "F", {
            "diagnosis": "type 2 diabetes mellitus", "hba1c": 8.1, "egfr": 72, "bmi": 31.0,
            "metformin_weeks": 20, "diabetes_type": "type 2 diabetes",
        }),
        ("SYN-002", 62, "M", {
            "diagnosis": "type 2 diabetes mellitus", "hba1c": 11.2, "egfr": 68, "bmi": 33.0,
            "metformin_weeks": 12, "diabetes_type": "type 2 diabetes",
        }),
        ("SYN-003", 46, "F", {
            "diagnosis": "type 2 diabetes mellitus", "hba1c": 7.8, "egfr": 48, "bmi": 29.0,
            "metformin_weeks": 6, "diabetes_type": "type 2 diabetes", "pregnant": True,
        }),
        ("SYN-004", 58, "M", {
            "diagnosis": "type 2 diabetes mellitus", "hba1c": 8.9, "egfr": 55, "bmi": 30.5,
            "metformin_weeks": 16, "diabetes_type": "type 2 diabetes",
            "pancreatitis_history": True, "medullary_thyroid_cancer": True,
        }),
        ("SYN-005", 67, "F", {
            "diagnosis": "heart failure with reduced ejection fraction", "lvef": 32, "egfr": 52,
            "beta_blocker_weeks": 8, "hba1c": 6.4, "bmi": 27.0,
        }),
        ("SYN-006", 71, "M", {
            "diagnosis": "heart failure with reduced ejection fraction", "lvef": 28, "egfr": 38,
            "beta_blocker_weeks": 5, "hba1c": 6.8, "bmi": 28.0,
        }),
        ("SYN-007", 60, "F", {
            "diagnosis": "heart failure with reduced ejection fraction", "lvef": 35, "egfr": 44,
            "beta_blocker_weeks": 10, "hf_hospitalization_recent": True, "hba1c": 6.2, "bmi": 26.5,
        }),
        ("SYN-008", 64, "M", {
            "diagnosis": "advanced solid tumor", "ecog": 1, "life_expectancy_months": 18,
            "measurable_disease": True, "hba1c": 5.8, "bmi": 24.5,
        }),
        ("SYN-009", 57, "F", {
            "diagnosis": "advanced solid tumor", "ecog": 0, "life_expectancy_months": 24,
            "measurable_disease": True, "active_brain_mets": True, "hba1c": 5.9, "bmi": 25.5,
        }),
        ("SYN-010", 52, "M", {
            "diagnosis": "chronic obstructive pulmonary disease", "fev1_percent": 55,
            "pack_years": 20, "hba1c": 5.7, "bmi": 26.0,
        }),
        ("SYN-011", 43, "F", {
            "diagnosis": "chronic obstructive pulmonary disease", "fev1_percent": 48,
            "pack_years": 15, "recent_copd_exacerbation": True, "hba1c": 5.6, "bmi": 24.0,
        }),
        ("SYN-012", 61, "M", {
            "diagnosis": "chronic obstructive pulmonary disease", "fev1_percent": 38,
            "pack_years": 30, "alpha1_deficiency": True, "hba1c": 5.9, "bmi": 27.5,
        }),
    ]

    patients = []
    for code, age, sex, overrides in rows:
        attrs = {**base, **overrides}
        attrs["age"] = age
        attrs["sex"] = sex
        summary_bits = [f"{age} years", sex]
        if attrs["diagnosis"]:
            summary_bits.append(attrs["diagnosis"])
        if attrs["diagnosis"] == "type 2 diabetes mellitus":
            summary_bits.append(f"HbA1c {attrs['hba1c']}%")
            summary_bits.append(f"eGFR {attrs['egfr']}")
        elif "heart failure" in attrs["diagnosis"]:
            summary_bits.append(f"LVEF {attrs['lvef']}%")
            summary_bits.append(f"eGFR {attrs['egfr']}")
        elif "solid tumor" in attrs["diagnosis"]:
            summary_bits.append(f"ECOG {attrs['ecog']}")
        elif "pulmonary" in attrs["diagnosis"]:
            summary_bits.append(f"FEV1 {attrs['fev1_percent']}%")
        patients.append(
            {
                "subject_code": code,
                "age": age,
                "sex": sex,
                "summary": ", ".join(summary_bits),
                "attributes": attrs,
            }
        )
    return patients


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    PROTOCOL_DIR.mkdir(parents=True, exist_ok=True)
    LABEL_DIR.mkdir(parents=True, exist_ok=True)

    bases = [base_301(), base_402(), base_501(), base_601()]
    amenders = {"HT-301": amend_301, "HT-402": amend_402, "HT-501": amend_501, "HT-601": amend_601}
    manifest: list[dict] = []

    for base in bases:
        number = base["protocol_number"]
        amend = amenders[number](base)
        base_file = f"{number}_v1.0.pdf"
        amend_file = f"{number}_v2.0_amendment.pdf"

        render_pdf(base, PROTOCOL_DIR / base_file)
        render_pdf(amend, PROTOCOL_DIR / amend_file)

        base_label = labels_for(base, base_file)
        amend_label = labels_for(amend, amend_file)
        changes = build_changes(base, amend)
        stats = {
            "added": sum(1 for c in changes if c["change_type"] == "added"),
            "removed": sum(1 for c in changes if c["change_type"] == "removed"),
            "changed": sum(1 for c in changes if c["change_type"] == "changed"),
            "total": len(changes),
        }
        amend_label["base_file"] = base_file
        amend_label["changes"] = changes
        amend_label["change_stats"] = stats

        (LABEL_DIR / base_file.replace(".pdf", ".json")).write_text(json.dumps(base_label, indent=2), encoding="utf-8")
        (LABEL_DIR / amend_file.replace(".pdf", ".json")).write_text(json.dumps(amend_label, indent=2), encoding="utf-8")

        # Check that the PDF has the expected pages and text is readable.
        reader = PdfReader(str(PROTOCOL_DIR / base_file))
        assert len(reader.pages) == 7, f"{base_file} has {len(reader.pages)} pages, expected 7"
        assert "ELIGIBILITY CRITERIA" in (reader.pages[2].extract_text() or "")
        reader2 = PdfReader(str(PROTOCOL_DIR / amend_file))
        assert len(reader2.pages) == 7, f"{amend_file} has {len(reader2.pages)} pages, expected 7"

        manifest.append(
            {
                "protocol_number": number,
                "title": base["title"],
                "short_title": base["short_title"],
                "indication": base["indication"],
                "base_file": base_file,
                "amendment_file": amend_file,
                "change_count": len(changes),
            }
        )
        print(f"{number}: {base_file} and {amend_file} | {len(changes)} expected changes")

    (DATA_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    patients = make_patients()
    (DATA_DIR / "patients.json").write_text(json.dumps(patients, indent=2), encoding="utf-8")
    print(f"Wrote {len(manifest) * 2} PDFs, {len(manifest) * 2} label files, and {len(patients)} synthetic patients.")


if __name__ == "__main__":
    main()
