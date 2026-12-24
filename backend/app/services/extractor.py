"""Rule-based extraction of protocol rules with page citations.

The extractor reads page text from a PDF, finds known section headings, and
pulls out endpoints, eligibility criteria, visits, safety rules, and data
rules. Each rule keeps its page number and a short quote from that page.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from ..citations import clean_space, normalize_for_match

HEADING_RE = re.compile(r"^(\d+)\.\s+([A-Z][A-Z0-9 &/,()\-]+)$")
NUMBERED_HEADING_RE = re.compile(r"^(?:(?:Section|Part)\s+)?(\d+(?:\.\d+)*)[.):]?\s+(.+)$", re.IGNORECASE)
KNOWN_PLAIN_HEADING_RE = re.compile(
    r"^(Inclusion\s+and\s+Exclusion\s+Criteria|Eligibility\s+Criteria|"
    r"Schedule\s+of\s+Assessments|Schedule\s+of\s+Activities|Study\s+Endpoints|Primary\s+and\s+Secondary\s+Endpoints|"
    r"Safety\s+Rules?|Data\s+Rules?|Study\s+Objectives|Visits?\s+and\s+Assessments?)$",
    re.IGNORECASE,
)
FOOTER_RE = re.compile(
    r"^(PROTOCOL\s+\S+\s+\||ProtocolPilot synthetic dataset|Synthetic data only\.|Page\s+\d+\s*$|.*SYNTHETIC\s*-\s*NOT FOR CLINICAL USE)",
    re.IGNORECASE,
)
ENDPOINT_RE = re.compile(r"^(Primary|Secondary)\s+(?:endpoint|objective)\s*[:—–-]\s*(.*)$", re.IGNORECASE)
ELIGIBILITY_RE = re.compile(
    r"^(?:(?P<prefix>[IE])(?P<num>\d+)[.):-]|(?P<word>Inclusion|Exclusion)\s+(?:criterion\s+)?(?P<num2>\d+)[.):-])\s+(?P<text>.+)$",
    re.IGNORECASE,
)
ELIGIBILITY_STOP_RE = re.compile(r"^(INCLUSION CRITERIA|EXCLUSION CRITERIA)$")
VISIT_RE = re.compile(r"^Visit\s+(\d+)\s*(?:[—–-]|:)\s*(.+?)\s*\(([^)]+)\)\s*[:\-]\s*(.*)$", re.IGNORECASE)
SAFETY_RE = re.compile(r"^Safety\s+rule\s*#?\s*(\d+)\s*[:—–-]\s*(.*)$", re.IGNORECASE)
DATA_RE = re.compile(r"^Data\s+rule\s*#?\s*(\d+)\s*[:—–-]\s*(.*)$", re.IGNORECASE)


@dataclass
class ExtractedRule:
    code: str
    type: str
    subtype: str | None
    text: str
    structured: dict | None
    page: int
    quote: str
    section: str
    confidence: float
    needs_review: bool = False
    review_reason: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Extraction:
    meta: dict
    rules: list[ExtractedRule] = field(default_factory=list)
    sections: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"meta": self.meta, "rules": [r.to_dict() for r in self.rules], "sections": self.sections}


# ---------------------------------------------------------------------------
# Page and section parsing
# ---------------------------------------------------------------------------

def _page_lines(page_text: str) -> list[str]:
    lines: list[str] = []
    for raw in (page_text or "").splitlines():
        line = clean_space(raw)
        if not line:
            continue
        if FOOTER_RE.match(line):
            continue
        lines.append(line)
    return lines


def _section_key(title: str) -> str:
    upper = title.upper()
    if "ENDPOINT" in upper or "OBJECTIVE" in upper:
        return "endpoints"
    if "ELIGIBILITY" in upper or "INCLUSION" in upper or "EXCLUSION" in upper:
        return "eligibility"
    if "SCHEDULE" in upper or "ASSESSMENT" in upper or "VISIT" in upper:
        return "visits"
    if "SAFETY" in upper:
        return "safety"
    if "DATA" in upper:
        return "data"
    return "other"


def _looks_like_title(text: str) -> bool:
    """Reject long sentences and lowercase body lines."""
    words = clean_space(text).split()
    if not words or len(words) > 10:
        return False
    if text.rstrip().endswith((".", ";", ":")):
        return False
    for word in words:
        letters = [char for char in word if char.isalpha()]
        if letters and not (letters[0].isupper() or all(char.isupper() for char in letters)):
            return False
    return True


def _heading_from_line(line: str) -> tuple[str, str] | None:
    """Find a section heading in common numbered or unnumbered formats."""
    match = HEADING_RE.match(line)
    if match:
        return f"{match.group(1)}. {match.group(2)}", _section_key(match.group(2))
    match = NUMBERED_HEADING_RE.match(line)
    if match:
        title = clean_space(match.group(2)).rstrip(":").strip()
        key = _section_key(title)
        if key != "other" and (_looks_like_title(title) or len(title.split()) <= 8):
            return f"{match.group(1)}. {title}", key
        return None
    match = KNOWN_PLAIN_HEADING_RE.match(line)
    if match:
        title = clean_space(line).rstrip(":").strip()
        return title, _section_key(title)
    return None


def _collect_sections(pages: list[str]) -> list[dict]:
    sections: list[dict] = []
    current: dict | None = None
    for page_number, page_text in enumerate(pages, start=1):
        for line in _page_lines(page_text):
            heading = _heading_from_line(line)
            if heading:
                title, key = heading
                current = {
                    "title": title,
                    "key": key,
                    "page": page_number,
                    "lines": [],
                }
                sections.append(current)
                continue
            if current is not None:
                current["lines"].append(line)
    return sections


def _join_continuations(match, collected: list[str]) -> str:
    return clean_space(" ".join(collected))


def _parse_meta(pages: list[str]) -> dict:
    meta = {
        "protocol_number": "UNKNOWN",
        "title": "Untitled synthetic protocol",
        "sponsor": "",
        "phase": "",
        "indication": "",
        "description": "",
        "version_label": "1.0 Original",
        "version_number": 1,
        "version_kind": "base",
        "date": "",
    }
    if not pages:
        return meta
    for line in _page_lines(pages[0]):
        match = re.match(r"^(Protocol Number|Title|Sponsor|Phase|Indication|Version|Date|Synopsis):\s*(.+)$", line)
        if not match:
            continue
        key, value = match.group(1), clean_space(match.group(2))
        if key == "Protocol Number":
            meta["protocol_number"] = value
        elif key == "Title":
            meta["title"] = value
        elif key == "Sponsor":
            meta["sponsor"] = value
        elif key == "Phase":
            meta["phase"] = value
        elif key == "Indication":
            meta["indication"] = value
        elif key == "Version":
            meta["version_label"] = value
            number_match = re.match(r"(\d+)", value)
            meta["version_number"] = int(number_match.group(1)) if number_match else 1
            meta["version_kind"] = "amendment" if "amendment" in value.lower() else "base"
        elif key == "Date":
            meta["date"] = value
        elif key == "Synopsis":
            meta["description"] = value
    return meta


def _collect_items(lines: list[str], start_re: re.Pattern, stop_re: re.Pattern | None = None) -> list[tuple[re.Match, str]]:
    """Collect items that start with a marker and may wrap onto later lines."""
    items: list[tuple[re.Match, str]] = []
    current_match: re.Match | None = None
    parts: list[str] = []

    def flush() -> None:
        nonlocal current_match, parts
        if current_match is not None:
            items.append((current_match, clean_space(" ".join(parts))))
        current_match, parts = None, []

    for line in lines:
        if stop_re is not None and stop_re.match(line):
            flush()
            continue
        match = start_re.match(line)
        if match:
            flush()
            current_match = match
            parts = [match.group(match.lastindex or 0)]
            continue
        if current_match is not None:
            parts.append(line)
    flush()
    return items


# ---------------------------------------------------------------------------
# Eligibility structured checks
# ---------------------------------------------------------------------------

NUM = r"([0-9]+(?:\.[0-9]+)?)"


def _threshold(field: str, op: str, value: float, unit: str | None) -> dict:
    return {"field": field, "op": op, "value": value, "unit": unit}


def _between(field: str, low: float, high: float, unit: str | None) -> dict:
    return {"field": field, "op": "between", "value": [low, high], "unit": unit}


def _num(value: str) -> int | float:
    number = float(value)
    return int(number) if number.is_integer() else number


NUMERIC_PATTERNS: list[tuple[str, re.Pattern, callable]] = [
    ("age", re.compile(r"\bage\s+" + NUM + r"\s+years?\s+or\s+older\b", re.I),
     lambda m: _threshold("age", ">=", _num(m.group(1)), "years")),
    ("hba1c_between", re.compile(r"\bHbA1c\s+between\s+" + NUM + r"\s*%\s+and\s+" + NUM + r"\s*%", re.I),
     lambda m: _between("hba1c", _num(m.group(1)), _num(m.group(2)), "%")),
    ("hba1c_gt", re.compile(r"\bHbA1c\s+(?:greater than|above|more than)\s+" + NUM + r"\s*%", re.I),
     lambda m: _threshold("hba1c", ">", _num(m.group(1)), "%")),
    ("hba1c_lt", re.compile(r"\bHbA1c\s+(?:less than|below|under)\s+" + NUM + r"\s*%", re.I),
     lambda m: _threshold("hba1c", "<", _num(m.group(1)), "%")),
    ("hba1c_ge", re.compile(r"\bHbA1c\s+(?:of\s+)?at least\s+" + NUM + r"\s*%", re.I),
     lambda m: _threshold("hba1c", ">=", _num(m.group(1)), "%")),
    ("egfr_between", re.compile(r"\beGFR\)?\s+(?:of\s+)?between\s+" + NUM + r"\s+and\s+" + NUM, re.I),
     lambda m: _between("egfr", _num(m.group(1)), _num(m.group(2)), "mL/min/1.73 m2")),
    ("egfr_ge", re.compile(r"\beGFR\)?\s+(?:of\s+)?(?:at least|greater than or equal to|>=)\s+" + NUM, re.I),
     lambda m: _threshold("egfr", ">=", _num(m.group(1)), "mL/min/1.73 m2")),
    ("egfr_lt", re.compile(r"\beGFR\)?\s+(?:of\s+)?(?:less than|below|under|<)\s+" + NUM, re.I),
     lambda m: _threshold("egfr", "<", _num(m.group(1)), "mL/min/1.73 m2")),
    ("bmi_between", re.compile(r"\bBMI\)?\s+(?:of\s+)?between\s+" + NUM + r"\s+and\s+" + NUM, re.I),
     lambda m: _between("bmi", _num(m.group(1)), _num(m.group(2)), "kg/m2")),
    ("bmi_ge", re.compile(r"\bBMI\)?\s+(?:of\s+)?(?:at least|>=)\s+" + NUM, re.I),
     lambda m: _threshold("bmi", ">=", _num(m.group(1)), "kg/m2")),
    ("lvef_le", re.compile(r"\bLVEF\)?\s+(?:of\s+)?(?:at most|less than or equal to|<=)\s+" + NUM + r"\s*%", re.I),
     lambda m: _threshold("lvef", "<=", _num(m.group(1)), "%")),
    ("lvef_ge", re.compile(r"\bLVEF\)?\s+(?:of\s+)?(?:at least|>=)\s+" + NUM + r"\s*%", re.I),
     lambda m: _threshold("lvef", ">=", _num(m.group(1)), "%")),
    ("fev1_between", re.compile(r"\bFEV1\b[^.]*?\bbetween\s+" + NUM + r"\s*%\s+and\s+" + NUM + r"\s*%", re.I),
     lambda m: _between("fev1_percent", _num(m.group(1)), _num(m.group(2)), "%")),
    ("uacr_ge", re.compile(r"\b(?:UACR|urine albumin-to-creatinine ratio)\)?\s+(?:of\s+)?(?:at least|>=)\s+" + NUM, re.I),
     lambda m: _threshold("uacr", ">=", _num(m.group(1)), "mg/g")),
    ("pack_years", re.compile(r"at least\s+" + NUM + r"\s+pack-years?", re.I),
     lambda m: _threshold("pack_years", ">=", _num(m.group(1)), "pack-years")),
    ("ecog", re.compile(r"\bECOG\)?\s+performance status(?:\s+score)?\s+of\s+(\d+)\s+or\s+less", re.I),
     lambda m: _threshold("ecog", "<=", _num(m.group(1)), "score")),
    ("life_expectancy", re.compile(r"\blife expectancy of at least\s+" + NUM + r"\s+months", re.I),
     lambda m: _threshold("life_expectancy_months", ">=", _num(m.group(1)), "months")),
    ("metformin", re.compile(r"\bmetformin for at least\s+" + NUM + r"\s+weeks", re.I),
     lambda m: _threshold("metformin_weeks", ">=", _num(m.group(1)), "weeks")),
    ("beta_blocker", re.compile(r"\bbeta-blocker for at least\s+" + NUM + r"\s+weeks", re.I),
     lambda m: _threshold("beta_blocker_weeks", ">=", _num(m.group(1)), "weeks")),
]

DIAGNOSIS_RE = re.compile(r"\bdiagnosis of ([^.;]+?)(?:\s+(?:at|before|for)\b|[.;]|$)", re.I)

BOOL_PATTERNS: list[tuple[re.Pattern, str, object]] = [
    (re.compile(r"\b(?:willing and able to provide written informed consent|able to provide written informed consent)\b", re.I), "consent_capable", True),
    (re.compile(r"\btype 1 diabetes\b", re.I), "diabetes_type", "type 1 diabetes"),
    (re.compile(r"\bpregnan(?:cy|t)\b", re.I), "pregnant", True),
    (re.compile(r"\bhistory of pancreatitis\b", re.I), "pancreatitis_history", True),
    (re.compile(r"\bcurrent use of insulin\b", re.I), "insulin_use", True),
    (re.compile(r"\ballergy to the study drug\b", re.I), "study_drug_allergy", True),
    (re.compile(r"\bmedullary thyroid carcinoma\b", re.I), "medullary_thyroid_cancer", True),
    (re.compile(r"\bhospitalization for heart failure within the past\s+\d+\s+days\b", re.I), "hf_hospitalization_recent", True),
    (re.compile(r"\bsevere aortic stenosis\b", re.I), "severe_aortic_stenosis", True),
    (re.compile(r"\bmeasurable disease\b", re.I), "measurable_disease", True),
    (re.compile(r"\bactive brain metastases\b", re.I), "active_brain_mets", True),
    (re.compile(r"\borgan transplant\b", re.I), "organ_transplant", True),
    (re.compile(r"\binterstitial lung disease\b", re.I), "interstitial_lung_disease", True),
    (re.compile(r"\blong-term oxygen therapy\b", re.I), "oxygen_use", True),
    (re.compile(r"\bhistory of asthma\b", re.I), "asthma_history", True),
    (re.compile(r"\bCOPD exacerbation within the past\s+\d+\s+weeks?\b", re.I), "recent_copd_exacerbation", True),
    (re.compile(r"\balpha-1 antitrypsin deficiency\b", re.I), "alpha1_deficiency", True),
    (re.compile(r"\bchronic dialysis\b", re.I), "dialysis", True),
    (re.compile(r"\bkidney transplant\b", re.I), "kidney_transplant", True),
    (re.compile(r"\bchronic immunosuppressive therapy\b", re.I), "immunosuppression", True),
]


def parse_structured(text: str) -> dict | None:
    """Turn an eligibility sentence into a structured check when possible."""
    diagnosis = DIAGNOSIS_RE.search(text)
    if diagnosis:
        value = clean_space(diagnosis.group(1)).lower()
        if value:
            return {"field": "diagnosis", "op": "==", "value": value}
    for _, pattern, builder in NUMERIC_PATTERNS:
        match = pattern.search(text)
        if match:
            return builder(match)
    for pattern, field_name, value in BOOL_PATTERNS:
        if pattern.search(text):
            return {"field": field_name, "op": "==", "value": value}
    return None


# ---------------------------------------------------------------------------
# Visit timing
# ---------------------------------------------------------------------------

def parse_timing(timing: str) -> tuple[int | None, int | None]:
    """Parse a day window such as 'Day -14 to -7' or 'Day 28 ± 3'."""
    value = clean_space(timing).replace("+/-", "±")
    match = re.match(r"Day\s*(-?\d+)\s*(?:to|through)\s*(-?\d+)", value, re.I)
    if match:
        return int(match.group(1)), int(match.group(2))
    match = re.match(r"Day\s*(-?\d+)\s*±\s*(\d+)", value, re.I)
    if match:
        center, spread = int(match.group(1)), int(match.group(2))
        return center - spread, center + spread
    match = re.match(r"Day\s*(-?\d+)\s*$", value, re.I)
    if match:
        day = int(match.group(1))
        return day, day
    return None, None


# ---------------------------------------------------------------------------
# Section extractors
# ---------------------------------------------------------------------------

def _extract_endpoints(section: dict) -> list[ExtractedRule]:
    rules: list[ExtractedRule] = []
    items = _collect_items(section["lines"], ENDPOINT_RE)
    for index, (match, text) in enumerate(items, start=1):
        category = match.group(1).lower()
        rules.append(
            ExtractedRule(
                code=f"EP{index}",
                type="endpoint",
                subtype=category,
                text=text,
                structured={"category": category},
                page=section["page"],
                quote=text,
                section=section["title"],
                confidence=0.96,
            )
        )
    return rules


def _extract_eligibility(section: dict) -> list[ExtractedRule]:
    rules: list[ExtractedRule] = []
    items = _collect_items(section["lines"], ELIGIBILITY_RE, ELIGIBILITY_STOP_RE)
    for match, text in items:
        if match.group("prefix"):
            prefix = match.group("prefix").upper()
            number = int(match.group("num"))
        else:
            prefix = "I" if match.group("word").lower() == "inclusion" else "E"
            number = int(match.group("num2"))
        kind = "inclusion" if prefix == "I" else "exclusion"
        structured = parse_structured(text)
        needs_review = structured is None
        rules.append(
            ExtractedRule(
                code=f"{prefix}{number}",
                type=kind,
                subtype=None,
                text=text,
                structured=structured,
                page=section["page"],
                quote=text,
                section=section["title"],
                confidence=0.95 if structured is not None else 0.60,
                needs_review=needs_review,
                review_reason=(
                    "Needs human judgment: this criterion is not machine-checkable."
                    if needs_review
                    else None
                ),
            )
        )
    return rules


def _extract_visits(section: dict) -> list[ExtractedRule]:
    rules: list[ExtractedRule] = []
    items = _collect_items(section["lines"], VISIT_RE)
    for match, text in items:
        number = int(match.group(1))
        name = clean_space(match.group(2))
        timing = clean_space(match.group(3)).replace("+/-", "±").replace("+ / -", "±")
        assessment_text = clean_space(text)
        assessments = [part.strip().rstrip(".") for part in assessment_text.split(";") if part.strip()]
        day_start, day_end = parse_timing(timing)
        structured = {
            "visit_number": number,
            "name": name,
            "timing": timing,
            "assessments": assessments,
            "day_start": day_start,
            "day_end": day_end,
        }
        visit_text = f"Visit {number} — {name} ({timing}): {'; '.join(assessments)}."
        rules.append(
            ExtractedRule(
                code=f"V{number}",
                type="visit",
                subtype=None,
                text=visit_text,
                structured=structured,
                page=section["page"],
                quote=visit_text,
                section=section["title"],
                confidence=0.95,
            )
        )
    return rules


def _extract_numbered(section: dict, pattern: re.Pattern, code_prefix: str, rule_type: str, confidence: float) -> list[ExtractedRule]:
    rules: list[ExtractedRule] = []
    stop_re = DATA_RE if rule_type == "safety" else SAFETY_RE if rule_type == "data" else None
    items = _collect_items(section["lines"], pattern, stop_re)
    for match, text in items:
        number = int(match.group(1))
        rules.append(
            ExtractedRule(
                code=f"{code_prefix}{number}",
                type=rule_type,
                subtype=None,
                text=text,
                structured={"rule_number": number},
                page=section["page"],
                quote=text,
                section=section["title"],
                confidence=confidence,
            )
        )
    return rules


def extract_protocol(pages: list[str]) -> Extraction:
    """Extract all supported rule types from the page texts of one PDF."""
    meta = _parse_meta(pages)
    sections = _collect_sections(pages)
    rules: list[ExtractedRule] = []
    for section in sections:
        key = section["key"]
        if key == "endpoints":
            rules.extend(_extract_endpoints(section))
        elif key == "eligibility":
            rules.extend(_extract_eligibility(section))
        elif key == "visits":
            rules.extend(_extract_visits(section))
        elif key == "safety":
            rules.extend(_extract_numbered(section, SAFETY_RE, "S", "safety", 0.94))
            if "DATA" in section["title"].upper():
                rules.extend(_extract_numbered(section, DATA_RE, "D", "data", 0.93))
        elif key == "data":
            rules.extend(_extract_numbered(section, DATA_RE, "D", "data", 0.93))
    rules.sort(key=lambda rule: (rule.page, _type_order(rule.type), _code_order(rule.code)))
    return Extraction(meta=meta, rules=rules, sections=[{"title": s["title"], "key": s["key"], "page": s["page"]} for s in sections])


def _type_order(rule_type: str) -> int:
    return {"endpoint": 0, "inclusion": 1, "exclusion": 2, "visit": 3, "safety": 4, "data": 5}.get(rule_type, 9)


def _code_order(code: str) -> tuple:
    match = re.match(r"([A-Z]+)(\d+)", code)
    if match:
        return (match.group(1), int(match.group(2)))
    return (code, 0)


def make_normalized(text: str) -> str:
    """Normalized rule text stored with each rule."""
    return normalize_for_match(text)
