"""Parse public FITDS Verify tables without guessing missing columns."""
import re
import unicodedata

COMPETITOR = re.compile(
    r"^\s*(\d+)\s+(.+?)\s+DIV:\s*(.+?)\s+CLASS:", re.I
)
STAGE = re.compile(r"^\s*Stage\s+(\d+[A-Z]?)\s+(.*?)\s*$", re.I)
SCHEMAS = {
    "stg factor pts a c d ded mi ns pe ot time":
        ("hit_factor", "points", "alpha", "charlie", "delta", "deduction",
         "miss", "no_shoot", "procedural", "overtime", "time_seconds"),
    "stg factor pts a c d ded mi ns pe time":
        ("hit_factor", "points", "alpha", "charlie", "delta", "deduction",
         "miss", "no_shoot", "procedural", "time_seconds"),
}
DECIMAL_FIELDS = {"hit_factor", "time_seconds"}
PENALTIES = {"deduction", "miss", "no_shoot", "procedural", "overtime"}


DIVISIONS = {
    "CLASSIC": "C", "OPEN": "O", "OPTICS": "OP", "PRODUCTION OPTICS": "PO",
    "STANDARD OPTICS": "SO", "PRODUCTION": "P", "STANDARD": "S", "REVOLVER": "R",
    "PC OPTIC": "PI", "PCC": "PC", "PCC IRON": "PCI", "PC IRON": "PCI",
    "PC OPTICS": "PCO", "PCC OPTICS": "PCO", "PISTOL CALIBER CARBINE OPTICS": "PCO",
    "MINIRIFLE OPEN": "MRO", "MINI RIFLE OPEN": "MRO",
}


def division_code(label):
    label = " ".join((label or "").upper().replace("-", " ").split())
    if not label or ":" in label or label in ("N/D", "N.D.", "UNKNOWN"):
        return "ND"
    return DIVISIONS.get(label, label)


def stage_code(value):
    return str(value).strip().upper().lstrip("0") or "0"


def name_key(name):
    normalized = unicodedata.normalize("NFKC", name).casefold()
    return tuple(sorted(re.findall(r"[^\W_]+", normalized)))


def stage_metrics(fields, values):
    if not fields:
        return None
    # FITDS templates with an OT header often leave that cell blank.
    if fields[-2:] == ("overtime", "time_seconds") and len(values) == len(fields) - 1:
        values = [*values[:-1], None, values[-1]]
    if len(fields) != len(values):
        return None
    row = {}
    for field, value in zip(fields, values):
        if value is None:
            row[field] = None
        elif field in DECIMAL_FIELDS:
            if not re.fullmatch(r"\d+(?:[.,]\d+)?", value):
                return None
            row[field] = float(value.replace(",", "."))
        else:
            if not re.fullmatch(r"-?\d+", value):
                return None
            row[field] = int(value)
    row["penalties"] = {field: row.pop(field, None) for field in sorted(PENALTIES)}
    return row


def parse_competitors(pages):
    """Read each public Verify once and preserve competitor boundaries."""
    competitors = {}
    current = None
    pending = None
    ess = False
    fields = None
    for page_number, text in enumerate(pages, 1):
        for line in text.splitlines():
            badge = re.fullmatch(r"\s*#(\d+)\s+(.+)",line)
            if badge:
                pending=badge.groups();current=None;fields=None;ess=True
                continue
            division_line=re.match(r"^\s*Division\s+(.+?)\s+Class\b",line,re.I)
            if pending and division_line:
                number,name=pending
                label=division_line[1].strip()
                key=(number,name_key(name),division_code(label))
                current=competitors.setdefault(key,{"competitor_number":number,"division":key[2],"stages":{},"unparsed_stages":set()})
                pending=None
                continue
            header = COMPETITOR.match(line)
            if header:
                ess=False
                pending=None
                number, name, division = header.groups()
                key = (number, name_key(name), division_code(division))
                current = competitors.setdefault(key, {
                    "competitor_number": number, "division": division_code(division),
                    "stages": {}, "unparsed_stages": set(),
                })
                fields = None
                continue
            if current is None:
                continue
            if re.match(r"^\s*(?:STG|Stage)\s+Factor\b", line, re.I):
                heading = " ".join(line.lower().replace(".", "").split())
                fields = SCHEMAS.get(re.sub(r"^stage ", "stg ", heading))
                continue
            stage = STAGE.match(line) or (re.fullmatch(r"\s*(\d+[A-Z]?)\s+(\d[\d.,]*\s+.*)",line) if ess else None)
            if not stage:
                continue
            stage_id, values = stage.groups()
            stage_id = stage_code(stage_id)
            result = stage_metrics(fields, values.split())
            rows = current["stages"]
            if result is None or (stage_id in rows and
                                  rows[stage_id]["metrics"] != result):
                current["unparsed_stages"].add(stage_id)
                continue
            rows[stage_id] = {"stage": stage_id, "pdf_page": page_number, "metrics": result}

    return competitors


def extract_metrics(pages, athlete):
    return competitor_reports(parse_competitors(pages), name_key(athlete))


def competitor_reports(competitors, wanted=None):
    results = []
    groups = {}
    for (_, _, division), competitor in competitors.items():
        stages = groups.setdefault(division, {})
        for stage, row in competitor["stages"].items():
            stats = stages.setdefault(stage, [0, 0])
            if division != "ND" and stage not in competitor["unparsed_stages"] and row["metrics"]["hit_factor"] is not None:
                stats[0] = max(stats[0], row["metrics"]["hit_factor"])
                stats[1] += 1
    for (_, name, division), competitor in competitors.items():
        if wanted is not None and name != wanted:
            continue
        rows = list(competitor["stages"].values())
        missing = groups[division].keys() - competitor["stages"].keys()
        for row in rows:
            stage_id = row["stage"]
            best, count = groups[division][stage_id]
            valid = (count > 1 and best > 0
                     and stage_id not in competitor["unparsed_stages"]
                     and row["metrics"]["hit_factor"] is not None)
            row["verify_benchmark"] = {
                "best_observed_hit_factor": best if valid else None,
                "percent": round(100 * row["metrics"]["hit_factor"] / best, 4)
                if valid else None,
                "competitors_parsed": count,
            }
        results.append({
            **({"name_key": name} if wanted is None else {}),
            "competitor_number": competitor["competitor_number"],
            "division": division,
            "stages": rows,
            "status": ("unavailable" if not rows else
                       "incomplete" if missing or competitor["unparsed_stages"] else "complete"),
            "missing_stages": sorted(missing),
            "unparsed_stages": sorted(competitor["unparsed_stages"]),
        })
    return results
