"""Verify literature-review DOIs against the Crossref public API (metadata only; nothing is uploaded).
Writes results/citation_verification.json: for each DOI, the title, authors, year and venue Crossref returns,
or an error. A citation is only used in LITERATURE_REVIEW.md if it appears here as resolved (or, for items without
a DOI, if its link was checked by hand; see the review)."""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

DOIS = [l.strip() for l in (Path(__file__).with_name("dois.txt")).read_text().splitlines()
        if l.strip() and not l.startswith("#")]
OUT = Path(__file__).resolve().parents[1] / "results" / "citation_verification.json"
UA = {"User-Agent": "research-citation-check/0.1 (generic client)"}

res = json.loads(OUT.read_text()) if OUT.exists() else {}
for doi in DOIS:
    if doi in res and "title" in res[doi]:
        continue
    try:
        req = urllib.request.Request(f"https://api.crossref.org/works/{urllib.request.quote(doi)}", headers=UA)
        m = json.load(urllib.request.urlopen(req, timeout=20))["message"]
        res[doi] = {
            "title": (m.get("title") or [""])[0],
            "authors": [f"{a.get('family', '')}, {a.get('given', '')}".strip(", ") for a in m.get("author", [])],
            "year": (m.get("issued", {}).get("date-parts") or [[None]])[0][0],
            "venue": (m.get("container-title") or [""])[0],
            "volume": m.get("volume"), "issue": m.get("issue"), "page": m.get("page"),
            "url": f"https://doi.org/{doi}",
        }
    except Exception as e:  # noqa: BLE001
        res[doi] = {"error": repr(e)}
    time.sleep(0.3)
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
for d, r in res.items():
    if d in DOIS:
        print(d, "|", r.get("year"), "|", "; ".join(r.get("authors", [])[:4]), "|", r.get("title", r.get("error")),
              "|", r.get("venue"), file=sys.stdout)
