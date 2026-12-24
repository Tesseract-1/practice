# -*- coding: utf-8 -*-
"""H5: платёжная воронка по провайдерам + free_pool. v2 — автоопределение колонок."""
import json
import pandas as pd
from common import *

# Структуру таблицы провайдеров точно не знаем, поэтому колонки с id и названием
# определяем по содержимому
pp_raw, _ = read_csv("*payment_providers*")
print(f"[H5] payment_providers columns = {list(pp_raw.columns)}")

id_col = None
for c in pp_raw.columns:
    v = pp_raw[c].astype(str).str.strip()
    if v.str.match(r"^[\w\-]+$").mean() > 0.9 and v.nunique() == len(v):
        id_col = c
        break
if id_col is None:
    id_col = pp_raw.columns[0]

name_col = None
for c in pp_raw.columns:
    if c == id_col: continue
    v = pp_raw[c].astype(str).str.strip()
    if v.str.contains(r"[A-Za-zА-Яа-я]").mean() > 0.5 and v.str.len().mean() > 2:
        name_col = c
        break
print(f"[H5] id_col={id_col!r}, name_col={name_col!r}")
print(pp_raw[[id_col] + ([name_col] if name_col else [])].to_string(index=False))

prov_names = {}
if name_col:
    prov_names = dict(zip(pp_raw[id_col].astype(str), pp_raw[name_col]))

# Статусы заказов по провайдерам, отдельно триал и обычные
ord_df, _ = read_csv("*orders*", cols=COLS["orders"],
                     usecols=["order_uuid","user_id","provider_id","status","is_trial","created_at"])
ord_df["is_trial_b"] = ord_df["is_trial"].str.lower().isin(["t","true","1"])
ord_df["status_c"]   = ord_df["status"].str.lower()

by_prov = (ord_df.groupby(["provider_id","is_trial_b","status_c"])
                  .size().unstack(fill_value=0).reset_index())
for st in ("paid","failed","pending"):
    if st not in by_prov.columns:
        by_prov[st] = 0
by_prov["total"] = by_prov[["paid","failed","pending"]].sum(axis=1)
for st in ("paid","failed","pending"):
    by_prov[f"{st}_share_%"] = (by_prov[st] / by_prov["total"].replace(0, pd.NA) * 100).round(1)
by_prov["provider_name"] = by_prov["provider_id"].map(prov_names).fillna("Не указан")

print("\n[H5] by provider:")
print(by_prov.to_string(index=False))

# Считаем, что первая булева колонка в nodes это признак free_pool (стоит проверить по структуре БД)
nodes_raw, _ = read_csv("*nodes*")
print(f"\n[H5] nodes columns = {list(nodes_raw.columns)}")

bool_cols = []
for c in nodes_raw.columns:
    v = nodes_raw[c].astype(str).str.strip().str.lower()
    share = v.isin(["t","f","true","false"]).mean()
    if share > 0.5:
        bool_cols.append((c, share, int((v.isin(["t","true","1"])).sum())))
print(f"[H5] boolean candidate cols = {bool_cols}")

if bool_cols:
    free_pool_col = bool_cols[0][0]
    free_pool_ids = set(nodes_raw.loc[
        nodes_raw[free_pool_col].astype(str).str.strip().str.lower().isin(["t","true","1"]),
        nodes_raw.columns[0]
    ].dropna())
else:
    free_pool_col = None
    free_pool_ids = set()
    print("[H5] ! free_pool колонка не найдена — free_pool будет 0")

nodes_total = len(nodes_raw)

# Доля подключений без подписки по всем логам
log_files = sorted([p for p in DB.rglob("*user_connection_logs*")
                    if p.is_file() and "db_structure" not in p.parts])
total_conn, no_sub_conn = 0, 0
for lf in log_files:
    for chunk in pd.read_csv(lf, sep=";", header=None,
                             names=["id","user_id","node_id","subscribe_id","created_at"],
                             usecols=["subscribe_id"],
                             dtype=str, keep_default_na=False, na_values=[""],
                             chunksize=1_000_000, low_memory=False):
        total_conn += len(chunk)
        no_sub_conn += int(chunk["subscribe_id"].isna().sum())

# Сохраняем всё в json
res = {
    "by_provider": by_prov.to_dict(orient="records"),
    "free_pool_col": free_pool_col,
    "free_pool_nodes": int(len(free_pool_ids)),
    "nodes_total": int(nodes_total),
    "free_pool_share_%": round(len(free_pool_ids) / max(nodes_total, 1) * 100, 1),
    "conn_total": int(total_conn),
    "conn_no_sub": int(no_sub_conn),
    "conn_no_sub_share_%": round(no_sub_conn / max(total_conn, 1) * 100, 1) if total_conn else None,
}
print("\n[H5] RESULT:")
print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
with open(OUT / "05_h5_payments.json", "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=2, default=str)