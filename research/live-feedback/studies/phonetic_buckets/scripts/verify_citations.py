"""Check every DOI in dois.txt against Crossref (metadata only; no audio or user data is sent).
Writes results/citation_verification.json with title, first author, year, container, volume, issue, pages.
Rerun: .venv/bin/python studies/phonetic_buckets/scripts/verify_citations.py"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "results" / "citation_verification.json"
res = {}
for doi in [d.strip() for d in (HERE / "dois.txt").read_text().splitlines() if d.strip()]:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    req = urllib.request.Request(url, headers={"User-Agent": "phonetic-buckets-citation-check/1.0"})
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
    print(d, "|", v.get("year"), "|", ", ".join(v.get("authors", [])[:3]), "|", v.get("title", v.get("error"))[:110], "|", v.get("container", "")[:40])
