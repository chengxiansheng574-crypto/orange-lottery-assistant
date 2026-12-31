#!/usr/bin/env python3
"""Generate Pro redemption codes for Orange Lottery Assistant.

Plaintext codes are written ONLY to the private output file you choose.
The public site receives SHA-256 hashes (data/pro-codes.json), never the
codes themselves. Codes carry ~80 bits of entropy, so the public hash
list cannot feasibly be brute-forced.

Usage:
  python3 scripts/generate_codes.py --month 10 --year 5 \
      --private-out ~/workspace/your_files/orange-lottery-pro-codes/codes.txt

Re-running appends new hashes to data/pro-codes.json and new plaintext
codes to the private file. Never commit the private file to GitHub.
"""
import argparse
import hashlib
import json
import secrets
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_JSON = ROOT / "data" / "pro-codes.json"
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no easily-confused chars


def make_code():
    raw = "".join(secrets.choice(ALPHABET) for _ in range(16))
    return "ORANGE-" + "-".join(raw[i : i + 4] for i in range(0, 16, 4))


def code_hash(code):
    normalized = code.strip().upper().replace(" ", "")
    return hashlib.sha256(("orange-pro:" + normalized).encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", type=int, default=0, help="月度码数量（31天）")
    ap.add_argument("--year", type=int, default=0, help="年度码数量（366天）")
    ap.add_argument("--owner", type=int, default=0, help="站长码数量（永久全部免费，仅站长本人）")
    ap.add_argument("--private-out", required=True, help="明文兑换码保存路径（私密，勿公开）")
    args = ap.parse_args()

    try:
        public = json.loads(PUBLIC_JSON.read_text(encoding="utf-8"))
    except Exception:
        public = {"codes": []}
    known = {c["hash"] for c in public["codes"]}

    new_plain = []
    for plan, days, count in (("month", 31, args.month), ("year", 366, args.year), ("owner", 36500, args.owner)):
        for _ in range(count):
            code = make_code()
            h = code_hash(code)
            if h in known:
                continue
            known.add(h)
            public["codes"].append({"hash": h, "plan": plan, "days": days})
            new_plain.append((plan, code))

    PUBLIC_JSON.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC_JSON.write_text(json.dumps(public, ensure_ascii=False, indent=1), encoding="utf-8")

    private_path = Path(args.private_out).expanduser()
    private_path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    with private_path.open("a", encoding="utf-8") as f:
        f.write(f"\n# 生成于 {stamp}（私密文件，不要公开、不要上传 GitHub）\n")
        for plan, code in new_plain:
            label = {"month": "月度31天", "year": "年度366天", "owner": "站长专用·永久免费（勿外传）"}[plan]
            f.write(f"{label}\t{code}\n")

    print(f"generated {len(new_plain)} codes; public hashes total {len(public['codes'])}")
    print(f"private codes -> {private_path}")
    print(f"public hashes -> {PUBLIC_JSON}")


if __name__ == "__main__":
    main()
