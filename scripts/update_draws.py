#!/usr/bin/env python3
"""Fetch recent SSQ / DLT draws from official lottery endpoints.

Runs in GitHub Actions after each draw night and writes data/draws.json.
If one source fails, the previous data for that game is kept, so the site
never goes blank because an official endpoint hiccuped.
"""
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "draws.json"
KEEP = 100
BEIJING = timezone(timedelta(hours=8))

SSQ_URL = (
    "https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/"
    "findDrawNotice?name=ssq&issueCount=100&pageNo=1&pageSize=100&systemType=PC"
)
DLT_URL = (
    "https://webapi.sporttery.cn/gateway/lottery/getHistoryPageListV1.qry"
    "?gameNo=85&provinceId=0&pageSize=100&isVerify=1&pageNo=1"
)
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}


def fetch_json(url, referer):
    req = urllib.request.Request(url, headers={**HEADERS, "Referer": referer})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_ssq(payload):
    draws = []
    for row in payload.get("result") or []:
        red = [int(x) for x in str(row["red"]).replace(" ", ",").split(",") if x]
        blue = [int(row["blue"])]
        if len(red) != 6 or len(set(red)) != 6:
            continue
        if any(n < 1 or n > 33 for n in red) or not 1 <= blue[0] <= 16:
            continue
        draws.append(
            {
                "issue": str(row["code"]),
                "date": str(row.get("date", ""))[:10],
                "main": sorted(red),
                "special": blue,
            }
        )
    return draws[:KEEP]


def parse_dlt(payload):
    rows = ((payload.get("value") or {}).get("list")) or []
    draws = []
    for row in rows:
        nums = [int(x) for x in str(row["lotteryDrawResult"]).split() if x.isdigit()]
        if len(nums) != 7:
            continue
        main, special = nums[:5], nums[5:]
        if len(set(main)) != 5 or len(set(special)) != 2:
            continue
        if any(n < 1 or n > 35 for n in main) or any(n < 1 or n > 12 for n in special):
            continue
        draws.append(
            {
                "issue": str(row["lotteryDrawNum"]),
                "date": str(row.get("lotteryDrawTime", ""))[:10],
                "main": sorted(main),
                "special": sorted(special),
            }
        )
    return draws[:KEEP]


def load_existing():
    try:
        return json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:
        return {"ssq": [], "dlt": []}


def main():
    existing = load_existing()
    result = {"ssq": existing.get("ssq", []), "dlt": existing.get("dlt", [])}
    errors = []

    try:
        ssq = parse_ssq(fetch_json(SSQ_URL, "https://www.cwl.gov.cn/ygkj/wqkjgg/ssq/"))
        if len(ssq) >= 10:
            result["ssq"] = ssq
        else:
            errors.append(f"ssq: only {len(ssq)} valid draws")
    except Exception as exc:  # keep old data, report at the end
        errors.append(f"ssq: {exc}")

    try:
        dlt = parse_dlt(fetch_json(DLT_URL, "https://www.lottery.gov.cn/kj/kjlb.html?dlt"))
        if len(dlt) >= 10:
            result["dlt"] = dlt
        else:
            errors.append(f"dlt: only {len(dlt)} valid draws")
    except Exception as exc:
        errors.append(f"dlt: {exc}")

    if not result["ssq"] or not result["dlt"]:
        print("No usable data at all; leaving existing file untouched.", errors)
        return 1

    result["updatedAt"] = datetime.now(BEIJING).strftime("%Y-%m-%d %H:%M")
    result["source"] = "中国福利彩票 / 中国体育彩票官方接口"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(
        f"ssq latest {result['ssq'][0]['issue']} ({len(result['ssq'])} draws), "
        f"dlt latest {result['dlt'][0]['issue']} ({len(result['dlt'])} draws)"
    )
    if errors:
        print("Warnings (kept previous data for those):", "; ".join(errors))
    return 0


if __name__ == "__main__":
    sys.exit(main())
