import os
import math
import json
import pandas as pd
from collections import Counter, defaultdict

# ================================================================
# HANOI AI PROFESSIONAL v2.0
# Dynamic Backtest + Formula Accuracy + Weighted Prediction
# ================================================================

CSV_FILE = "history_hanoi.csv"
MIN_HISTORY_FOR_DYNAMIC_WEIGHT = 10
RECENT_WINDOW = 30
DAILY_CONFIG_FILE = "hanoi_daily_config.json"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# ชุดเลขประจำวันตั้งต้นจากไฟล์เดิม
DEFAULT_DAILY_NUMBERS = {
    "Monday": "940627",
    "Tuesday": "017562",
    "Wednesday": "394517",
    "Thursday": "643951",
    "Friday": "974516",
    "Saturday": "820739",
    "Sunday": "470076",
}

FORMULAS = [
    "Carry Over",
    "±1",
    "Sum Modulo",
    "Cross Sum",
    "Daily 6-Digit",
    "Rotation",
    "Mirror",
    "Shift +2",
    "Double",
    "Sandwich",
]


def zfill_num(value, width):
    try:
        if pd.isna(value):
            return "0" * width
        s = str(value).strip()
        if "." in s:
            s = s.split(".")[0]
        return s.zfill(width)[-width:]
    except Exception:
        return "0" * width


def parse_thai_date(x):
    """แปลง DD/MM/YYYY พ.ศ. เป็น Timestamp ค.ศ. แบบปลอดภัย"""
    try:
        parts = str(x).strip().split("/")
        if len(parts) != 3:
            return pd.NaT
        day, month, year = map(int, parts)
        if year < 100:
            year += 2500
        if year >= 2400:
            year -= 543
        return pd.Timestamp(year=year, month=month, day=day)
    except Exception:
        return pd.NaT


def initialize_csv():
    if not os.path.exists(CSV_FILE):
        initial_data = [
            ["30/09/2569", "95242", "82585", "242", "85"],
            ["29/09/2569", "05651", "08389", "651", "89"],
            ["28/09/2569", "77115", "86908", "115", "08"],
        ]
        pd.DataFrame(initial_data, columns=[
            "date", "special", "first_prize", "top_3", "bottom_2"
        ]).to_csv(CSV_FILE, index=False, encoding="utf-8-sig")
        print(f"สร้าง {CSV_FILE} เริ่มต้นแล้ว")


def load_history():
    if not os.path.exists(CSV_FILE):
        initialize_csv()
    df = pd.read_csv(CSV_FILE, dtype=str).fillna("")
    required = ["date", "special", "first_prize", "top_3", "bottom_2"]
    for col in required:
        if col not in df.columns:
            df[col] = ""
    df["dt"] = df["date"].apply(parse_thai_date)
    df = df.dropna(subset=["dt"]).copy()
    df["top_3"] = df["top_3"].apply(lambda x: zfill_num(x, 3))
    df["bottom_2"] = df["bottom_2"].apply(lambda x: zfill_num(x, 2))
    df["weekday_en"] = df["dt"].dt.day_name()
    return df


def save_history(df):
    out = df.copy()
    for col in ["dt", "weekday_en"]:
        if col in out.columns:
            out = out.drop(columns=[col])
    out.to_csv(CSV_FILE, index=False, encoding="utf-8-sig")


