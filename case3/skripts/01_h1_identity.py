# -*- coding: utf-8 -*-
"""H1: мультиаккаунты — devices, external, sessions IP, карты."""
import json
import pandas as pd
from common import *

res = {}

df, _ = read_csv("*devices*", cols=COLS["devices"], usecols=["device_uuid","user_id"])
df = df.dropna(subset=["device_uuid","user_id"])
# Смотрим, есть ли устройства, на которых сидит больше одного пользователя
g = df.groupby("device_uuid")["user_id"].nunique()
multi = g[g > 1]
res["devices"] = {
    "rows": int(len(df)),
    "total_uuid": int(g.size),
    "uuid_gt1_user": int(multi.size),
    "top10": {str(k): int(v) for k, v in multi.sort_values(ascending=False).head(10).items()},
}
print(f"[H1] devices: {res['devices']['uuid_gt1_user']} / {res['devices']['total_uuid']}")

df, _ = read_csv("*external_accounts*", cols=COLS["external_accounts"],
                 usecols=["external_id","provider","user_id"])
df = df.dropna(subset=["external_id","provider","user_id"])
# То же самое для внешних аккаунтов (пара провайдер + id)
g = df.groupby(["provider","external_id"])["user_id"].nunique()
multi = g[g > 1]
res["external"] = {
    "rows": int(len(df)),
    "total_keys": int(g.size),
    "key_gt1_user": int(multi.size),
    "top10": {f"{k[0]}:{k[1]}": int(v) for k, v in multi.sort_values(ascending=False).head(10).items()},
}
print(f"[H1] external: {res['external']['key_gt1_user']} / {res['external']['total_keys']}")

# Берём IP наших нод, чтобы не принять их за пользовательские
nd, _ = read_csv("*nodes*", cols=COLS["nodes"], usecols=["ip"])
node_ips = set(nd["ip"].dropna().str.strip())
df, _ = read_csv("*sessions*", cols=COLS["sessions"], usecols=["user_id","ip"])
df = df.dropna(subset=["user_id","ip"])
df["ip"] = df["ip"].str.strip()
# Убираем ноды, локальные сети и серверные подсети
df = df[~df["ip"].isin(node_ips)]
df = df[~df["ip"].map(is_private_ip)]
df = df[~df["ip"].str.startswith(SERVER_PREFIXES)]
g = df.groupby("ip")["user_id"].nunique()
multi = g[g > 1]
res["sessions"] = {
    "rows_after_filter": int(len(df)),
    "node_ips_excluded": int(len(node_ips)),
    "total_ip": int(g.size),
    "ip_gt1_user": int(multi.size),
    "top10": {str(k): int(v) for k, v in multi.sort_values(ascending=False).head(10).items()},
}
print(f"[H1] sessions: {res['sessions']['ip_gt1_user']} / {res['sessions']['total_ip']}")

df, _ = read_csv("*saved_payment_methods*", cols=COLS["saved_payment_methods"],
                 usecols=["user_id","card_json"])
df = df.dropna(subset=["user_id","card_json"])
# Карту опознаём по первым 6 и последним 4 цифрам из JSON.
# Это не уникальный отпечаток, возможны совпадения у разных людей
rows = []
for uid, cj in zip(df["user_id"], df["card_json"]):
    try:
        d = json.loads(cj)
        if d.get("last4"):
            rows.append((uid, f"{d.get('first6','')}_{d.get('last4','')}"))
    except Exception:
        pass
cards = pd.DataFrame(rows, columns=["user_id","card_fp"]).drop_duplicates()
g = cards.groupby("card_fp")["user_id"].nunique()
multi = g[g > 1]
res["cards"] = {
    "rows": int(len(cards)),
    "total_cards": int(g.size),
    "card_gt1_user": int(multi.size),
    "top10": {str(k): int(v) for k, v in multi.sort_values(ascending=False).head(10).items()},
}
print(f"[H1] cards: {res['cards']['card_gt1_user']} / {res['cards']['total_cards']}")

# Сохраняем результат для итоговой сборки
with open(OUT / "01_h1_identity.json", "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=2)