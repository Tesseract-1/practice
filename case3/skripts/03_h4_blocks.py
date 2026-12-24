# -*- coding: utf-8 -*-
"""H4: user_blocks + коннекты в окне 30 мин до бана."""
import json
import pandas as pd
from common import *

# Загружаем блокировки и список забаненных пользователей
ub, _ = read_csv("*user_blocks*", cols=COLS["user_blocks"],
                 usecols=["id","user_id","blocked_at","unblocked_at","reason","type"])
ub["blocked_at"] = to_dt(ub["blocked_at"])
ub = ub.dropna(subset=["user_id","blocked_at"])
blocked_users = set(ub["user_id"].astype(str))

print(f"[H4] blocks={len(ub)}, unique_users={len(blocked_users)}")
print(f"[H4] reasons={ub['reason'].value_counts().head(5).to_dict()}")

# Логи подключений разбиты на несколько файлов
log_files = sorted([p for p in DB.rglob("*user_connection_logs*")
                    if p.is_file() and "db_structure" not in p.parts])
print(f"[H4] log_files={len(log_files)}")

# Файлы большие, поэтому читаем кусками по миллиону строк
# и сразу оставляем только забаненных
ub_small = ub[["id","user_id","blocked_at"]].rename(columns={"id":"id_b"})
per_block, total_rows = [], 0
for lf in log_files:
    kept = 0
    for chunk in pd.read_csv(lf, sep=";", header=None,
                             names=["id","user_id","node_id","subscribe_id","created_at"],
                             usecols=["user_id","node_id","created_at"],
                             dtype=str, keep_default_na=False, na_values=[""],
                             chunksize=1_000_000, low_memory=False):
        total_rows += len(chunk)
        chunk = chunk[chunk["user_id"].isin(blocked_users)]
        kept += len(chunk)
        if chunk.empty: continue
        chunk["created_at"] = to_dt(chunk["created_at"])
        chunk = chunk.dropna(subset=["created_at"])
        # Оставляем подключения за 30 минут до бана
        j = chunk.merge(ub_small, on="user_id", how="inner")
        j["delta_s"] = (j["blocked_at"] - j["created_at"]).dt.total_seconds()
        win = j[(j["delta_s"] >= 0) & (j["delta_s"] <= 1800)]
        if len(win):
            per_block.append(win.groupby("id_b").agg(
                conns_30m=("created_at","size"),
                nodes_30m=("node_id","nunique"),
            ))
    print(f"  {lf.name}: kept_for_blocked={kept}")

# Итоги. Медианы заполняются, только если в окно хоть что-то попало
res = {
    "total_blocks": int(len(ub)),
    "unique_blocked_users": int(len(blocked_users)),
    "total_rows_scanned": int(total_rows),
    "blocks_with_conns_30m": int(len(per_block)),
    "median_conns_30m": None,
    "p95_conns_30m": None,
    "median_nodes_30m": None,
}
if per_block:
    agg = pd.concat(per_block).groupby(level=0).agg(
        conns_30m=("conns_30m","sum"),
        nodes_30m=("nodes_30m","max"),
    )
    res["blocks_with_conns_30m"] = int(len(agg))
    res["median_conns_30m"] = float(agg["conns_30m"].median())
    res["p95_conns_30m"] = float(agg["conns_30m"].quantile(0.95))
    res["median_nodes_30m"] = float(agg["nodes_30m"].median())

print(json.dumps(res, ensure_ascii=False, indent=2))
with open(OUT / "03_h4_blocks.json", "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=2)