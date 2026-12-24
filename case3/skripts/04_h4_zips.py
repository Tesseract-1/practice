# -*- coding: utf-8 -*-
"""H4: zip-логи — user_id из имени архива (v2)."""
import re, json, zipfile
from common import *

# Архивы с клиентскими логами
zips = sorted(LOGS.rglob("*.zip"))
print(f"[H4 zip] total={len(zips)}")

# Ключевые слова ошибок и лимитов. Шаблон широкий, так что это грубая оценка
pat_kw = re.compile(r"error|exception|limit|429|too many", re.I)

matches = 0
zip_err = 0
users_hit = set()
per_user_matches = {}

# user_id берём из цифр в имени архива, распаковывать на диск не нужно
for i, zp in enumerate(zips, 1):
    uid = re.sub(r"[^\d]", "", zp.stem) or zp.stem
    user_matches = 0
    try:
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                if not name.lower().endswith((".log", ".txt", ".json", ".csv")):
                    continue
                with z.open(name) as f:
                    text = f.read().decode("utf-8", errors="ignore")
                user_matches += len(pat_kw.findall(text))
        matches += user_matches
        if user_matches > 0:
            users_hit.add(uid)
            per_user_matches[uid] = user_matches
    except Exception:
        zip_err += 1
    if i % 100 == 0 or i == len(zips):
        print(f"  [{i}/{len(zips)}] matches={matches}, users_with_match={len(users_hit)}, err={zip_err}", flush=True)

# Проверяем, сколько пользователей с совпадениями есть среди забаненных
ub, _ = read_csv("*user_blocks*", cols=COLS["user_blocks"], usecols=["user_id"])
blocked = set(ub["user_id"].dropna().astype(str))
overlap = users_hit & blocked

res = {
    "zip_total": int(len(zips)),
    "matches": int(matches),
    "users_with_matches": int(len(users_hit)),
    "zip_errors": int(zip_err),
    "overlap_with_blocks": int(len(overlap)),
    "overlap_user_ids": sorted(overlap)[:20],
    "top_users_by_matches": sorted(per_user_matches.items(), key=lambda x: -x[1])[:10],
}
print(json.dumps(res, ensure_ascii=False, indent=2))
with open(OUT / "04_h4_zips.json", "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=2)