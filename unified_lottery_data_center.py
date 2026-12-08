# -*- coding: utf-8 -*-
"""UNIFIED LOTTERY AI v2 — Data Center + Lao/Hanoi prediction dashboards."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from io import StringIO
from pathlib import Path
import re
import sys
import time

from bs4 import BeautifulSoup
import pandas as pd
import requests
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
LEGACY_DIR = APP_DIR / "legacy_engines"
DATA_DIR.mkdir(parents=True, exist_ok=True)

LAO_FILE = DATA_DIR / "history_lao.csv"
HANOI_FILE = DATA_DIR / "history_hanoi.csv"
SYNC_LOG = DATA_DIR / "sync_log.csv"
LAO_LEGACY = LEGACY_DIR / "source_history_lao_legacy.csv"
HANOI_LEGACY = LEGACY_DIR / "source_history_hanoi_legacy.csv"

SOURCES = {
    "lao": {
        "name": "หวยลาว",
        "url": "https://lotto.thaiorc.com/lao/stats/lottery-years{years}.php?pg={page}",
        "columns": ["date", "first_prize", "top_3", "top_2", "bottom_2"],
    },
    "hanoi": {
        "name": "หวยฮานอย",
        "url": "https://lotto.thaiorc.com/hanoi/stats/lottery-years{years}.php?pg={page}",
        "columns": ["date", "special", "first_prize", "top_3", "bottom_2"],
    },
}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; UnifiedLotteryAI/2.0)"}
DATE_RE = re.compile(r"\d{1,2}/\d{1,2}/\d{4}")

if LEGACY_DIR.exists() and str(LEGACY_DIR) not in sys.path:
    sys.path.insert(0, str(LEGACY_DIR))

try:
    import HANOI_AI_PROFESSIONAL_v2 as hanoi_engine
    import LAO_AI_DUAL_CORE_v5_3 as lao_engine
    ENGINE_IMPORT_ERROR = ""
except Exception as exc:
    hanoi_engine = None
    lao_engine = None
    ENGINE_IMPORT_ERROR = str(exc)

LAO_DAILY = {
    "Monday": "056787",
    "Tuesday": "657872",
    "Wednesday": "390768",
    "Thursday": "897693",
    "Friday": "305687",
    "Saturday": "7890123",
    "Sunday": "379286",
}


def lao_formula5(number: str) -> str:
    digits = list(map(int, number))
    score: Counter[int] = Counter()
    counter = Counter(digits)
    for digit, count in counter.items():
        score[digit] += count * 5
    for i in range(len(digits) - 1):
        score[(digits[i] + digits[i + 1]) % 10] += 2
    for i in range(len(digits) - 1):
        score[(digits[i] * digits[i + 1]) % 10] += 2
    for i in range(len(digits) - 1):
        score[abs(digits[i] - digits[i + 1])] += 1
    ranking = sorted(score.items(), key=lambda x: (-x[1], x[0]))
    return "".join(str(d) for d, _ in ranking[:4]).zfill(4)


def build_lao_formulas():
    def f1(n):
        a, b, c, d, e, f = map(int, n)
        v = ((a + b + c) * (d + e + f) + (a * f) + (c * e)) % 10000
        r = f"{v:04d}"
        return lao_formula5(n) if r == "0000" else r

    def f2(n):
        a, b, c, d, e, f = map(int, n)
        return f"{((a * b) + (c * d) + (e * f)) % 10000:04d}"

    def f3(n):
        return f"{(sum(map(int, n)) * 111) % 10000:04d}"

    def f4(n):
        a, b, c, d, e, f = map(int, n)
        v = ((a + b + c) * (d + e + f)) % 10000
        r = f"{v:04d}"
        return lao_formula5(n) if r == "0000" else r

    def f6(n):
        a, b, c, d, e, f = map(int, n)
        return f"{((a + c + e) * (b + d + f)) % 10000:04d}"

    def f7(n):
        a, b, c, d, e, f = map(int, n)
        return f"{((a * 10 + b) + (e * 10 + f)) % 10000:04d}"

    def f8(n):
        return f"{(sum(map(int, n)) * 123) % 10000:04d}"

    def f9(n):
        a, b, c, d, e, f = map(int, n)
        return f"{abs((a * 100 + b * 10 + c) - (d * 100 + e * 10 + f)) % 10000:04d}"

    def f10(n):
        a, b, c, d, e, f = map(int, n)
        return f"{((a * f) + (b * e) + (c * d)) % 10000:04d}"

    def f11(n):
        ds = list(map(int, n))
        vals = [f"{(ds[i] * ds[j]) % 100:02d}" for i in range(6) for j in range(i + 1, 6)]
        rank = sorted(Counter(vals).items(), key=lambda x: (-x[1], int(x[0])))
        if not rank:
            return "0000"
        return rank[0][0] * 2 if len(rank) == 1 else rank[0][0] + rank[1][0]

    def f12(n):
        _, _, _, d, e, _ = map(int, n)
        x = (d + e) % 10
        return f"{x}{(x + 1) % 10}{(x + 2) % 10}{(x + 3) % 10}"

    def f13(n):
        a, _, c, _, _, f = map(int, n)
        return f"{((a + c + f) * 9) % 10000:04d}"

    def f14(n):
        x = int(n[5])
        return f"{x}{x}{(x + 1) % 10}{(x + 1) % 10}"

    def fn(n):
        p4, p6 = int(n[3]), int(n[5])
        x = (p6 - 1) % 10
        y = (p4 + 2) % 10
        return f"{x}{y}{(y + 1) % 10}{(y + 2) % 10}"

    base_funcs = [f1, f2, f3, f4, lao_formula5, f6, f7, f8, f9, f10, f11, f12, f13, f14, fn]
    return [(f"Formula {i}", fnc) for i, fnc in enumerate(base_funcs, 1) if i < 15] + [
        ("Formula Neighbor", fn)
    ]


LAO_FORMULA_FUNCS = build_lao_formulas()


def clean_cell(v) -> str:
    if pd.isna(v):
        return ""
    s = str(v).strip()
    if re.fullmatch(r"\d+\.0", s):
        s = s[:-2]
    return s.replace(",", "").strip()


def parse_date(v):
    m = DATE_RE.search(clean_cell(v))
    if not m:
        return pd.NaT
    try:
        d, mo, y = map(int, m.group(0).split("/"))
        y = y - 543 if y >= 2400 else y
        return pd.Timestamp(year=y, month=mo, day=d)
    except Exception:
        return pd.NaT


def normalize_date(v) -> str:
    dt = parse_date(v)
    if pd.isna(dt):
        m = DATE_RE.search(clean_cell(v))
        return m.group(0) if m else ""
    return dt.strftime("%d/%m/%Y")


def normalize_number(v, width: int) -> str:
    s = clean_cell(v)
    return s.zfill(width)[-width:] if s.isdigit() else ""


def get_latest_valid_base(df: pd.DataFrame, col: str = "first_prize", width: int = 6) -> str:
    if df.empty or col not in df:
        return ""
    for val in reversed(df[col].tolist()):
        num = normalize_number(val, width)
        if len(num) == width and num.isdigit():
            return num
    return ""


def fetch_html(session: requests.Session, url: str) -> str:
    try:
        r = session.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"เชื่อมต่อแหล่งข้อมูลไม่สำเร็จ ({url}): {exc}") from exc
    r.encoding = r.apparent_encoding or r.encoding or "utf-8"
    return r.text


def _parse_rows_from_matrix(matrix: list[list[str]], kind: str) -> list[dict]:
    out: list[dict] = []
    for row in matrix:
        if len(row) < 5:
            continue
        date = normalize_date(row[0])
        if not date:
            continue
        if kind == "lao":
            out.append({
                "date": date,
                "first_prize": normalize_number(row[1], 6),
                "top_3": normalize_number(row[2], 3),
                "top_2": normalize_number(row[3], 2),
                "bottom_2": normalize_number(row[4], 2),
            })
        else:
            out.append({
                "date": date,
                "special": normalize_number(row[1], 5),
                "first_prize": normalize_number(row[2], 5),
                "top_3": normalize_number(row[3], 3),
                "bottom_2": normalize_number(row[4], 2),
            })
    return out


def table_to_records(html: str, kind: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    out: list[dict] = []
    for table in soup.find_all("table"):
        trs = table.find_all("tr")
        if len(trs) < 2:
            continue
        matrix = [[clean_cell(c.get_text(" ", strip=True)) for c in tr.find_all(["th", "td"])] for tr in trs]
        header_text = " ".join(matrix[0]) if matrix else ""
        if not matrix or not ("วันที่" in header_text or "งวด" in header_text):
            continue
        if len(matrix[0]) < 5:
            continue
        out = _parse_rows_from_matrix(matrix[1:], kind)
        if out:
            break

    if not out:
        try:
            for frame in pd.read_html(StringIO(html)):
                if frame.shape[1] < 5:
                    continue
                matrix = [[clean_cell(x) for x in r.tolist()] for _, r in frame.fillna("").astype(str).iterrows()]
                out = _parse_rows_from_matrix(matrix, kind)
                if out:
                    break
        except Exception:
            pass
    return out


def fetch_history(kind: str, years: int = 10, max_pages: int = 250) -> pd.DataFrame:
    rows: list[dict] = []
    seen = set()
    with requests.Session() as session:
        for page in range(1, max_pages + 1):
            html = fetch_html(session, SOURCES[kind]["url"].format(years=years, page=page))
            batch = table_to_records(html, kind)
            if not batch:
                break
            sig = tuple((x["date"], x.get("first_prize", ""), x.get("bottom_2", "")) for x in batch)
            if sig in seen:
                break
            seen.add(sig)
            rows.extend(batch)
            time.sleep(0.2)
    if not rows:
        raise RuntimeError("ไม่พบตารางผลรางวัลจาก ThaiORC หรือรูปแบบหน้าเว็บเปลี่ยนไป")
    df = pd.DataFrame(rows)
    df["date"] = df["date"].map(normalize_date)
    df = df[df["date"] != ""].drop_duplicates("date", keep="first")
    return df[SOURCES[kind]["columns"]]


def clear_all_caches():
    load_csv.clear()
    load_lao_pairs_and_base.clear()
    load_hanoi_df.clear()
    lao_prediction.clear()
    lao_backtest.clear()
    cached_hanoi_prediction.clear()
    cached_hanoi_digit_backtest.clear()
    cached_hanoi_ranking.clear()
    cached_hanoi_backtest_detail.clear()


@st.cache_data(show_spinner=False)
def load_csv(path_str: str, kind: str, mtime: float) -> pd.DataFrame:
    _ = mtime
    path = Path(path_str)
    cols = SOURCES[kind]["columns"]
    if not path.exists():
        return pd.DataFrame(columns=cols, dtype=str)
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        for c in cols:
            if c not in df:
                df[c] = ""
        df["date"] = df["date"].map(lambda v: normalize_date(v) or clean_cell(v))
        return df[cols]
    except Exception:
        return pd.DataFrame(columns=cols, dtype=str)


def get_csv_df(path: Path, kind: str) -> pd.DataFrame:
    mtime = path.stat().st_mtime if path.exists() else 0.0
    return load_csv(str(path), kind, mtime)


def merge_save(kind: str, incoming: pd.DataFrame):
    path = LAO_FILE if kind == "lao" else HANOI_FILE
    cols = SOURCES[kind]["columns"]
    old = get_csv_df(path, kind)
    inc = incoming[cols].copy()
    inc["date"] = inc["date"].map(normalize_date)
    merged = pd.concat([inc, old[cols]], ignore_index=True)
    merged = merged[merged["date"] != ""].drop_duplicates("date", keep="first")
    merged["_dt"] = merged["date"].map(parse_date)
    merged = merged.sort_values("_dt", ascending=False, na_position="last").drop(columns="_dt").reset_index(drop=True)
    merged.to_csv(path, index=False, encoding="utf-8-sig")
    clear_all_caches()
    return merged, max(0, len(merged) - len(old))


def write_log(kind: str, status: str, count: int, msg: str = ""):
    row = {
        "timestamp_local": datetime.now().astimezone().isoformat(timespec="seconds"),
        "lottery": kind,
        "status": status,
        "rows": count,
        "message": msg,
    }
    try:
        pd.DataFrame([row]).to_csv(
            SYNC_LOG,
            mode="a" if SYNC_LOG.exists() else "w",
            header=not SYNC_LOG.exists(),
            index=False,
            encoding="utf-8-sig",
        )
    except Exception:
        pass


@st.cache_data(show_spinner=False)
def load_lao_pairs_and_base(synced_mtime: float, legacy_mtime: float):
    _ = (synced_mtime, legacy_mtime)
    synced = get_csv_df(LAO_FILE, "lao")
    if not synced.empty:
        x = synced.copy()
        x["dt"] = x["date"].map(parse_date)
        x = x.dropna(subset=["dt"]).sort_values("dt").reset_index(drop=True)
        x["first_prize"] = x["first_prize"].map(lambda v: normalize_number(v, 6))
        pairs = []
        for i in range(1, len(x)):
            prev = x.iloc[i - 1]["first_prize"]
            actual = x.iloc[i]["first_prize"]
            if len(prev) == 6 and prev.isdigit() and len(actual) >= 4 and actual.isdigit():
                pairs.append((prev, actual[-4:].zfill(4)))
        base = get_latest_valid_base(x, "first_prize", 6) or (pairs[-1][0] if pairs else "")
        return (
            pairs,
            base,
            len(x),
            "Data Center CSV (เรียงจากผลเก่าไปใหม่; จับคู่เลขฐานงวดก่อนกับ 4 ตัวท้ายของรางวัลถัดไป)",
        )

    if LAO_LEGACY.exists():
        raw = pd.read_csv(LAO_LEGACY, header=None, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        pairs = []
        last_6d_base = ""
        for _, r in raw.iterrows():
            col0 = clean_cell(r.iloc[0]) if len(r) >= 1 else ""
            col1 = clean_cell(r.iloc[1]) if len(r) >= 2 else ""
            if col0.isdigit() and len(col0) == 6:
                last_6d_base = col0
            if col0.isdigit() and len(col0) == 6 and col1.isdigit() and len(col1) >= 4:
                pairs.append((col0, col1[-4:].zfill(4)))
        base = last_6d_base or (pairs[-1][0] if pairs else "")
        return pairs, base, len(pairs), "Legacy base/result CSV ที่แนบมากับโปรเจกต์"

    return [], "", 0, "ยังไม่มีประวัติหวยลาว"


@st.cache_data(show_spinner=False)
def load_hanoi_df(synced_mtime: float, legacy_mtime: float):
    _ = (synced_mtime, legacy_mtime)
    df = get_csv_df(HANOI_FILE, "hanoi")
    source = "Data Center CSV"
    if df.empty and HANOI_LEGACY.exists():
        df = pd.read_csv(HANOI_LEGACY, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        source = "Legacy Hanoi history CSV ที่แนบมากับโปรเจกต์"
    if df.empty:
        return df, source
    for c in ["date", "special", "first_prize", "top_3", "bottom_2"]:
        if c not in df:
            df[c] = ""
    df["dt"] = df["date"].map(parse_date)
    df = df.dropna(subset=["dt"]).copy()
    df["top_3"] = df["top_3"].map(lambda x: normalize_number(x, 3))
    df["bottom_2"] = df["bottom_2"].map(lambda x: normalize_number(x, 2))
    df["weekday_en"] = df["dt"].dt.day_name()
    df = df.sort_values("dt").reset_index(drop=True)
    return df, source


@st.cache_data(show_spinner=False)
def lao_prediction(pairs: list[tuple[str, str]], base: str, day: str):
    if not base or not base.isdigit() or len(base) != 6 or lao_engine is None:
        return None
    formula_rows = []
    digits: list[str] = []
    for name, func in LAO_FORMULA_FUNCS:
        value = str(func(base)).zfill(4)[-4:]
        formula_rows.append({"สูตร": name, "ผลลัพธ์ 4 หลัก": value})
        digits.extend(value)
    freq = Counter(digits)
    ranked = sorted(
        ((str(d), freq.get(str(d), 0)) for d in range(10)),
        key=lambda x: (-x[1], int(x[0])),
    )
    ensemble = lao_engine.formula_dual_core_ensemble(base, pairs)
    return {
        "formula_rows": formula_rows,
        "frequency": ranked,
        "daily": LAO_DAILY.get(day, ""),
        "ensemble": ensemble,
    }


@st.cache_data(show_spinner=False)
def lao_backtest(pairs: list[tuple[str, str]]) -> pd.DataFrame:
    if len(pairs) < 2:
        return pd.DataFrame()
    rows = []
    for i in range(len(pairs) - 1):
        base = pairs[i][0]
        actual = pairs[i + 1][1]
        for name, func in LAO_FORMULA_FUNCS:
            pred = str(func(base)).zfill(4)[-4:]
            overlap = sum((Counter(pred) & Counter(actual)).values())
            rows.append({
                "สูตร": name,
                "งวดทดสอบ": i + 1,
                "เลขฐาน": base,
                "ทำนาย": pred,
                "ผลจริง": actual,
                "เลขตรงไม่สนตำแหน่ง": overlap,
                "4D ตรง": int(pred == actual),
                "3D ท้ายตรง": int(pred[-3:] == actual[-3:]),
                "2D ท้ายตรง": int(pred[-2:] == actual[-2:]),
            })
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False)
def cached_hanoi_prediction(mtime: float, day: str):
    _ = mtime
    if hanoi_engine is None:
        return None
    df, _ = load_hanoi_df(mtime, HANOI_LEGACY.stat().st_mtime if HANOI_LEGACY.exists() else 0.0)
    if df.empty:
        return None
    return hanoi_engine.generate_prediction(df, day)


@st.cache_data(show_spinner=False)
def cached_hanoi_digit_backtest(mtime: float) -> pd.DataFrame:
    if hanoi_engine is None:
        return pd.DataFrame()
    df, _ = load_hanoi_df(mtime, HANOI_LEGACY.stat().st_mtime if HANOI_LEGACY.exists() else 0.0)
    fn = getattr(hanoi_engine, "formula_digit_backtest", None)
    return fn(df) if callable(fn) and not df.empty else pd.DataFrame()


@st.cache_data(show_spinner=False)
def cached_hanoi_ranking(mtime: float) -> pd.DataFrame:
    if hanoi_engine is None:
        return pd.DataFrame()
    df, _ = load_hanoi_df(mtime, HANOI_LEGACY.stat().st_mtime if HANOI_LEGACY.exists() else 0.0)
    fn = getattr(hanoi_engine, "formula_ranking", None)
    return fn(df) if callable(fn) and not df.empty else pd.DataFrame()


@st.cache_data(show_spinner=False)
def cached_hanoi_backtest_detail(mtime: float) -> pd.DataFrame:
    if hanoi_engine is None:
        return pd.DataFrame()
    df, _ = load_hanoi_df(mtime, HANOI_LEGACY.stat().st_mtime if HANOI_LEGACY.exists() else 0.0)
    fn = getattr(hanoi_engine, "backtest_dataframe", None)
    return fn(df) if callable(fn) and not df.empty else pd.DataFrame()


def compute_daily_weighted_scores(p: dict, daily_weight: float = 2.0) -> list[dict]:
    scores: dict[str, float] = {str(d): 0.0 for d in range(10)}
    daily_str = str(p.get("daily", ""))
    daily_digits = [ch for ch in daily_str if ch.isdigit()]

    n_daily = len(daily_digits)
    for idx, d in enumerate(daily_digits):
        decay = (n_daily - idx) / max(n_daily, 1)
        scores[d] += daily_weight * (0.6 + 0.4 * decay)

    freq_map = {str(d): float(cnt) for d, cnt in p.get("frequency", [])}
    for d, cnt in freq_map.items():
        scores[d] += cnt * 1.0

    ensemble = p.get("ensemble", {})
    for key in ["unified_4d", "unified_3d", "unified_2d"]:
        for ch in str(ensemble.get(key, "")):
            if ch.isdigit():
                scores[ch] += 1.5

    for key in ["core_3d", "core_2d"]:
        for item in ensemble.get(key, []):
            for ch in str(item):
                if ch.isdigit():
                    scores[ch] += 0.5

    ranked = sorted(scores.items(), key=lambda x: (-x[1], int(x[0])))
    return [
        {
            "อันดับ": i + 1,
            "เลข": d,
            "อยู่ใน Daily": "ใช่" if d in daily_digits else "-",
            "ความถี่ 15 สูตร": int(freq_map.get(d, 0)),
            "คะแนนรวม": round(sc, 2),
        }
        for i, (d, sc) in enumerate(ranked)
    ]


def rank_candidates_with_daily(candidates: list[str], score_map: dict[str, float], daily_digits: list[str]) -> list[dict]:
    daily_set = set(daily_digits)
    scored_items = []
    for item in candidates:
        s = str(item).strip()
        digit_score = sum(score_map.get(ch, 0.0) for ch in s if ch.isdigit())
        daily_hits = sum(1 for ch in s if ch in daily_set)
        total = round(digit_score + (daily_hits * 1.25), 2)
        scored_items.append((s, total, daily_hits))
    scored_items.sort(key=lambda x: (-x[1], -x[2], x[0]))
    return [
        {
            "อันดับ": idx + 1,
            "ชุดเลข": num,
            "ตรง Daily (หลัก)": hits,
            "คะแนนรวม": pts,
        }
        for idx, (num, pts, hits) in enumerate(scored_items)
    ]


def summarize_lao_digits(p: dict, daily_weight: float = 2.0) -> dict:
    weighted = compute_daily_weighted_scores(p, daily_weight=daily_weight)
    ordered = [row["เลข"] for row in weighted]
    score_map = {row["เลข"]: float(row["คะแนนรวม"]) for row in weighted}
    daily_digits = [ch for ch in str(p.get("daily", "")) if ch.isdigit()]
    ensemble = p.get("ensemble", {})
    ranked_3d = rank_candidates_with_daily(list(ensemble.get("core_3d", [])), score_map, daily_digits)
    ranked_2d = rank_candidates_with_daily(list(ensemble.get("core_2d", [])), score_map, daily_digits)
    return {
        "den": ordered[0],
        "rong": ordered[1:4],
        "kan": ordered[4:7],
        "weighted_table": weighted,
        "ranked_3d": ranked_3d,
        "ranked_2d": ranked_2d,
    }


def summarize_hanoi_digits(p: dict) -> dict:
    daily_digits: list[str] = []
    for ch in str(p.get("daily", "")):
        if ch.isdigit() and ch not in daily_digits:
            daily_digits.append(ch)

    base_digits: list[str] = []
    val = str(p.get("den", ""))
    if val.isdigit() and val not in base_digits:
        base_digits.append(val)
    for key in ["rong", "kan"]:
        for ch in p.get(key, []):
            s = str(ch)
            if s.isdigit() and s not in base_digits:
                base_digits.append(s)

    ordered: list[str] = []
    for d in daily_digits + base_digits:
        if d not in ordered:
            ordered.append(d)
    for d in [str(i) for i in range(10)]:
        if d not in ordered:
            ordered.append(d)

    return {
        "den": ordered[0],
        "rong": ordered[1:4],
        "kan": ordered[4:7],
    }


def show_lao_prediction(pairs, base, count, source):
    st.subheader("LAO AI — 15 Formula + Dual-Core v5.3")
    st.caption(f"ข้อมูล {count:,} แถว/คู่ • แหล่งข้อมูล: {source}")
    if lao_engine is None:
        st.error(f"ไม่สามารถโหลดโมดูล Lao Engine ได้: {ENGINE_IMPORT_ERROR}")
        return
    if not base or len(base) != 6:
        st.warning("ยังไม่มีเลขฐาน 6 หลัก กรุณา Sync หรือเติมข้อมูลก่อน")
        return

    day_options = list(LAO_DAILY)
    today = datetime.now().strftime("%A")
    default = day_options.index(today) if today in day_options else 0
    selected = st.selectbox("เลือกวันสำหรับ Daily Number (หวยลาว)", day_options, index=default, key="lao_day")
    base_input = st.text_input("เลขฐาน 6 หลัก", value=base, max_chars=6, key="lao_base").strip()
    daily_weight = st.slider("น้ำหนัก Daily Number", min_value=0.0, max_value=5.0, value=2.0, step=0.5, key="lao_daily_w")
    if len(base_input) != 6 or not base_input.isdigit():
        st.error("เลขฐานต้องเป็นตัวเลข 6 หลัก")
        return

    p = lao_prediction(pairs, base_input, selected)
    if not p:
        st.warning("ไม่สามารถคำนวณผลลัพธ์ได้")
        return

    st.metric("เลขฐาน", base_input)
    st.metric(f"Daily Number ({selected})", p["daily"])
    st.metric("ระบบสูตร", "15 สูตร + Dual-Core + Daily Weight")
    st.caption(f"Daily Number ของวัน {selected} ถูกนำมาถ่วงน้ำหนัก (x{daily_weight:.1f}) ร่วมกับ 15 สูตรและ Dual-Core")

    summary_digits = summarize_lao_digits(p, daily_weight=float(daily_weight))
    st.markdown("### สรุปตัวเลข (ผสาน Daily Number + สูตร)")
    st.metric("เด่น", summary_digits["den"])
    st.metric("รอง", " - ".join(summary_digits["rong"]))
    st.metric("กัน", " - ".join(summary_digits["kan"]))

    st.markdown("#### คะแนนถ่วงน้ำหนักเลขเด่น (Daily + 15 สูตร + Dual-Core)")
    st.dataframe(pd.DataFrame(summary_digits["weighted_table"]), use_container_width=True, hide_index=True)

    st.markdown("#### ผลลัพธ์จากสูตรทั้ง 15 สูตร")
    st.dataframe(pd.DataFrame(p["formula_rows"]), use_container_width=True, hide_index=True)

    freqdf = pd.DataFrame([{"อันดับ": i + 1, "เลข": d, "จำนวนครั้ง": n} for i, (d, n) in enumerate(p["frequency"])])
    st.markdown("#### ความถี่รวม 60 หลัก")
    st.dataframe(freqdf, use_container_width=True, hide_index=True)

    st.markdown("#### Top 5 digits")
    st.dataframe(
        pd.DataFrame([{"อันดับ": i + 1, "เลขเด่น": d, "จำนวนครั้ง": n} for i, (d, n) in enumerate(p["frequency"][:5])]),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("#### Top 3 digits")
    st.dataframe(
        pd.DataFrame([{"อันดับ": i + 1, "เลขเด่น": d, "จำนวนครั้ง": n} for i, (d, n) in enumerate(p["frequency"][:3])]),
        use_container_width=True,
        hide_index=True,
    )

    e = p["ensemble"]
    st.markdown("#### Dual-Core Top-Down v5.3")
    st.dataframe(
        pd.DataFrame([
            {"สูตร": "Historical Delta", "ผลลัพธ์": e["p_delta"]},
            {"สูตร": "Shift +1", "ผลลัพธ์": e["p_shift1"]},
            {"สูตร": "Formula 8 Catalyst", "ผลลัพธ์": e["p_f8"]},
            {"สูตร": "Rotation", "ผลลัพธ์": e["p_rot"]},
        ]),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("#### Ensemble Results")
    st.metric("Ensemble 4D", e["unified_4d"])
    st.metric("Ensemble 3D", e["unified_3d"])
    st.metric("Ensemble 2D", e["unified_2d"])

    st.markdown("#### 3D Candidates (จัดอันดับผสาน Daily Number)")
    if summary_digits["ranked_3d"]:
        st.dataframe(pd.DataFrame(summary_digits["ranked_3d"]), use_container_width=True, hide_index=True)
    else:
        st.write("\n".join(f"{i + 1}. {n}" for i, n in enumerate(e["core_3d"])))

    st.markdown("#### 2D Candidates (จัดอันดับผสาน Daily Number)")
    if summary_digits["ranked_2d"]:
        st.dataframe(pd.DataFrame(summary_digits["ranked_2d"]), use_container_width=True, hide_index=True)
    else:
        st.write("\n".join(f"{i + 1}. {n}" for i, n in enumerate(e["core_2d"])))

    st.caption("สถิติและสูตรเป็นเครื่องมือวิเคราะห์ย้อนหลัง ไม่ใช่การรับประกันผลรางวัล")

    bt = lao_backtest(pairs)
    if not bt.empty:
        st.markdown("#### Backtest — 15 สูตร")
        summary = (
            bt.groupby("สูตร")
            .agg(
                ทดสอบ=("งวดทดสอบ", "count"),
                เฉลี่ยเลขตรง=("เลขตรงไม่สนตำแหน่ง", "mean"),
                ตรง4D=("4D ตรง", "sum"),
                ตรง3D=("3D ท้ายตรง", "sum"),
                ตรง2D=("2D ท้ายตรง", "sum"),
            )
            .reset_index()
        )
        summary["เฉลี่ยเลขตรง"] = summary["เฉลี่ยเลขตรง"].round(2)
        st.dataframe(summary.sort_values(["ตรง3D", "ตรง2D", "ตรง4D"], ascending=False), use_container_width=True, hide_index=True)
        with st.expander("ดู Backtest รายงวด"):
            st.dataframe(bt, use_container_width=True, hide_index=True)


def show_hanoi_prediction(df, source, hanoi_mtime: float):
    st.subheader("HANOI AI PROFESSIONAL v2.0 — 10 Formula Engine")
    st.caption(f"ประวัติ {len(df):,} งวด • แหล่งข้อมูล: {source}")
    if hanoi_engine is None:
        st.error(f"ไม่สามารถโหลดโมดูล Hanoi Engine ได้: {ENGINE_IMPORT_ERROR}")
        return
    if df.empty:
        st.warning("ยังไม่มีประวัติฮานอย กรุณา Sync หรือเติม CSV ก่อน")
        return

    latest = df.iloc[-1]
    day_options = list(hanoi_engine.DEFAULT_DAILY_NUMBERS)
    today = datetime.now().strftime("%A")
    default = day_options.index(today) if today in day_options else 0
    day = st.selectbox("เลือกวันงวดถัดไป", day_options, index=default, key="hanoi_day")
    p = cached_hanoi_prediction(hanoi_mtime, day)
    if not p:
        st.warning("ข้อมูลยังไม่พอสำหรับคำนวณ")
        return

    daily_val = hanoi_engine.DEFAULT_DAILY_NUMBERS.get(day, p.get("daily", ""))
    summary_hanoi = summarize_hanoi_digits({**p, "daily": daily_val})

    st.markdown("### ผลย้อนหลังล่าสุด")
    st.metric("ฐานล่าสุด", str(latest["date"]))
    st.metric("ผล 3D ล่าสุด", str(latest["top_3"]))
    st.metric("ผล 2D ล่าสุด", str(latest["bottom_2"]))

    st.markdown("### Daily Number")
    st.metric(f"เลขประจำวัน ({day})", daily_val)

    st.markdown("### สรุปตัวเลข")
    st.metric("เด่น", summary_hanoi["den"])
    st.metric("รอง", " - ".join(summary_hanoi["rong"]))
    st.metric("กัน", " - ".join(summary_hanoi["kan"]))

    st.markdown("### ชุดเลข 2D เน้นไป-กลับ")
    st.write(" / ".join(p["pairs"]))
    st.markdown("### 3D ชุด AI (12 ชุด)")
    for i, number in enumerate(p["triples"], start=1):
        st.write(f"{i}. {number}")

    st.markdown("### เบิ้ล")
    st.write(" / ".join(p["doubles"]))
    st.markdown("### หาม")
    st.write(" / ".join(p["sandwiches"]))

    weights = pd.DataFrame(
        [{"สูตร": k, "Weight": round(v, 3)} for k, v in sorted(p["weights"].items(), key=lambda x: x[1], reverse=True)]
    )
    st.markdown("#### Dynamic Formula Weights")
    st.dataframe(weights, use_container_width=True, hide_index=True)

    digit_bt = cached_hanoi_digit_backtest(hanoi_mtime)
    if not digit_bt.empty:
        st.markdown("#### Backtest เลขเด่นรายสูตร (Walk-forward)")
        digit_summary = (
            digit_bt.groupby("formula")
            .agg(ทดสอบ=("date", "count"), Recall=("recall", "mean"), Precision=("precision", "mean"), F1=("f1", "mean"))
            .reset_index()
            .sort_values("F1", ascending=False)
        )
        for col in ["Recall", "Precision", "F1"]:
            digit_summary[col] = (digit_summary[col] * 100).round(1)
        st.dataframe(digit_summary, use_container_width=True, hide_index=True)
        st.caption("Recall = สัดส่วนเลขที่ผลจริงมีอยู่ในชุดสูตร • Precision = ความกระชับของชุดเลข • F1 = คะแนนสมดุล")

    ranking = cached_hanoi_ranking(hanoi_mtime)
    if not ranking.empty:
        st.markdown("#### Formula Ranking / Walk-forward Backtest")
        st.dataframe(ranking, use_container_width=True, hide_index=True)
        detail = cached_hanoi_backtest_detail(hanoi_mtime)
        if not detail.empty:
            with st.expander("ดูผล Backtest รายงวด"):
                st.dataframe(detail, use_container_width=True, hide_index=True)

    st.caption("คะแนน Hit และ Weight เป็นสถิติจากข้อมูลย้อนหลัง ไม่ใช่ความน่าจะเป็นหรือการรับประกันผล")


def main():
    st.set_page_config(page_title="Unified Lottery AI", page_icon="🧠", layout="wide")
    st.title("UNIFIED LOTTERY AI PROFESSIONAL")
    st.caption("Data Center + Lao AI + Hanoi AI • แยกฐานข้อมูล • รักษาเลขศูนย์นำหน้า")

    if "sync_notice" not in st.session_state:
        st.session_state["sync_notice"] = None

    with st.sidebar:
        st.subheader("ThaiORC Data Sync")
        years = st.selectbox("ข้อมูลย้อนหลัง", [1, 2, 3, 5, 8, 10], index=5)
        max_pages = st.number_input("จำนวนหน้าสูงสุด", min_value=1, max_value=500, value=250)
        if st.button("🔄 Sync หวยลาว"):
            try:
                with st.spinner("กำลัง Sync หวยลาว..."):
                    incoming = fetch_history("lao", int(years), int(max_pages))
                    saved, added = merge_save("lao", incoming)
                write_log("lao", "success", len(saved), f"เพิ่มใหม่ {added} งวด")
                st.session_state["sync_notice"] = ("success", f"หวยลาว: {len(saved):,} งวด (เพิ่ม {added:,} งวด)")
                st.rerun()
            except Exception as e:
                write_log("lao", "failed", 0, str(e))
                st.session_state["sync_notice"] = ("error", f"Sync หวยลาวไม่สำเร็จ: {e}")
                st.rerun()

        if st.button("🔄 Sync หวยฮานอย"):
            try:
                with st.spinner("กำลัง Sync หวยฮานอย..."):
                    incoming = fetch_history("hanoi", int(years), int(max_pages))
                    saved, added = merge_save("hanoi", incoming)
                write_log("hanoi", "success", len(saved), f"เพิ่มใหม่ {added} งวด")
                st.session_state["sync_notice"] = ("success", f"หวยฮานอย: {len(saved):,} งวด (เพิ่ม {added:,} งวด)")
                st.rerun()
            except Exception as e:
                write_log("hanoi", "failed", 0, str(e))
                st.session_state["sync_notice"] = ("error", f"Sync หวยฮานอยไม่สำเร็จ: {e}")
                st.rerun()

        st.caption("การ Sync ต้องใช้อินเทอร์เน็ต และรูปแบบตาราง ThaiORC อาจมีการเปลี่ยนแปลง")

    notice = st.session_state.get("sync_notice")
    if notice:
        level, msg = notice
        if level == "success":
            st.success(msg)
        else:
            st.error(msg)
        st.session_state["sync_notice"] = None

    lao_mtime = LAO_FILE.stat().st_mtime if LAO_FILE.exists() else 0.0
    hanoi_mtime = HANOI_FILE.stat().st_mtime if HANOI_FILE.exists() else 0.0
    lao_leg_mtime = LAO_LEGACY.stat().st_mtime if LAO_LEGACY.exists() else 0.0
    hanoi_leg_mtime = HANOI_LEGACY.stat().st_mtime if HANOI_LEGACY.exists() else 0.0

    lao_pairs, lao_base, lao_count, lao_source = load_lao_pairs_and_base(lao_mtime, lao_leg_mtime)
    hanoi_df, hanoi_source = load_hanoi_df(hanoi_mtime, hanoi_leg_mtime)
    lao_db = get_csv_df(LAO_FILE, "lao")
    hanoi_db = get_csv_df(HANOI_FILE, "hanoi")

    tabs = st.tabs(["ภาพรวม", "AI Prediction", "หวยลาว CSV", "หวยฮานอย CSV", "บันทึก Sync"])
    with tabs[0]:
        a, b = st.columns(2)
        a.metric("หวยลาวใน Data Center", f"{len(lao_db):,} งวด")
        b.metric("หวยฮานอยใน Data Center", f"{len(hanoi_db):,} งวด")
        c, d = st.columns(2)
        c.metric("Lao AI history available", f"{lao_count:,} แถว/คู่")
        d.metric("Hanoi AI history available", f"{len(hanoi_df):,} งวด")
        st.info("เปิดแท็บ AI Prediction เพื่อดูผลคำนวณ หาก Data Center CSV ยังว่าง ระบบจะใช้ไฟล์ Legacy ที่มากับโปรเจกต์เป็นข้อมูลตั้งต้น")

    with tabs[1]:
        sub = st.tabs(["LAO AI", "HANOI AI"])
        with sub[0]:
            show_lao_prediction(lao_pairs, lao_base, lao_count, lao_source)
        with sub[1]:
            show_hanoi_prediction(hanoi_df, hanoi_source, hanoi_mtime)

    with tabs[2]:
        st.subheader("history_lao.csv")
        st.caption("date, first_prize, top_3, top_2, bottom_2")
        st.dataframe(lao_db.head(200), use_container_width=True, hide_index=True)
        if LAO_FILE.exists():
            st.download_button("ดาวน์โหลด history_lao.csv", LAO_FILE.read_bytes(), "history_lao.csv", "text/csv", use_container_width=True)

    with tabs[3]:
        st.subheader("history_hanoi.csv")
        st.caption("date, special, first_prize, top_3, bottom_2")
        st.dataframe(hanoi_db.head(200), use_container_width=True, hide_index=True)
        if HANOI_FILE.exists():
            st.download_button("ดาวน์โหลด history_hanoi.csv", HANOI_FILE.read_bytes(), "history_hanoi.csv", "text/csv", use_container_width=True)

    with tabs[4]:
        if SYNC_LOG.exists():
            try:
                log_df = pd.read_csv(SYNC_LOG, dtype=str, keep_default_na=False).iloc[::-1]
                st.dataframe(log_df, use_container_width=True, hide_index=True)
            except Exception as exc:
                st.warning(f"อ่านไฟล์บันทึก Sync ไม่ได้: {exc}")
        else:
            st.caption("ยังไม่มีประวัติการ Sync")


if __name__ == "__main__":
    main()
