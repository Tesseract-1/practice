# -*- coding: utf-8 -*-
"""H3: trial → paid."""
import json
import pandas as pd
from common import *

# Загружаем заказы и приводим даты, флаг триала и статус к нормальному виду
ord_df, _ = read_csv("*orders*", cols=COLS["orders"],
                     usecols=["order_uuid","user_id","product_id","amount",
                              "status","created_at","paid_at","is_trial","provider_id"])
ord_df["created_at"] = to_dt(ord_df["created_at"])
ord_df["paid_at"]    = to_dt(ord_df["paid_at"])
ord_df["is_trial_b"] = ord_df["is_trial"].str.lower().isin(["t","true","1"])
ord_df["status_c"]   = ord_df["status"].str.lower()

# Дальше считаем только по оплаченным заказам
status_dist = ord_df["status_c"].value_counts().to_dict()
paid = ord_df[ord_df["status_c"] == "paid"]

# Конверсия: кто брал триал и ещё платил за обычный тариф
trial_users = set(paid.loc[paid["is_trial_b"], "user_id"].dropna())
paid_non_trial = paid[~paid["is_trial_b"]]
conv_users = trial_users & set(paid_non_trial["user_id"].dropna())

# Сколько дней прошло от первого триала до первой обычной оплаты.
# Берём только тех, у кого оплата была после триала
first_trial = (paid[paid["is_trial_b"]].sort_values("created_at")
               .groupby("user_id")["created_at"].min())
first_paid  = (paid_non_trial.sort_values("created_at")
               .groupby("user_id")["created_at"].min())
j = pd.concat([first_trial.rename("t_trial"), first_paid.rename("t_paid")], axis=1).dropna()
j = j[j["t_paid"] > j["t_trial"]]
delta_days = (j["t_paid"] - j["t_trial"]).dt.total_seconds() / 86400.0

# По подпискам проверяем, сколько реально длится триал
sub_df, _ = read_csv("*subscribe*", cols=COLS["subscribe"],
                     usecols=["id","user_id","product_id","expire_at","started_at","order_id"])
sub_df["started_at"] = to_dt(sub_df["started_at"])
sub_df["expire_at"]  = to_dt(sub_df["expire_at"])
m = sub_df.merge(ord_df[["order_uuid","user_id","is_trial_b","status_c"]],
                 left_on="order_id", right_on="order_uuid", how="left")
trial_subs = m[m["is_trial_b"] == True]
dur_h = (trial_subs["expire_at"] - trial_subs["started_at"]).dt.total_seconds() / 3600.0

# Собираем метрики и пишем в json
res = {
    "orders_rows": int(len(ord_df)),
    "status_dist": {str(k): int(v) for k, v in status_dist.items()},
    "paid": int(len(paid)),
    "trial_share_among_paid": float(paid["is_trial_b"].mean()) if len(paid) else None,
    "trial_users": int(len(trial_users)),
    "conv_users": int(len(conv_users)),
    "conv_share": float(len(conv_users) / max(len(trial_users), 1)),
    "median_days_trial_to_paid": float(delta_days.median()) if len(delta_days) else None,
    "n_delta": int(len(delta_days)),
    "subscribe_trial_subs": int(len(trial_subs)),
    "median_trial_hours": float(dur_h.median()) if len(dur_h) else None,
}
print(json.dumps(res, ensure_ascii=False, indent=2))
with open(OUT / "02_h3_trial.json", "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=2)