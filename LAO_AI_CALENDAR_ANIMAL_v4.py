# ============================================================
# LAO AI PROFESSIONAL - DYNAMIC AUTO-CONSENSUS EDITION
# VERSION 4.0 (Time-Sync + Cyclic Shift + Dynamic Threshold)
# ============================================================

import csv
import json
import os
import itertools
import re
from datetime import datetime
from collections import Counter
import customtkinter as ctk

VERSION = "4.0 (Dynamic Auto-Consensus Edition)"
HISTORY_FILE = "history_lao.csv"
JSON_LOG_FILE = "lao_ai_analysis.json"

LINE = "=" * 68
SUBLINE = "-" * 68

DAILY_NUMBERS = {
    "Monday": "087913",
    "Tuesday": "593246",
    "Wednesday": "872069",
    "Thursday": "904671",
    "Friday": "709236",
    "Saturday": "907623",
    "Sunday": "907623",
}

# 🌟 เลขเด่นประจำวันตามศาสตร์มงคล
DAILY_PROMINENT = {
    "Monday": "2, 5, 8 (เด่นเสริมพลังการเงิน)",
    "Tuesday": "3, 6, 9 (เด่นเสริมโชคลาภเสี่ยงดวง)",
    "Wednesday": "4, 2, 5 (เด่นเสริมความแม่นยำ)",
    "Thursday": "5, 1, 4 (เด่นเสริมบารมีตัวเลข)",
    "Friday": "6, 3, 8 (เด่นเสริมทรัพย์รับโชคใหญ่)",
    "Saturday": "7, 3, 5 (เด่นเสริมพลังตระกูลเลขมงคล)",
    "Sunday": "1, 4, 6 (เด่นเสริมพลังอำนาจโชคลาภ)"
}

# 🐾 พจนานุกรมเลขนามสัตว์ลาวโบราณ (00-40)
LAO_ANIMALS = {
    "00": "ตะขาบ (ຂີ້ເຂັບ)", "01": "ปลาเล็ก (ປານ້ອຍ)", "02": "หอย (ຫອຍ)", "03": "ห่าน (ຫ່ານ)",
    "04": "นกยูง (ນົກຍູງ)", "05": "สิงโต (ສິງໂຕ)", "06": "เสือ (ເສືອ)", "07": "หมู (ໝູ)",
    "08": "กระต่าย (ກະຕ່າຍ)", "09": "ควาย (ຄວາຍ)", "10": "นากน้ำ (ນາກນໍ້າ)", "11": "สุนัข (ໝາ)",
    "12": "ม้า (ມ້າ)", "13": "ช้าง (ຊ້າງ)", "14": "แมวบ้าน (ແມວບ້ານ)", "15": "หนู (ໜູ)",
    "16": "ผึ้ง (ເຜິ້ງ)", "17": "นกกระยาง (ນົກຍາງ)", "18": "แมวป่า (ແມວປ່າ)", "19": "ผีเสื้อ (ຜີເສື້ອ)",
    "20": "ตะขาบ (ຂີ້ເຂັບ)", "21": "นกนางแอ่น (ນົກແອ່ນ)", "22": "นกพิราบ (ນົກກາງແກ)", "23": "ลิง (ລີງ)",
    "24": "กบ (ກົບ)", "25": "เหยี่ยว (ເຫຍ່ຽວ)", "26": "นาค (ນາຄ)", "27": "เต่า (ເຕົ່າ)",
    "28": "ไก่ (ໄກ່)", "29": "ปลาไหล (ປາໄຫຼ)", "30": "ปลาใหญ่ (ປາໃຫຍ່)", "31": "กุ้ง (ກຸ້ງ)",
    "32": "งู (ງູ)", "33": "แมงมุม (ແມງມຸມ)", "34": "กวาง (ກວາງ)", "35": "แพะ (ແບ້)",
    "36": "อีเห็น (ເຫງັນ)", "37": "ตัวนิ่ม (ລິ່ນ)", "38": "เม่น (เม่น)", "39": "ปู (ປູ)",
    "40": "นกอินทรี (ນົກອິນຊີ)"
}

DAILY_WEIGHT = 8.0
RECENT_WEIGHT = 1.5

history = []

# ============================================================
# 1. DATA NORMALIZATION & HELPERS
# ============================================================

