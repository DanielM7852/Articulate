"""Check every DOI in dois.txt against Crossref (metadata only; no audio or user data is sent).
Adapted from studies/phonetic_buckets/scripts/verify_citations.py.
Writes results/citation_verification.json with title, authors, year, container, volume, issue, pages.
It shows that a DOI exists and whose paper it is. It does not show that any finding quoted from the paper is right.
Rerun: .venv/bin/python studies/kp_stops/scripts/verify_citations.py      (exit code 1 if any DOI fails)"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "results" / "citation_verification.json"
res = {}
for doi in [d.strip() for d in (HERE / "dois.txt").read_text().splitlines() if d.strip()]:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    req = urllib.request.Request(url, headers={"User-Agent": "citation-check/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            m = json.load(r)["message"]
        au = m.get("author", [])
        res[doi] = {"ok": True, "title": (m.get("title") or [""])[0],
                    "authors": [a.get("family", a.get("name", "")) for a in au],
                    "year": (m.get("issued", {}).get("date-parts") or [[None]])[0][0],
                    "container": (m.get("container-title") or [""])[0], "volume": m.get("volume"),
                    "issue": m.get("issue"), "page": m.get("page")}
    except Exception as e:  # noqa: BLE001
        res[doi] = {"ok": False, "error": str(e)}
    time.sleep(0.2)
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
for d, v in res.items():
    print(d, "|", v.get("year"), "|", ", ".join(v.get("authors", [])[:4]), "|", v.get("title", v.get("error"))[:100], "|",
          v.get("container", "")[:40], v.get("volume"), v.get("issue"), v.get("page"))
print(f"{sum(v['ok'] for v in res.values())} of {len(res)} resolved")
sys.exit(0 if all(v["ok"] for v in res.values()) else 1)