def get_transformations(top_3_str, bottom_2_str="00"):
    t3 = zfill_num(top_3_str, 3)
    b2 = zfill_num(bottom_2_str, 2)
    a, b, c = [int(x) for x in t3]
    d, e = [int(x) for x in b2]

    digits = [a, b, c, d, e]
    carry = {str(x) for x in digits}
    pm1 = {str((x + delta) % 10) for x in digits for delta in (-1, 1)}

    sum_t3 = (a + b + c) % 10
    sum_b2 = (d + e) % 10
    sum_total = (sum_t3 + sum_b2) % 10
    sum_formulas = {str(sum_t3), str(sum_b2), str(sum_total)}

    cross_formulas = {
        str((b + e) % 10),
        str((c + d) % 10),
        str((a + d) % 10),
        str((a + e) % 10),
    }

    rotations = {t3[1:] + t3[0], t3[2] + t3[:2]}
    mirror_map = {0: 5, 1: 6, 2: 7, 3: 8, 4: 9,
                  5: 0, 6: 1, 7: 2, 8: 3, 9: 4}
    mirror = "".join(str(mirror_map[int(x)]) for x in t3)
    shifted = "".join(str((int(x) + 2) % 10) for x in t3)
    doubles = {x * 2 for x in t3}
    sandwiches = {a_str + b_str + a_str
                  for a_str in t3 for b_str in t3 if a_str != b_str}

    return {
        "carry_over": carry,
        "pm1": pm1,
        "sum_formulas": sum_formulas,
        "cross_formulas": cross_formulas,
        "rotations": rotations,
        "mirror": mirror,
        "shifted": shifted,
        "doubles": doubles,
        "sandwiches": sandwiches,
    }