def make_shift_formula(k):
    def shift_func(number):
        digits = [int(x) for x in str(number)[-4:]]
        return "".join(str((d + k) % 10) for d in digits)
    return shift_func

formula_shift1 = make_shift_formula(1)

def get_lao_4d(result):
    result = str(result).strip()
    if not result.isdigit():
        return None
    return result[-4:].zfill(4)

def valid_base(value):
    value = str(value).strip()
    return len(value) == 6 and value.isdigit()

def get_daily_info(override_day=None):
    day = override_day if override_day else datetime.now().strftime("%A")
    daily_num = DAILY_NUMBERS.get(day, "0000000")
    prominent = DAILY_PROMINENT.get(day, "ไม่ระบุ")
    return daily_num, day, prominent

def get_animal_name(two_digit_str):
    clean_num = str(two_digit_str).zfill(2)[-2:]
    num_val = int(clean_num)
    if num_val > 40:
        num_val = num_val % 40
        if num_val == 0: num_val = 40
    return LAO_ANIMALS.get(f"{num_val:02d}", "สัตว์มงคลพิเศษ")

# ============================================================
# 2. FILE MANAGEMENT
# ============================================================

def load_history():
    data = []
    if not os.path.exists(HISTORY_FILE):
        return data
    try:
        with open(HISTORY_FILE, "r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 2:
                    continue
                base, result = row[0].strip(), row[1].strip()
                date_str = row[2].strip() if len(row) > 2 else ""
                if base.lower() == "base" or not valid_base(base):
                    continue
                if result != "WAIT" and (not result.isdigit() or len(result) < 4):
                    continue
                data.append((base, result, date_str))
    except Exception as e:
        print("⚠️ Load error:", e)
    return data

def save_history():
    with open(HISTORY_FILE, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(history)

def valid_draws(source=None):
    source = history if source is None else source
    return [
        x for x in source
        if len(x) >= 2 and x[1] != "WAIT" and get_lao_4d(x[1]) is not None
    ]

# ============================================================
# 3. MATCH & SCORE CLASSIFICATION
# ============================================================

def classify_hit(prediction, actual):
    if actual is None:
        return "MISS", 0
    prediction = str(prediction).zfill(4)[-4:]
    actual = get_lao_4d(actual)
    if actual is None:
        return "MISS", 0

    hit = sum((Counter(prediction) & Counter(actual)).values())
    if hit >= 4: return "4D", 4
    if hit == 3: return "3D", 3
    if hit == 2: return "2D", 2
    if hit == 1: return "1D", 1
    return "MISS", 0

def score_hit(hit):
    return {4: 100, 3: 80, 2: 50, 1: 5, 0: 0}.get(hit, 0)

# ============================================================
# 4. FORMULAS (INCLUDING UPDATED FORMULA 8)
# ============================================================

def formula1(number):
    a, b, c, d, e, f = map(int, str(number).zfill(6)[-6:])
    v = ((a + b + c) * (d + e + f) + a * f + c * e) % 10000
    r = f"{v:04d}"
    return formula5(number) if r == "0000" else r

def formula2(number):
    a, b, c, d, e, f = map(int, str(number).zfill(6)[-6:])
    return f"{((a * b) + (c * d) + (e * f)) % 10000:04d}"

def formula3(number):
    ds = list(map(int, str(number).zfill(6)[-6:]))
    return f"{(sum(ds) * 111) % 10000:04d}"

def formula4(number):
    a, b, c, d, e, f = map(int, str(number).zfill(6)[-6:])
    v = ((a + b + c) * (d + e + f)) % 10000
    r = f"{v:04d}"
    return formula5(number) if r == "0000" else r

def formula5(number):
    ds = list(map(int, str(number).zfill(6)[-6:]))
    score = Counter()
    for d, n in Counter(ds).items():
        score[d] += n * 5
    for i in range(len(ds) - 1):
        a, b = ds[i], ds[i + 1]
        score[(a + b) % 10] += 2
        score[(a * b) % 10] += 2
        score[abs(a - b)] += 1
    rank = sorted(score.items(), key=lambda x: (-x[1], x[0]))
    return "".join(str(d) for d, _ in rank[:4]).zfill(4)

def formula6(number):
    a, b, c, d, e, f = map(int, str(number).zfill(6)[-6:])
    return f"{((a + c + e) * (b + d + f)) % 10000:04d}"

def formula7(number):
    a, b, c, d, e, f = map(int, str(number).zfill(6)[-6:])
    return f"{((a * 10 + b) + (e * 10 + f)) % 10000:04d}"

def formula8(number, date_str=None):
    """Formula 8 (Cyclic Modulo Shift & Time-Sync)"""
    clean_number = str(number).replace(" ", "").replace(",", "")
    digits = [int(x) for x in clean_number[-6:] if x.isdigit()]
    
    # 1. Weighted Sum (ถ่วงน้ำหนักตำแหน่ง)
    weighted_sum = sum(d * (i + 1) for i, d in enumerate(digits))
    if weighted_sum == 0: weighted_sum = 1
    
    now = datetime.now()
    day_val, month_val = now.day, now.month
    naksat_idx = (now.year - 4) % 12
    
    if date_str:
        try:
            date_part = date_str.split()[1] if " " in date_str else date_str.split()[0]
            parts = date_part.split('/')
            if len(parts) >= 3:
                day_val = int(parts[0])
                month_val = int(parts[1])
                y = int(parts[2])
                y = y - 543 if y > 2400 else y
                naksat_idx = (y - 4) % 12
        except: 
            pass

    # 2. Base Time Multiplier (ตัวคูณเวลา)
    time_multiplier = (day_val * 100) + (month_val * 10) + naksat_idx + 9
    base_val = weighted_sum * time_multiplier
    
    # 3. Cyclic Modulo Shift (แกว่งค่าด้วย 2 ตัวท้าย)
    tail_2d = int(clean_number[-2:]) if len(clean_number) >= 2 else 1
    if tail_2d == 0: tail_2d = 1
    
    shifted_val = (base_val * tail_2d) % 9999
    return f"{(base_val + shifted_val) % 10000:04d}"

def formula9(number):
    a, b, c, d, e, f = map(int, str(number).zfill(6)[-6:])
    return f"{abs((a * 100 + b * 10 + c) - (d * 100 + e * 10 + f)) % 10000:04d}"

def formula10(number):
    a, b, c, d, e, f = map(int, str(number).zfill(6)[-6:])
    return f"{((a * f) + (b * e) + (c * d)) % 10000:04d}"

def formula11(number):
    ds = list(map(int, str(number).zfill(6)[-6:]))
    pairs = [f"{(ds[i] * ds[j]) % 100:02d}" for i in range(6) for j in range(i + 1, 6)]
    rank = sorted(Counter(pairs).items(), key=lambda x: (-x[1], int(x[0])))
    if not rank: return "0000"
    return rank[0][0] * 2 if len(rank) == 1 else rank[0][0] + rank[1][0]

def formula12(number):
    ds = list(map(int, str(number).zfill(6)[-6:]))
    base = (ds[3] + ds[4]) % 10
    return "".join(str((base + i) % 10) for i in range(4))

def formula13(number):
    a, _, c, _, _, f = map(int, str(number).zfill(6)[-6:])
    return f"{((a + c + f) * 9) % 10000:04d}"

def formula14(number):
    f = int(str(number).zfill(6)[-1])
    return f"{f}{f}{(f + 1) % 10}{(f + 1) % 10}"

def formula_neighbor(number):
    ds = str(number).zfill(6)[-6:]
    p4, p6 = int(ds[3]), int(ds[5])
    b = (p4 + 2) % 10
    return f"{(p6 - 1) % 10}{b}{(b + 1) % 10}{(b + 2) % 10}"

def formula_mirror(number):
    ds = str(number)[-4:].zfill(4)
    mp = {0: 5, 1: 6, 2: 7, 3: 8, 4: 9, 5: 0, 6: 1, 7: 2, 8: 3, 9: 4}
    return "".join(str(mp[int(x)]) for x in ds)

def formula_rotation(number):
    digits = str(number)[-4:]
    return digits[-1] + digits[:-1]

def make_shift(k):
    def shift(number):
        ds = str(number)[-4:].zfill(4)
        return "".join(str((int(x) + k) % 10) for x in ds)
    return shift

def formula_historical_delta(number):
    if len(history) < 11: return "0000"
    deltas = []
    for i in range(len(history)-10, len(history)-1):
        prev_4d = str(history[i][1]).zfill(4)[-4:]
        next_4d = str(history[i+1][1]).zfill(4)[-4:]
        if not prev_4d.isdigit() or not next_4d.isdigit(): continue
        diff = [str((int(next_4d[j]) - int(prev_4d[j])) % 10) for j in range(4)]
        deltas.append("".join(diff))
    if not deltas: return "0000"
    most_common_delta = Counter(deltas).most_common(1)[0][0]
    current_base = str(number).zfill(6)[-4:]
    return "".join([str((int(current_base[k]) + int(most_common_delta[k])) % 10) for k in range(4)])

formulas = [
    ("Formula Neighbor", formula_neighbor), ("Formula 1", formula1),
    ("Shift +1", formula_shift1), ("Formula 4", formula4),
    ("Shift +9", make_shift(9)), ("Formula 5", formula5),
    ("Shift +6", make_shift(6)), ("Rotation", formula_rotation),
    ("Formula 12", formula12), ("Formula 3", formula3),
    ("Formula 8 (Time-Sync)", formula8), ("Shift +2", make_shift(2)),
    ("Formula 9", formula9), ("Shift +4", make_shift(4)),
    ("Formula 7", formula7), ("Shift +8", make_shift(8)),
    ("Formula 10", formula10), ("Shift +3", make_shift(3)),
    ("Formula 13", formula13), ("Formula 6", formula6),
    ("Mirror", formula_mirror), ("Shift +5", make_shift(5)),
    ("Formula 11", formula11), ("Formula 2", formula2),
    ("Formula 14", formula14), ("Shift +7", make_shift(7))
]

CORE_FORMULAS = [
    ("Shift +1", formula_shift1),
    ("Rotation", formula_rotation),
    ("Formula 8 (Time-Sync)", formula8),
    ("Historical Delta", formula_historical_delta),
]

def get_formula(name):
    return next((f for n, f in formulas if n == name), None)

# ============================================================
# 5. TOURNAMENT & RANKING ENGINE
# ============================================================

def _box_hits(prediction, actual):
    return sum((Counter(str(prediction)) & Counter(str(actual)[-4:])).values())

def score_core_formula(formula_name, formula_func, draws):
    if len(draws) < 2: return {"name": formula_name, "score": 0, "four_hits": 0, "three_hits": 0, "two_hits": 0, "tests": 0}
    score = four_hits = three_hits = two_hits = tests = 0
    for i in range(len(draws) - 1):
        base = str(draws[i][0])
        actual = get_lao_4d(draws[i + 1][1])
        target_date = draws[i + 1][2] if len(draws[i + 1]) > 2 else ""
        if actual is None: continue
        try: pred = str(formula_func(base, date_str=target_date)).zfill(4)[-4:]
        except: pred = str(formula_func(base)).zfill(4)[-4:]
        tests += 1
        h4, h3, h2 = _box_hits(pred, actual), _box_hits(pred[-3:], actual), _box_hits(pred[-2:], actual)
        if h4 >= 4: four_hits += 1; score += 100
        elif h4 >= 3: score += 45
        if h3 >= 3: three_hits += 1; score += 35
        elif h3 >= 2: three_hits += 1; score += 20
        if h2 >= 2: two_hits += 1; score += 15
    return {"name": formula_name, "score": score, "four_hits": four_hits, "three_hits": three_hits, "two_hits": two_hits, "tests": tests}

def final_formula_ranking(draws, base):
    ranking = []
    for name, func in CORE_FORMULAS:
        try: pred = str(func(base, date_str=None)).zfill(4)[-4:]
        except: pred = str(func(base)).zfill(4)[-4:]
        stats = score_core_formula(name, func, draws)
        ranking.append({**stats, "prediction": pred, "4D": pred, "3D": pred[-3:], "2D": pred[-2:]})
    ranking.sort(key=lambda x: (x["score"], x["three_hits"], x["two_hits"], x["four_hits"]), reverse=True)
    return ranking

def analyse_formulas(source=None):
    draws = valid_draws(source)
    if len(draws) < 2: return []
    results = []
    for name, func in formulas:
        s = Counter()
        total_score = tests = 0
        for i in range(len(draws) - 1):
            base = draws[i][0]
            actual = get_lao_4d(draws[i + 1][1])
            try: pred = str(func(base)).zfill(4)
            except: continue
            status, hit = classify_hit(pred, actual)
            s[status] += 1
            total_score += score_hit(hit)
            tests += 1
        if not tests: continue
        three_plus = s["4D"] + s["3D"]
        two_plus = three_plus + s["2D"]
        results.append({
            "name": name, "tests": tests, "4D": s["4D"], "3D": s["3D"],
            "2D": s["2D"], "1D": s["1D"], "MISS": s["MISS"],
            "3D_plus": three_plus, "2D_plus": two_plus,
            "3D_rate": three_plus / tests * 100, "2D_rate": two_plus / tests * 100,
            "score": total_score,
        })
    results.sort(key=lambda x: (-x["3D_plus"], -x["2D_plus"], -x["4D"], -x["score"], x["MISS"]))
    return results

def show_final_formula_ranking(draws, base, actual=None):
    ranking = final_formula_ranking(draws, base)
    print("\n" + "=" * 68)
    print("🏆 THE FINAL RANKING | CORE FORMULAS ONLY")
    print("=" * 68)
    print("สูตรที่ใช้: Shift +1 | Rotation | Formula 8 (Time-Sync) | Historical Delta")
    print("--------------------------------------------------------------------")
    print(f"{'Rank':<6}{'Formula':<22}{'4D':<8}{'3D':<8}{'2D':<8}{'Score':>7}")
    print("-" * 68)
    for i, item in enumerate(ranking, 1):
        print(f"{i:<6}{item['name']:<22}{item['4D']:<8}{item['3D']:<8}{item['2D']:<8}{item['score']:>7}")
    print("=" * 68)
# ============================================================
# 5.5 DYNAMIC CONSENSUS ENGINE (ฟังก์ชันกลางประมวลผลคำนวณ)
# ============================================================

def calculate_dynamic_consensus(draws):
    if not draws:
        return None
        
    base = str(draws[-1][0])
    four_digits = base[-4:].zfill(4)
    total_sum = sum(int(x) for x in base if x.isdigit())
    daily_num, day, prominent = get_daily_info()
    
    # 1. ถอดสมการคณิตศาสตร์ 26 สูตร
    formula_outputs = {}
    consensus_tracker = {str(i): [] for i in range(10)}
    
    for name, func in formulas:
        try: pred = str(func(base)).zfill(4)
        except: pred = "0000"
        formula_outputs[name] = pred
        for d in set(pred): 
            consensus_tracker[d].append(pred)

    # 2. จัดอันดับตัวเลขพ้อง (Consensus)
    sorted_consensus = sorted(
        [(d, len(lst), lst) for d, lst in consensus_tracker.items()],
        key=lambda x: (-x[1], int(x[0]))
    )
    
    # 3. คำนวณ Weighting System
    digit_scores = {str(i): float(count) * 10 for i, count, _ in sorted_consensus}
    for d in set(daily_num.replace(",", "").strip()):
        if d.isdigit():
            digit_scores[d] += DAILY_WEIGHT * 5
            
    top_digits_sorted = sorted(digit_scores.items(), key=lambda x: (-x[1], int(x[0])))
    
    # 4. Dynamic Threshold (75% ของค่าเฉลี่ย Top 3)
    if len(top_digits_sorted) >= 3:
        top_3_avg = sum([score for _, score in top_digits_sorted[:3]]) / 3
        threshold = top_3_avg * 0.75
    else:
        threshold = 50.0
        
    dynamic_qualified_digits = [d for d, score in top_digits_sorted if score >= threshold]
    if len(dynamic_qualified_digits) < 4:
        dynamic_qualified_digits = [d for d, score in top_digits_sorted[:4]]
        
    # 5. จัดกลุ่มเลขวิน
    win_2d = [f"{a}{b}" for a, b in itertools.combinations(dynamic_qualified_digits[:5], 2)]
    win_3d = [f"{a}{b}{c}" for a, b, c in itertools.combinations(dynamic_qualified_digits[:4], 3)]
    win_4d = [
        "".join(dynamic_qualified_digits[:4]), 
        "".join([dynamic_qualified_digits[1], dynamic_qualified_digits[0], dynamic_qualified_digits[2], dynamic_qualified_digits[3]])
    ]

    return {
        "base": base,
        "four_digits": four_digits,
        "total_sum": total_sum,
        "daily_num": daily_num,
        "day": day,
        "prominent": prominent,
        "formula_outputs": formula_outputs,
        "sorted_consensus": sorted_consensus,
        "top_digits_sorted": top_digits_sorted,
        "dynamic_qualified_digits": dynamic_qualified_digits,
        "win_2d": win_2d,
        "win_3d": win_3d,
        "win_4d": win_4d
    }
# ============================================================
# 6. FORWARD PREDICTION DISPLAY (MENU 8)
# ============================================================

def menu_ai_predictor():
    draws = valid_draws()
    if not draws:
        print("❌ ไม่มีข้อมูลประวัติ")
        return

    base = str(draws[-1][0])
    four_digits = base[-4:].zfill(4)
    total_sum = sum(int(x) for x in base if x.isdigit())
    daily_num, day, prominent = get_daily_info()
    actual_result = get_lao_4d(draws[-1][1]) if draws else None
    
    print("\n" + "=" * 68)
    print("🎯 FORWARD PREDICTION + 🌟 เลขเด่นประจำวัน + 🐾 นามสัตว์ลาวโบราณ")
    print("=" * 68)
    print(f"📅 วันประจำงวด : {day} | ชุดเลขประจำวัน : {daily_num}")
    print(f"🌟 เลขเด่นประจำวัน : {prominent}")
    print(f"📌 Base ล่าสุด     : {base} (ดึง 4 ตัวท้าย: {four_digits}) | ผลรวม: {total_sum}")
    print("-" * 68)
    
    print("⚙️ สเต็ป 1: ถอดสมการคณิตศาสตร์ 26 สูตร")
    formula_outputs = {}
    consensus_tracker = {str(i): [] for i in range(10)}
    
    for name, func in formulas:
        try: pred = str(func(base)).zfill(4)
        except: pred = "0000"
        formula_outputs[name] = pred
        for d in set(pred): consensus_tracker[d].append(pred)

    keys = list(formula_outputs.keys())
    for i in range(0, len(keys), 2):
        k1 = keys[i]
        v1 = formula_outputs[k1]
        line_str = f"  • {k1:<18} ➔ {v1}"
        if i + 1 < len(keys):
            k2 = keys[i+1]
            v2 = formula_outputs[k2]
            line_str += f"        | • {k2:<18} ➔ {v2}"
        print(line_str)

    print("-" * 68)
    print("🛡️ สเต็ป 2: ระบบ Consensus ร่อนหา \"ตัวยืน\"")
    
    sorted_consensus = sorted(
        [(d, len(lst), lst) for d, lst in consensus_tracker.items()],
        key=lambda x: (-x[1], int(x[0]))
    )
    
    medals = ["🥇", "🥈", "🥉", "🥉", "⭐", "⭐", "⭐", "⭐", "⭐", "⭐"]
    for idx, (digit, count, lst) in enumerate(sorted_consensus):
        sample_str = ", ".join(lst[:6]) + ("..." if len(lst) > 6 else "")
        print(f"  {medals[idx]} เจอเลข `{digit}`: ปรากฏ {count} ครั้ง ({sample_str})")

    print("-" * 68)
    show_final_formula_ranking(draws, base, actual_result)

    # ---------------- Weighting System ----------------
    digit_scores = {str(i): float(count) * 10 for i, count, _ in sorted_consensus}
    for d in set(daily_num.replace(",", "").strip()):
        if d.isdigit():
            digit_scores[d] += DAILY_WEIGHT * 5
            
    top_digits_sorted = sorted(digit_scores.items(), key=lambda x: (-x[1], int(x[0])))
    top_digits_str = " ".join([f"{d}({s:.1f})" for d, s in top_digits_sorted[:6]])
    
    # ============================================================
    # ระบบ DYNAMIC AUTO-CONSENSUS (Dynamic Threshold 75% of Top 3)
    # ============================================================
    # 1. หาเกณฑ์ตัดเชือกจาก 75% ของคะแนนเฉลี่ยกลุ่ม Top 3
    if len(top_digits_sorted) >= 3:
        top_3_avg = sum([score for d, score in top_digits_sorted[:3]]) / 3
        threshold = top_3_avg * 0.75
    else:
        threshold = 50.0
        
    dynamic_qualified_digits = [d for d, score in top_digits_sorted if score >= threshold]
    
    # หากผ่านเกณฑ์น้อยกว่า 4 ตัว ให้ดึงอย่างน้อย 4 ตัวแรก
    if len(dynamic_qualified_digits) < 4:
        dynamic_qualified_digits = [d for d, score in top_digits_sorted[:4]]
    
    # 2. สร้างชุดวิน (Win Sets) จากตัวเลขที่ผ่านเกณฑ์
    win_2d = [f"{a}{b}" for a, b in itertools.combinations(dynamic_qualified_digits[:5], 2)]
    win_3d = [f"{a}{b}{c}" for a, b, c in itertools.combinations(dynamic_qualified_digits[:4], 3)]
    win_4d = ["".join(dynamic_qualified_digits[:4]), "".join([dynamic_qualified_digits[1], dynamic_qualified_digits[0], dynamic_qualified_digits[2], dynamic_qualified_digits[3]])]

    # 3. แสดงผลหน้าจอ CLI
    print("-" * 68)
    print(f"⭐ TOP DIGITS (รวมพลังสถิติ + เลขเด่นประจำวัน)")
    print(top_digits_str)
    print("-" * 68)
    
    print(f"🎯 DYNAMIC AUTO-CONSENSUS (เจาะฐานเลขเด่น: {'-'.join(dynamic_qualified_digits)})")
    print("-" * 68)
    
    if win_2d:
        print(f"🔥 ชุด 2 ตัว ({len(win_2d)} ชุด) : {', '.join(win_2d)}")
        print("   🐾 นามสัตว์ลาวโบราณ (ตัวอย่างชุดเด่น):")
        for w2 in win_2d[:6]:
            animal_name = get_animal_name(w2)
            print(f"      • {w2} ➔ 【 {animal_name} 】")
            
        print("-" * 68)
        if win_3d: print(f"🔥 ชุด 3 ตัว : {', '.join(win_3d)}")
        if win_4d: print(f"🔥 ชุด 4 ตัว : {', '.join(win_4d)}")
    else:
        print("⚠️ ตัวเลขกระจายเกินไป ไม่สามารถจัดชุดวินได้")
        
    print("=" * 68)

# ============================================================
# 7. GUI DASHBOARD (MENU 7)
# ============================================================

def show_gui_dashboard():
    draws = valid_draws()
    data = calculate_dynamic_consensus(draws)
    if not data:
        print("❌ ไม่มีข้อมูลประวัติ")
        return

    # สร้างหน้าต่าง GUI ด้วย CustomTkinter
    ctk.set_appearance_mode("Dark")
    app = ctk.CTk()
    app.geometry("800x500")
    app.title("LAO AI Professional - Dynamic Dashboard")
    
    scroll_frame = ctk.CTkScrollableFrame(app, width=750, height=450)
    scroll_frame.pack(padx=15, pady=15, fill="both", expand=True)
    
    consensus_frame = ctk.CTkFrame(scroll_frame, corner_radius=12, fg_color="#2B2B2B", border_width=2, border_color="#D4AF37")
    consensus_frame.pack(pady=15, padx=15, fill="x")

    title_text = f"🎯 DYNAMIC AUTO-CONSENSUS (เจาะฐานเลขเด่น: {'-'.join(data['dynamic_qualified_digits'])})"
    ctk.CTkLabel(consensus_frame, text=title_text, font=("Tahoma", 18, "bold"), text_color="#F9F1A5").pack(pady=(15, 10))

    ctk.CTkFrame(consensus_frame, height=2, fg_color="#555555").pack(fill="x", padx=20, pady=5)

    ctk.CTkLabel(consensus_frame, text=f"🔥 ชุด 2 ตัว : {', '.join(data['win_2d'])}", font=("Tahoma", 16), text_color="#FFFFFF").pack(pady=5)
    ctk.CTkLabel(consensus_frame, text=f"🔥 ชุด 3 ตัว : {', '.join(data['win_3d'])}", font=("Tahoma", 16), text_color="#FFFFFF").pack(pady=5)
    ctk.CTkLabel(consensus_frame, text=f"🔥 ชุด 4 ตัว : {', '.join(data['win_4d'])}", font=("Tahoma", 18, "bold"), text_color="#FF6B6B").pack(pady=(5, 15))

    app.mainloop()

# ============================================================
# 8. OTHER MENUS & BACKTEST
# ============================================================

def detailed_core_formula_backtest(draws):
    print("\n" + "=" * 68)
    print("🧪 DETAILED BACKTEST (Historical Time-Sync Enabled)")
    print("=" * 68)
    for i in range(len(draws) - 1):
        base = draws[i][0]
        actual = get_lao_4d(draws[i+1][1])
        target_date = draws[i+1][2] if len(draws[i+1]) > 2 else ""
        print(f"\n📌 งวดที่ {i+1} | Date: {target_date} | Base: {base} ➔ Actual: {actual}")
        
        for name, func in CORE_FORMULAS:
            try:
                # เช็คเงื่อนไขส่ง date_str เฉพาะ Formula 8
                if "Time-Sync" in name:
                    pred = str(func(base, date_str=target_date)).zfill(4)[-4:]
                else:
                    pred = str(func(base)).zfill(4)[-4:]
                    
                hits = _box_hits(pred, actual)
                status = "🔥 4 ตัว" if hits >= 4 else "✅ 3 ตัว" if hits == 3 else "✅ เด่น" if hits == 2 else "❌"
                print(f"  • {name:<22} ➔ ยิงได้: {pred} | สถานะ: {status}")
            except Exception as e:
                print(f"  • {name:<22} ➔ Error: {e}")
    print("=" * 68)

def show_history():
    print("\n" + LINE)
    print("📚 HISTORY")
    print(LINE)
    for i, r in enumerate(history, 1):
        four = "WAIT" if r[1] == "WAIT" else get_lao_4d(r[1])
        date_str = r[2] if len(r) > 2 else ""
        print(f"{i:03d}. Base={r[0]} | Result={r[1]} | 4D={four} | Date={date_str}")
    print(SUBLINE, f"Total: {len(history)}")

def menu_update_result():
    idx = next((i for i, x in enumerate(history) if x[1] == "WAIT"), None)
    if idx is None:
        print("❌ ไม่มี WAIT")
        return
    result = input("ป้อนผลจริง 4 หรือ 6 หลัก: ").strip()
    if not result.isdigit() or len(result) < 4:
        print("❌ ผลไม่ถูกต้อง")
        return
    history[idx] = (history[idx][0], result, history[idx][2] if len(history[idx])>2 else "")
    save_history()
    print(f"✅ Result={result} | 4D={get_lao_4d(result)}")

def show_dashboard():
    daily, day, prominent = get_daily_info()
    print("\n" + LINE)
    print(f"🤖 LAO AI | {VERSION}")
    print(LINE)
    print(f"📚 History : {len(history)}")
    print(f"📅 วันนี้ : {day} | Daily Numbers : {daily}")
    print(f"🌟 เลขเด่นประจำวัน : {prominent}")
    print("🎯 Mode : Dynamic Auto-Consensus + Time-Sync Backtest")
    print(LINE)

def menu():
    print("\n1. อัปเดตผล")
    print("2. แสดง History")
    print("6. 🧪 Detailed Backtest (เช็คสูตรย้อนหลัง)")
    print("7. 🖥️ แสดงผลผ่านหน้าต่าง GUI Dashboard")
    print("8. 🎯 Forward Prediction (วิเคราะห์งวดล่าสุด)")
    print("12. 🐾 ดูตารางเลขนามสัตว์ลาวโบราณ")
    print("0. Exit")
    return input("\nเลือกเมนู : ").strip()

# ============================================================
# MAIN ENTRY POINT
# ============================================================

def main():
    global history
    history = load_history()
    while True:
        show_dashboard()
        c = menu()
        if c == "1": menu_update_result()
        elif c == "2": show_history()
        elif c == "6": detailed_core_formula_backtest(valid_draws())
        elif c == "7": show_gui_dashboard()
        elif c == "8": menu_ai_predictor()
        elif c == "12":
            print("\n" + LINE)
            for k, v in LAO_ANIMALS.items(): print(f"[{k}] : {v:<22}", end="\n" if int(k)%3==2 else "")
            print("\n" + LINE)
        elif c == "0":
            print("👋 Goodbye")
            break

if __name__ == "__main__":
    main()
