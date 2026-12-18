"""Bounded, deterministic agents for offline inspection triage."""
import re

GUIDES = [
    {"id": "G01", "title": "Surface crack review", "tags": "crack linear fracture line",
     "text": "Review elongated dark marks against a reference image. Request a qualified visual inspection before assigning a cause."},
    {"id": "G02", "title": "Pitting review", "tags": "pit pitting spot circular corrosion",
     "text": "Review compact dark regions for possible pitting or contamination. Confirm with a qualified inspection."},
    {"id": "G03", "title": "General image review", "tags": "unknown surface image normal general",
     "text": "Check image quality and compare with a known-good reference. Escalate uncertain findings to a human reviewer."},
]


def detect(rows, threshold=35):
    """Find dark connected regions against the image median.

    This intentionally simple baseline works best on uniform backgrounds.
    """
    height, width = len(rows), len(rows[0])
    histogram = [0] * 256
    for row in rows:
        for value in row:
            histogram[value] += 1
    count, background = 0, 0
    for value, frequency in enumerate(histogram):
        count += frequency
        if count >= (width * height + 1) // 2:
            background = value
            break
    active = {(x, y) for y, row in enumerate(rows) for x, v in enumerate(row)
              if v < background - threshold}
    findings = []
    while active:
        start = active.pop()
        stack, region = [start], [start]
        while stack:
            x, y = stack.pop()
            for neighbor in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
                if neighbor in active:
                    active.remove(neighbor)
                    stack.append(neighbor)
                    region.append(neighbor)
        if len(region) < 8:
            continue
        xs, ys = zip(*region)
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        w, h = x1 - x0 + 1, y1 - y0 + 1
        kind = "crack" if max(w, h) / min(w, h) >= 2.5 else "spot"
        contrast = background - sum(rows[y][x] for x, y in region) / len(region)
        findings.append({"kind": kind, "box": [x0, y0, w, h], "area": len(region),
                         "contrast": round(contrast, 1)})
    findings.sort(key=lambda f: (-f["area"], f["box"]))
    return findings[:100]


def retrieve(findings):
    terms = set(re.findall(r"\w+", " ".join(f["kind"] for f in findings)))
    ranked = sorted(((len(terms & set(g["tags"].split())), g) for g in GUIDES),
                    key=lambda pair: (-pair[0], pair[1]["id"]))
    matches = [g for score, g in ranked if score]
    return matches or [GUIDES[2]]


def inspect(rows):
    trace = []
    findings = detect(rows)
    trace.append({"agent": "vision", "summary": f"Found {len(findings)} candidate regions"})
    guides = retrieve(findings)
    trace.append({"agent": "knowledge", "summary": "Retrieved " + ", ".join(g["id"] for g in guides)})
    report = {
        "summary": f"{len(findings)} candidate region(s) require review." if findings
                   else "No candidate regions found by the baseline.",
        "findings": findings,
        "references": [{"id": g["id"], "title": g["title"], "text": g["text"]} for g in guides],
        "review_required": True,
    }
    trace.append({"agent": "report", "summary": "Prepared evidence and queued human review"})
    return {"width": len(rows[0]), "height": len(rows), "report": report, "trace": trace}
