import json
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
OUT  = BASE / "out"

# Читаем json от предыдущих шагов, если какого-то нет, пропускаем
def load(name):
    p = OUT / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

h1  = load("01_h1_identity.json")
h3  = load("02_h3_trial.json")
h4  = load("03_h4_blocks.json")
h4z = load("04_h4_zips.json")
h5  = load("05_h5_payments.json")

rows = []

def add(id, source, hypothesis, evidence, status, recommendation):
    rows.append({"id": id, "source": source, "hypothesis": hypothesis,
                 "evidence": evidence, "status": status,
                 "recommendation": recommendation})

# Повторные аккаунты: все признаки дают только косвенные сигналы
if h1:
    d, e, s, c = h1["devices"], h1["external"], h1["sessions"], h1["cards"]
    add("H1a", "task", "Повторные аккаунты: общие устройства и внешние аккаунты",
        f"устройства {d['uuid_gt1_user']}/{d['total_uuid']}, "
        f"внешние аккаунты {e['key_gt1_user']}/{e['total_keys']}",
        "Нет ответа", "Проверить, не уникальны ли эти значения в самой базе")
    add("H1b", "task", "Повторные аккаунты: общие IP-адреса",
        f"IP {s['ip_gt1_user']}/{s['total_ip']}",
        "Косвенные признаки", "Учитывать NAT и прокси, не блокировать по одному IP")
    add("H1c", "task", "Повторные аккаунты: общие банковские карты",
        f"карты {c['card_gt1_user']}/{c['total_cards']}",
        "Косвенные признаки", "Отобрать триальные аккаунты и объединить признаки")

add("H2", "task", "Лимиты 500 МБ в день и 15 ГБ в месяц не соответствуют потреблению",
    "объём трафика в использованных таблицах не найден",
    "Не проверяема", "Собирать трафик за сессию, достижение лимита и начисления за рекламу")

if h3:
    add("H3", "task", "После триала пользователи покупают обычный тариф",
        f"триал {h3['trial_users']}, оплатили тариф {h3['conv_users']} "
        f"({h3['conv_share']:.1%}), медиана {h3['median_days_trial_to_paid']:.1f} дн.",
        "Подтверждается", "Проверить автосписания по транзакциям")

# Инциденты: окно перед баном пустое, а совпадения в логах без группы сравнения
if h4:
    add("H4a", "task", "Перед блокировкой растёт число подключений",
        f"блокировок {h4['total_blocks']}, с подключениями за 30 мин: {h4['blocks_with_conns_30m']}",
        "Не подтверждена", "Проверить часовые пояса и периоды выгрузок")

if h4z:
    add("H4b", "task", "Ошибки в клиентских логах связаны с блокировками",
        f"с совпадениями {h4z['users_with_matches']} польз., "
        f"из них заблокированы {h4z['overlap_with_blocks']}",
        "Не подтверждена", "Разделить ошибки по типам и сравнить с незаблокированными")

# Свои гипотезы: платежи и бесплатные серверы
if h5:
    parts = {}
    for r in h5["by_provider"]:
        p = parts.setdefault(r["provider_name"], {"total": 0, "paid": 0, "failed": 0, "pending": 0})
        for k in p:
            p[k] += r[k]
    evidence = "; ".join(
        f"{name}: paid {p['paid'] / p['total']:.1%}, failed {p['failed'] / p['total']:.1%}, "
        f"pending {p['pending'] / p['total']:.1%}"
        for name, p in parts.items())
    add("H5", "generated", "Часть покупок теряется на этапе оплаты",
        evidence, "Подтверждается частично",
        "Проверить webhook и причины отказов")
    add("H6", "generated", "Серверы бесплатного пула перегружены",
        f"в пуле {h5['free_pool_nodes']}/{h5['nodes_total']} серверов, "
        f"подключений без подписки {h5['conn_no_sub_share_%']}%",
        "Не доказана", "Распределить подключения по серверам, сравнить задержки и ошибки")

# Итоговая таблица гипотез и общий json
df = pd.DataFrame(rows)
df.to_csv(OUT / "hypotheses.csv", index=False, encoding="utf-8-sig")
print(df.to_string(index=False))
print(f"\nСохранено: {OUT / 'hypotheses.csv'}")

final = {"h1": h1, "h3": h3, "h4": h4, "h4_zips": h4z, "generated_payments": h5}
(OUT / "final_results.json").write_text(
    json.dumps(final, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(f"Сохранено: {OUT / 'final_results.json'}")