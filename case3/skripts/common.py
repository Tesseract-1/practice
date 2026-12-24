# -*- coding: utf-8 -*-
import os, re, json, fnmatch
from pathlib import Path
import pandas as pd

# Общие пути: где лежит дамп, логи и куда складываем результаты
BASE = Path(__file__).resolve().parent.parent
DB   = BASE / "db" / "db"
LOGS = DB / "logs"
OUT  = BASE / "out"
OUT.mkdir(exist_ok=True)

# Один раз обходим папку с БД и запоминаем файлы, чтобы не искать их заново
_IDX = None
def _index():
    global _IDX
    if _IDX is not None: return _IDX
    idx = {}
    for p in DB.rglob("*"):
        if not p.is_file(): continue
        if "db_structure" in p.parts or "logs" in p.parts: continue
        stem = p.stem if p.suffix.lower() == ".csv" else p.name
        idx.setdefault(stem, []).append(p)
    _IDX = idx
    return idx

# Ищем таблицу по маске имени. Если точного совпадения нет, ищем по подстроке
def find_csv(mask):
    m = mask.lower()
    hits = []
    for stem, paths in _index().items():
        if fnmatch.fnmatch(stem.lower(), m) or fnmatch.fnmatch(stem.lower(), m + ".csv"):
            hits.extend(paths)
    if not hits:
        sub = m.strip("*")
        for stem, paths in _index().items():
            if sub in stem.lower(): hits.extend(paths)
    if not hits: raise FileNotFoundError(f"CSV не найден: {mask}")
    hits.sort(key=lambda p: (len(p.parts), str(p)))
    return str(hits[0])

# Считаем колонки по первой строке, заголовков в выгрузке нет
def _first_line_cols(path: str) -> int:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        line = f.readline().rstrip("\r\n")
    return len(line.split(";"))

# Читаем всё как строки и подгоняем список имён под реальное число колонок
def read_csv(mask, cols=None, usecols=None, chunksize=None):
    """Устойчивое чтение CSV: header=None, авто-паддинг/обрезка колонок."""
    path = find_csv(mask)
    n = _first_line_cols(path)
    if cols is None:
        names = [f"c{i}" for i in range(n)]
    else:
        names = list(cols)
        if len(names) < n:
            names += [f"c{i}" for i in range(len(names), n)]
        elif len(names) > n:
            names = names[:n]

    uc = None
    if usecols is not None:
        if all(isinstance(u, int) for u in usecols):
            uc = [u for u in usecols if 0 <= u < n]
        else:
            uc = [u for u in usecols if u in names]
            if not uc:
                uc = None

    kw = dict(sep=";", header=None, names=names, usecols=uc,
              dtype=str, keep_default_na=False, na_values=[""],
              low_memory=False)
    if chunksize:
        return pd.read_csv(path, chunksize=chunksize, **kw), path
    return pd.read_csv(path, **kw), path

# Приводим даты к одному виду (UTC без таймзоны), кривые значения станут NaT
def to_dt(s):
    return pd.to_datetime(s, errors="coerce", utc=True, format="mixed").dt.tz_localize(None)

# Локальные и служебные адреса для поиска мультиаккаунтов не нужны
def is_private_ip(ip):
    if not ip: return True
    if ip.startswith(("10.", "127.", "192.168.", "169.254.", "0.")): return True
    m = re.match(r"^172\.(\d+)\.", ip)
    return bool(m and 16 <= int(m.group(1)) <= 31)

# Названия колонок по таблицам, f3, f4 и т.п. это поля, которые нам не нужны или непонятны
COLS = {
    "devices": ["device_uuid","user_id","f3","f4","f5","f6","created_at","f8","f9","f10","f11","f12"],
    "external_accounts": ["id","external_id","provider","user_id","created_at","meta"],
    "sessions": ["session_uuid","user_id","device_uuid","f4","created_at","f6","ip","user_agent","expires_at"],
    "orders": ["order_uuid","user_id","product_id","amount","status","created_at","paid_at","f8","is_trial","f10","provider_id"],
    "subscribe": ["id","user_id","product_id","expire_at","started_at","order_id","f7","f8","f9","f10","f11"],
    "user_blocks": ["id","user_id","blocked_at","unblocked_at","reason","type"],
    "nodes": ["uuid","uuid2","location_id","f","t","created_at","ip","f2"],
    "payment_providers": ["id","name","f3","f4","f5"],
    "saved_payment_methods": ["id","user_id","pm_id","f4","created_at","updated_at","card_json","provider_id"],
}

SERVER_PREFIXES = ("45.10.240.", "45.10.", "172.18.")