def load_daily_config():
    """โหลดค่า Daily Number ที่ผู้ใช้บันทึกไว้"""
    config = {"mode": "manual", "numbers": DEFAULT_DAILY_NUMBERS.copy()}
    if os.path.exists(DAILY_CONFIG_FILE):
        try:
            with open(DAILY_CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                if saved.get("mode") in ("manual", "dynamic"):
                    config["mode"] = saved["mode"]
                numbers = saved.get("numbers", {})
                if isinstance(numbers, dict):
                    for weekday in WEEKDAYS:
                        value = str(numbers.get(weekday, "")).strip()
                        if value.isdigit() and len(value) == 6:
                            config["numbers"][weekday] = value
        except (OSError, json.JSONDecodeError):
            print(f"⚠️ อ่าน {DAILY_CONFIG_FILE} ไม่สำเร็จ ใช้ค่าเริ่มต้นแทน")
    return config


def save_daily_config(config):
    """บันทึกค่า Daily Number แบบถาวร"""
    clean = {"mode": config.get("mode", "manual"), "numbers": {}}
    if clean["mode"] not in ("manual", "dynamic"):
        clean["mode"] = "manual"
    for weekday in WEEKDAYS:
        value = str(config.get("numbers", {}).get(
            weekday, DEFAULT_DAILY_NUMBERS[weekday]
        )).strip()
        if not value.isdigit() or len(value) != 6:
            raise ValueError(f"เลขประจำวัน {weekday} ต้องเป็นตัวเลข 6 หลัก")
        clean["numbers"][weekday] = value

    temp_file = DAILY_CONFIG_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(clean, f, ensure_ascii=False, indent=2)
    os.replace(temp_file, DAILY_CONFIG_FILE)


def daily_number_for_day(day, history=None, use_manual=True):
    """Manual ใช้ค่าที่ผู้ใช้บันทึก; Dynamic คำนวณจาก History.
    use_manual=False สงวนไว้สำหรับ Backtest ย้อนหลังแบบเดิม
    """
    config = load_daily_config()
    base = config["numbers"].get(day, DEFAULT_DAILY_NUMBERS.get(day, "000000"))

    if use_manual and config["mode"] == "manual":
        return base

    if history is None or len(history) < MIN_HISTORY_FOR_DYNAMIC_WEIGHT:
        return base

    recent = history.tail(min(RECENT_WINDOW, len(history)))
    freq = Counter()
    for _, row in recent.iterrows():
        freq.update(str(row["top_3"]))
        freq.update(str(row["bottom_2"]))

    score = {str(i): float(freq[str(i)]) for i in range(10)}
    for digit in base:
        score[digit] += 1.5

    ordered = sorted(score, key=lambda digit: (-score[digit], digit))
    return "".join(ordered[:6])


def formula_candidates(base_t3, base_b2, next_day, history=None):
    trans = get_transformations(base_t3, base_b2)
    daily = daily_number_for_day(next_day, history)

    candidates = defaultdict(set)
    candidates["Carry Over"].update(trans["carry_over"])
    candidates["±1"].update(trans["pm1"])
    candidates["Sum Modulo"].update(trans["sum_formulas"])
    candidates["Cross Sum"].update(trans["cross_formulas"])
    candidates["Daily 6-Digit"].update(daily)
    candidates["Rotation"].update(set("".join(trans["rotations"])))
    candidates["Mirror"].update(trans["mirror"])
    candidates["Shift +2"].update(trans["shifted"])
    candidates["Double"].update(set("".join(trans["doubles"])))
    candidates["Sandwich"].update(set("".join(trans["sandwiches"])))
    return candidates, daily, trans


def evaluate_formula(formula, trans, daily, actual_t3, actual_b2):
    """วัด Hit แบบละเอียด ไม่ใช้กฎ 'มีเลข 1 ตัวก็ Hit'."""
    t3 = zfill_num(actual_t3, 3)
    b2 = zfill_num(actual_b2, 2)

    if formula == "Carry Over":
        digits = trans["carry_over"]
        return int(any(d in t3 for d in digits)), int(any(d in b2 for d in digits))
    if formula == "±1":
        digits = trans["pm1"]
        return int(any(d in t3 for d in digits)), int(any(d in b2 for d in digits))
    if formula == "Sum Modulo":
        digits = trans["sum_formulas"]
        return int(any(d in t3 for d in digits)), int(any(d in b2 for d in digits))
    if formula == "Cross Sum":
        digits = trans["cross_formulas"]
        return int(any(d in t3 for d in digits)), int(any(d in b2 for d in digits))
    if formula == "Daily 6-Digit":
        return int(any(d in t3 for d in daily)), int(any(d in b2 for d in daily))
    if formula == "Rotation":
        rots = trans["rotations"]
        return int(any(r == t3 for r in rots)), int(any(set(b2).issubset(set(r)) for r in rots))
    if formula == "Mirror":
        return int(any(d in t3 for d in trans["mirror"])), int(any(d in b2 for d in trans["mirror"]))
    if formula == "Shift +2":
        return int(any(d in t3 for d in trans["shifted"])), int(any(d in b2 for d in trans["shifted"]))
    if formula == "Double":
        return int(any(t3[i] == t3[i + 1] for i in range(2))), int(b2[0] == b2[1])
    if formula == "Sandwich":
        return int(t3[0] == t3[2] or t3[0] == t3[1] or t3[1] == t3[2]), 0
    return 0, 0


def exact_pattern_score(formula, trans, daily, actual_t3, actual_b2):
    """คะแนนเสริม 0-1 สำหรับความตรงของ pattern/ตำแหน่ง."""
    t3 = zfill_num(actual_t3, 3)
    b2 = zfill_num(actual_b2, 2)

    if formula == "Rotation":
        if t3 in trans["rotations"]:
            return 1.0, 1.0
    if formula == "Mirror":
        return float(t3 == trans["mirror"]), float(b2 == trans["mirror"][-2:])
    if formula == "Shift +2":
        return float(t3 == trans["shifted"]), float(b2 == trans["shifted"][-2:])
    if formula == "Daily 6-Digit":
        # วัดจำนวน digit ที่อยู่ใน Daily / 3 และ / 2
        return len(set(t3) & set(daily)) / 3.0, len(set(b2) & set(daily)) / 2.0
    return 0.0, 0.0


def backtest_dataframe(df):
    if len(df) < 2:
        return pd.DataFrame()

    rows = []
    for i in range(1, len(df)):
        prev = df.iloc[i - 1]
        actual = df.iloc[i]
        day = actual["weekday_en"]
        daily = daily_number_for_day(day, df.iloc[:i], use_manual=False)
        trans = get_transformations(prev["top_3"], prev["bottom_2"])

        for formula in FORMULAS:
            hit3, hit2 = evaluate_formula(formula, trans, daily,
                                          actual["top_3"], actual["bottom_2"])
            exact3, exact2 = exact_pattern_score(formula, trans, daily,
                                                 actual["top_3"], actual["bottom_2"])
            rows.append({
                "date": actual["date"],
                "weekday": day,
                "formula": formula,
                "hit_3d": hit3,
                "hit_2d": hit2,
                "exact_3d": exact3,
                "exact_2d": exact2,
            })
    return pd.DataFrame(rows)


def formula_ranking(df):
    bt = backtest_dataframe(df)
    if bt.empty:
        return pd.DataFrame()

    result = []
    total = bt.groupby("formula").size()
    for formula in FORMULAS:
        x = bt[bt["formula"] == formula]
        n = len(x)
        hit3 = x["hit_3d"].sum()
        hit2 = x["hit_2d"].sum()
        avg_exact3 = x["exact_3d"].mean()
        avg_exact2 = x["exact_2d"].mean()
        # Composite ใช้สำหรับจัดอันดับ ไม่ใช่โอกาสถูกรางวัลจริง
        composite = (
            0.40 * (hit3 / n) +
            0.35 * (hit2 / n) +
            0.15 * avg_exact3 +
            0.10 * avg_exact2
        ) * 100
        result.append({
            "Formula": formula,
            "N": n,
            "3D Hit%": round(hit3 / n * 100, 1),
            "2D Hit%": round(hit2 / n * 100, 1),
            "3D Exact%": round(avg_exact3 * 100, 1),
            "2D Exact%": round(avg_exact2 * 100, 1),
            "Composite": round(composite, 1),
        })
    return pd.DataFrame(result).sort_values("Composite", ascending=False).reset_index(drop=True)


def dynamic_weights(df):
    ranking = formula_ranking(df)
    if ranking.empty:
        return {f: 1.0 for f in FORMULAS}

    weights = {}
    for _, row in ranking.iterrows():
        # Base 1.0 + performance premium; จำกัดไม่ให้สูตรเดียวครองระบบ
        w = 0.5 + row["Composite"] / 50.0
        weights[row["Formula"]] = max(0.5, min(3.0, w))
    return weights


def digit_scores(df, next_day):
    if df.empty:
        return {str(i): 0.0 for i in range(10)}, {}, "000000"

    latest = df.iloc[-1]
    candidates, daily, trans = formula_candidates(
        latest["top_3"], latest["bottom_2"], next_day, df
    )
    weights = dynamic_weights(df)
    scores = {str(i): 0.0 for i in range(10)}

    for formula in FORMULAS:
        w = weights.get(formula, 1.0)
        for digit in candidates[formula]:
            scores[str(digit)] += w

    # Frequency ล่าสุดเป็นตัวช่วยเล็กน้อย ไม่ให้ history เก่าครองทั้งหมด
    recent = df.tail(min(20, len(df)))
    freq = Counter()
    for _, row in recent.iterrows():
        freq.update(row["top_3"])
        freq.update(row["bottom_2"])
    for d, n in freq.items():
        scores[d] += min(1.0, n / max(10, len(recent) * 3))

    return scores, weights, daily


def generate_prediction(df, next_day):
    if df.empty:
        return None

    latest = df.iloc[-1]
    scores, weights, daily = digit_scores(df, next_day)
    ordered = sorted(scores, key=lambda d: (-scores[d], d))
    den = ordered[0]
    rong = ordered[1:4]
    kan = ordered[4:7]

    # 2D เน้น + กลับ
    pairs = []
    for r in rong:
        pairs.extend([den + r, r + den])
    pairs = list(dict.fromkeys(pairs))

    # 3D: สร้างหลายชุดจาก 4 digit แรก แล้วจัดอันดับด้วย digit score
    top4 = ordered[:4]
    triples = []
    for a in top4:
        for b in top4:
            for c in top4:
                if len({a, b, c}) >= 2:
                    triples.append(a + b + c)
    triples = sorted(set(triples), key=lambda x: -(scores[x[0]] + scores[x[1]] + scores[x[2]]))[:12]

    doubles = [d + d for d in ordered[:4]]
    sandwiches = [a + b + a for a in ordered[:4] for b in ordered[:4] if a != b]
    sandwiches = sandwiches[:8]

    return {
        "latest": latest,
        "daily": daily,
        "scores": scores,
        "ordered": ordered,
        "den": den,
        "rong": rong,
        "kan": kan,
        "pairs": pairs,
        "triples": triples,
        "doubles": doubles,
        "sandwiches": sandwiches,
        "weights": weights,
    }


def menu_update_result():
    print("\n--- [1] อัปเดตผลรางวัลหวยฮานอย ---")
    date_str = input("ใส่วันที่ (DD/MM/YYYY เช่น 06/10/2569): ").strip()
    special = input("รางวัลพิเศษ (5 หลัก): ").strip()
    first_prize = input("รางวัลที่ 1 (5 หลัก): ").strip()
    top_3 = input("เลข 3 ตัวบน (3 หลัก): ").strip()
    bottom_2 = input("เลข 2 ตัวล่าง (2 หลัก): ").strip()

    df = load_history()
    new_row = pd.DataFrame([{
        "date": date_str,
        "special": special,
        "first_prize": first_prize,
        "top_3": zfill_num(top_3, 3),
        "bottom_2": zfill_num(bottom_2, 2),
    }])
    new_row["dt"] = new_row["date"].apply(parse_thai_date)
    new_row["weekday_en"] = new_row["dt"].dt.day_name()

    raw = df.drop(columns=["dt", "weekday_en"], errors="ignore")
    raw = pd.concat([new_row.drop(columns=["dt", "weekday_en"]), raw], ignore_index=True)
    raw = raw.drop_duplicates(subset=["date"], keep="first")
    raw["dt"] = raw["date"].apply(parse_thai_date)
    raw = raw.sort_values("dt", ascending=False)
    save_history(raw)
    print("✅ บันทึกผลรางวัลใหม่สำเร็จ")


def menu_show_history():
    df = load_history().sort_values("dt", ascending=False)
    print("\n--- [2] HISTORY ---")
    cols = ["date", "special", "first_prize", "top_3", "bottom_2", "weekday_en"]
    print(df[cols].to_string(index=False))
    print(f"\nจำนวนข้อมูล: {len(df)} งวด")


def menu_delete_data():
    df = load_history().sort_values("dt", ascending=False).reset_index(drop=True)
    print("\n--- [3] ลบข้อมูลงวดล่าสุด ---")
    print(df[["date", "top_3", "bottom_2"]].head(5).to_string(index=False))
    choice = input("ต้องการลบงวดล่าสุดหรือไม่? (y/n): ").strip().lower()
    if choice == "y" and len(df):
        df = df.iloc[1:].copy()
        save_history(df)
        print("✅ ลบงวดล่าสุดเรียบร้อย")


def menu_formula_ranking():
    df = load_history().sort_values("dt").reset_index(drop=True)
    print("\n--- [4] FORMULA RANKING / BACKTEST ---")
    if len(df) < 2:
        print("⚠️ ข้อมูลไม่เพียงพอ ต้องมีอย่างน้อย 2 งวด")
        return
    ranking = formula_ranking(df)
    print(ranking.to_string(index=False))
    print("\nหมายเหตุ: Hit% คือการมีเลขจากสูตรอยู่ในผลจริง; Exact% เป็นคะแนนความตรงของ pattern ไม่ใช่การรับประกันถูกรางวัล")


def menu_backtest_detail():
    df = load_history().sort_values("dt").reset_index(drop=True)
    bt = backtest_dataframe(df)
    print("\n--- [5] BACKTEST DETAIL ---")
    if bt.empty:
        print("⚠️ ข้อมูลไม่เพียงพอ")
        return
    recent = bt.tail(len(FORMULAS) * min(10, max(1, len(df) - 1)))
    print(recent.to_string(index=False))


def menu_forward_prediction():
    df = load_history().sort_values("dt").reset_index(drop=True)
    if df.empty:
        print("⚠️ ไม่มีข้อมูล")
        return

    print("\n--- [6] HANOI AI FORWARD PREDICTION ---")
    print("1 Monday | 2 Tuesday | 3 Wednesday | 4 Thursday")
    print("5 Friday | 6 Saturday | 7 Sunday")
    mapping = {"1":"Monday", "2":"Tuesday", "3":"Wednesday", "4":"Thursday",
               "5":"Friday", "6":"Saturday", "7":"Sunday"}
    day = mapping.get(input("เลือกวันงวดถัดไป (1-7): ").strip(), "Monday")

    p = generate_prediction(df, day)
    latest = p["latest"]
    print("\n" + "=" * 58)
    print("        HANOI AI PROFESSIONAL v2.0")
    print("=" * 58)
    print(f"ฐานล่าสุด : {latest['date']} | 3D {latest['top_3']} | 2D {latest['bottom_2']}")
    print(f"Daily {day}: {p['daily']}")
    print(f"\n🎯 เด่น : {p['den']}  ({p['scores'][p['den']]:.2f})")
    print(f"รอง  : {' - '.join(p['rong'])}")
    print(f"กัน   : {' - '.join(p['kan'])}")
    print(f"\n2D เน้นไป-กลับ : {', '.join(p['pairs'])}")
    print(f"3D ชุด AI      : {', '.join(p['triples'][:10])}")
    print(f"เบิ้ล           : {', '.join(p['doubles'])}")
    print(f"หาม             : {', '.join(p['sandwiches'])}")
    print("\nDynamic Formula Weight:")
    for name, weight in sorted(p["weights"].items(), key=lambda x: x[1], reverse=True):
        print(f"  {name:<18} {weight:.2f}")
    print("=" * 58)



def menu_edit_daily_numbers():
    """แก้ไขเลขประจำวัน 7 วัน และเลือก Manual/Dynamic"""
    config = load_daily_config()
    print("\\n--- [8] EDIT DAILY NUMBERS ---")
    print(f"โหมดปัจจุบัน: {config['mode'].upper()}")
    print("1. Manual (ใช้เลขที่กรอกเอง)")
    print("2. Dynamic (คำนวณจาก History)")
    mode_choice = input("เลือกโหมด (Enter = ไม่เปลี่ยน): ").strip()
    if mode_choice == "1":
        config["mode"] = "manual"
    elif mode_choice == "2":
        config["mode"] = "dynamic"

    print("\\nกรอกเลข 6 หลักเพื่อแก้ไข หรือกด Enter เพื่อคงค่าเดิม")
    for weekday in WEEKDAYS:
        current = config["numbers"][weekday]
        while True:
            value = input(f"{weekday:<10} [{current}]: ").strip()
            if not value:
                break
            if value.isdigit() and len(value) == 6:
                config["numbers"][weekday] = value
                break
            print("⚠️ กรุณากรอกตัวเลขให้ครบ 6 หลัก รวมเลข 0 ด้านหน้า")

    save_daily_config(config)
    print(f"✅ บันทึก Daily Number ลง {DAILY_CONFIG_FILE} สำเร็จ")



def menu_daily_numbers():
    df = load_history().sort_values("dt").reset_index(drop=True)
    config = load_daily_config()
    print("\\n--- [7] DAILY NUMBERS ---")
    print(f"โหมด: {config['mode'].upper()}")
    for day in WEEKDAYS:
        print(f"{day:<10}: {daily_number_for_day(day, df)}")
    if config["mode"] == "manual":
        print("\\nระบบใช้เลข Manual จาก hanoi_daily_config.json")
    else:
        print("\\nระบบคำนวณ Daily 6-Digit จาก History")
    print("ใช้เมนู 8 เพื่อแก้ไขเลขหรือเปลี่ยนโหมด")


def main():
    initialize_csv()
    while True:
        print("\n==============================")
        print("   HANOI AI PROFESSIONAL v2")
        print("==============================")
        print("1. อัปเดตผลรางวัล")
        print("2. แสดง History")
        print("3. ลบงวดล่าสุด")
        print("4. Formula Ranking / Backtest")
        print("5. Backtest Detail")
        print("6. Forward Prediction")
        print("7. Daily Numbers")
        print("8. Edit Daily Numbers")
        print("0. Exit")
        print("==============================")
        choice = input("เลือกเมนู (0-7): ").strip()

        if choice == "1":
            menu_update_result()
        elif choice == "2":
            menu_show_history()
        elif choice == "3":
            menu_delete_data()
        elif choice == "4":
            menu_formula_ranking()
        elif choice == "5":
            menu_backtest_detail()
        elif choice == "6":
            menu_forward_prediction()
        elif choice == "7":
            menu_daily_numbers()
        elif choice == "8":
            menu_edit_daily_numbers()
        elif choice == "0":
            print("ออกจากระบบเรียบร้อย")
            break
        else:
            print("⚠️ กรุณาเลือก 0 ถึง 8")


if __name__ == "__main__":
    main()
