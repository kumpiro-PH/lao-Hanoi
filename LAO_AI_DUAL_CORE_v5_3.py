# ============================================================
# LAO AI PROFESSIONAL - DUAL-CORE TOP-DOWN EDITION (v5.3)
# ============================================================

import csv
import os
from datetime import datetime
from collections import Counter

VERSION = "5.3 (Top-Down + Full Formula Display)"
HISTORY_FILE = "history_lao.csv"

LINE = "=" * 68
SUBLINE = "-" * 68

# ============================================================
# 1. HELPERS & NORMALIZATION
# ============================================================

def get_lao_4d(result):
    result = str(result).strip()
    if not result.isdigit():
        return None
    return result[-4:].zfill(4)

def valid_base(value):
    value = str(value).strip()
    return len(value) == 6 and value.isdigit()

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
                if base.lower() == "base" or not valid_base(base):
                    continue
                if result != "WAIT" and (not result.isdigit() or len(result) < 4):
                    continue
                data.append((base, result))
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
        if len(x) == 2 and x[1] != "WAIT" and get_lao_4d(x[1]) is not None
    ]

# ============================================================
# 2. CORE FORMULAS & TOP-DOWN ENGINE
# ============================================================

def formula8(number):
    digits = [int(x) for x in str(number)]
    total = sum(digits)
    return f"{(total * 123) % 10000:04d}"

def formula_rotation(number):
    digits = str(number)[-4:]
    return digits[-1] + digits[:-1]

def make_shift(k):
    def shift(number):
        ds = str(number)[-4:].zfill(4)
        return "".join(str((int(x) + k) % 10) for x in ds)
    return shift

formula_shift1 = make_shift(1)

def formula_historical_delta(number, history_subset):
    if len(history_subset) < 11:
        return "0000"
    deltas = []
    for i in range(len(history_subset)-10, len(history_subset)-1):
        prev_4d = str(history_subset[i][1]).zfill(4)[-4:]
        next_4d = str(history_subset[i+1][1]).zfill(4)[-4:]
        if not prev_4d.isdigit() or not next_4d.isdigit(): 
            continue
        diff = [str((int(next_4d[j]) - int(prev_4d[j])) % 10) for j in range(4)]
        deltas.append("".join(diff))
    if not deltas:
        return "0000"
    most_common_delta = Counter(deltas).most_common(1)[0][0]
    current_base = str(number).zfill(6)[-4:]
    prediction = "".join([str((int(current_base[k]) + int(most_common_delta[k])) % 10) for k in range(4)])
    return prediction

def formula_dual_core_ensemble(base_number, history_subset):
    """ระบบพยากรณ์แบบ Top-Down พร้อมผสาน 3D Catalyst (Formula 8)"""
    p_delta = str(formula_historical_delta(base_number, history_subset)).zfill(4)
    p_shift1 = str(formula_shift1(base_number)).zfill(4)
    p_f8 = str(formula8(base_number)).zfill(4)  # 🚀 3D Catalyst (Formula 8)
    p_rot = str(formula_rotation(base_number)).zfill(4)
    
    # ดึงชุด 3D จากทุกสูตร รวมถึงเน้นย้ำเลขจาก 3D Catalyst (p_f8)
    core_3d = list(dict.fromkeys([
        p_f8[-3:], p_f8[-3:][::-1],             # ดัน 3D Catalyst ขึ้นมาเป็นอันดับแรก
        p_delta[-3:], p_delta[-3:][::-1],
        p_shift1[-3:], p_shift1[-3:][::-1],
        p_rot[-3:], p_rot[-3:][::-1]
    ]))
    
    core_2d = list(dict.fromkeys([
        p_f8[-2:], p_f8[-2:][::-1],             # ดึง 2D จาก Catalyst ด้วย
        p_delta[-2:], p_delta[-2:][::-1],
        p_shift1[-2:], p_shift1[-2:][::-1],
        p_rot[-2:], p_rot[-2:][::-1]
    ]))
    
    # 🌟 ปรับน้ำหนัก Ensemble: เพิ่มสัดส่วนความถี่ของ Formula 8 (p_f8) เพื่อดึงตัวเลข 3D
    digit_counter = Counter(p_delta * 2 + p_shift1 * 2 + p_f8 * 2 + p_rot)
    sorted_digits = sorted(digit_counter.items(), key=lambda x: (-x[1], int(x[0])))
    unified_4d = "".join([d for d, _ in sorted_digits[:4]])
    
    return {
        "p_delta": p_delta,
        "p_shift1": p_shift1,
        "p_f8": p_f8,  # ส่งค่า 3D Catalyst ไปแสดงผล
        "p_rot": p_rot,
        "core_3d": core_3d,
        "core_2d": core_2d,
        "unified_4d": unified_4d,
        "unified_3d": unified_4d[-3:],
        "unified_2d": unified_4d[-2:],
        "unified_rev2": unified_4d[-2:][::-1]
    }

def _box_hits(prediction, actual):
    prediction = str(prediction)
    actual = str(actual)[-4:]
    return sum((Counter(prediction) & Counter(actual)).values())

# ============================================================
# 3. MENU FEATURES (UPDATE RESULT & DETAILED BACKTEST)
# ============================================================

def menu_update_result():
    idx = next((i for i, x in enumerate(history) if x[1] == "WAIT"), None)
    
    if idx is None:
        print("⚠️ ไม่พบสถานะ WAIT ในระบบ กรุณาป้อนเลขฐานใหม่เพื่อบันทึกงวดใหม่")
        base = input("ป้อนเลขฐาน 6 หลัก: ").strip()
        if not valid_base(base):
            print("❌ เลขฐานไม่ถูกต้อง (ต้องเป็นตัวเลข 6 หลัก)")
            return
        result = input("ป้อนผลรางวัลจริง 4 หรือ 6 หลัก (หรือพิมพ์ WAIT หากยังไม่ออก): ").strip()
        if result.upper() != "WAIT" and (not result.isdigit() or len(result) < 4):
            print("❌ ผลรางวัลไม่ถูกต้อง")
            return
        history.append((base, result))
        save_history()
        print(f"✅ บันทึกสำเร็จ: Base={base} | Result={result}")
        return

    result = input(f"ป้อนผลรางวัลจริง (สำหรับ Base: {history[idx][0]}) 4 หรือ 6 หลัก: ").strip()
    if not result.isdigit() or len(result) < 4:
        print("❌ ผลรางวัลไม่ถูกต้อง")
        return
    history[idx] = (history[idx][0], result)
    save_history()
    print(f"✅ อัปเดตผลรางวัลสำเร็จ: Result={result} | 4D={get_lao_4d(result)}")

def check_flexible_status(pred, actual):
    actual_2d = actual[-2:]
    actual_3d = actual[-3:]
    pred_2d = pred[-2:]
    pred_2d_rev = pred_2d[::-1]
    pred_3d = pred[-3:]

    if pred == actual:
        return "🔥 เข้า 4 ตัวตรง"
    elif pred_2d == actual_2d or pred_2d_rev == actual_2d:
        return f"✅ เข้า 2 ตัวท้าย ({pred_2d})"
    elif pred_3d == actual_3d or _box_hits(pred_3d, actual_3d) >= 3:
        return "✅ เข้า 3 ตัวท้าย"
    elif _box_hits(pred, actual) >= 2:
        return "✅ เข้าเลขเด่น (2 ตัว)"
    else:
        return "❌ หลุด"

def detailed_core_formula_backtest():
    draws = valid_draws()
    if len(draws) < 2:
        print("❌ ต้องมีประวัติผลออกแล้วอย่างน้อย 2 งวดจึงจะทำ Backtest ได้")
        return

    print("\n" + LINE)
    print("🧪 BACKTEST - ตรวจสอบย้อนหลังสูตรหลัก & STRATEGY (REVERSE + 3D CATALYST)")
    print(LINE)

    core_funcs = [
        ("Shift +1", lambda b, h: str(formula_shift1(b)).zfill(4)),
        ("Historical Delta", lambda b, h: str(formula_historical_delta(b, h)).zfill(4)),
        ("Formula 8 (3D Catalyst)", lambda b, h: str(formula8(b)).zfill(4)),
        ("Rotation", lambda b, h: str(formula_rotation(b)).zfill(4)),
    ]

    # เก็บสถิติตรวจสอบกลยุทธ์วินตัวเลข
    stats_top6 = Counter()
    stats_top4 = Counter()

    def classify_group_hit(prediction_set, answer):
        ans = get_lao_4d(answer)
        if not ans: return "MISS"
        if all(d in prediction_set for d in ans): return "4D"
        if all(d in prediction_set for d in ans[-3:]): return "3D"
        if all(d in prediction_set for d in ans[-2:]) or all(d in prediction_set for d in ans[:2]): return "2D"
        return "MISS"

    for i in range(len(draws) - 1):
        base = draws[i][0]
        actual = get_lao_4d(draws[i + 1][1])
        history_subset = draws[:i + 1]

        print(f"\n📌 งวดที่ {i+1} | เลขฐาน: {base} ➔ ออกจริง: {actual}")
        print(SUBLINE)

        for name, func in core_funcs:
            pred = func(base, history_subset)
            status = check_flexible_status(pred, actual)
            print(f"  • {name:<23} ➔ ทาย: {pred} | สถานะ: {status}")

        ens = formula_dual_core_ensemble(base, history_subset)
        ens_pred = ens["unified_4d"]
        ens_status = check_flexible_status(ens_pred, actual)
        print(f"  ⭐ [Ensemble ชุดเด่น]         ➔ ทาย: {ens_pred} | สถานะ: {ens_status}")

        # รันจำลองระบบคะแนน Strategy (Reverse + 3D Catalyst) เพื่อเก็บบันทึกสถิติ
        # สร้างคะแนนจำลองจากความถี่และ 3D Catalyst
        p_delta = str(formula_historical_delta(base, history_subset)).zfill(4)
        p_shift1 = str(formula_shift1(base)).zfill(4)
        p_f8 = str(formula8(base)).zfill(4)
        p_rot = str(formula_rotation(base)).zfill(4)
        
        digit_counter = Counter(p_delta * 2 + p_shift1 * 2 + p_f8 * 3 + p_rot) #ให้น้ำหนัก F8 สูงขึ้น
        ranked = sorted(digit_counter.items(), key=lambda x: (-x[1], int(x[0])))[:6]
        ranked = sorted(ranked, key=lambda x: (x[1], int(x[0]))) # Reverse Strategy (เอาคะแนนน้อยขึ้นก่อน)
        
        top6_set = "".join([d for d, _ in ranked])
        top4_set = top6_set[:4]

        hit_6 = classify_group_hit(top6_set, actual)
        hit_4 = classify_group_hit(top4_set, actual)
        
        stats_top6[hit_6] += 1
        stats_top4[hit_4] += 1
        
        print(f"  🔥 [Strategy Top 6]          ➔ วิน: {top6_set} | ผลวิน: {hit_6}")
        print(f"  🔥 [Strategy Reverse 4]     ➔ เน้น: {top4_set} | ผลเน้น: {hit_4}")

    total_tests = len(draws) - 1
    print("\n" + LINE)
    print(f"📊 สรุปผลภาพรวม Strategy Backtest (จากทั้งหมด {total_tests} งวด)")
    print(LINE)
    print("🎯 วินชุด Top 6 (6 ตัว):")
    print(f"   • เข้า 4D : {stats_top6['4D']} งวด | เข้า 3D : {stats_top6['3D']} งวด | เข้า 2D : {stats_top6['2D']} งวด")
    print("🔥 วินชุด Reverse Lead (4 ตัวเน้น):")
    print(f"   • เข้า 4D : {stats_top4['4D']} งวด | เข้า 3D : {stats_top4['3D']} งวด | เข้า 2D : {stats_top4['2D']} งวด")
    print(LINE)

def menu_ensemble_predictor():
    draws = valid_draws()
    if not draws:
        print("❌ ไม่พบข้อมูลประวัติในระบบ")
        return

    base = draws[-1][0]
    res = formula_dual_core_ensemble(base, draws)

    print("\n" + LINE)
    print("🎯 DUAL-CORE PREDICTION + 3D CATALYST (Top-Down)")
    print(LINE)
    print(f"📌 Base ล่าสุด : {base}")
    print(SUBLINE)

    print("⭐ 1. เลือกชุด 4D โดยตรงจากสูตรหลัก:")
    print(f"   • Historical Delta    ➔ {res['p_delta']}")
    print(f"   • Shift +1            ➔ {res['p_shift1']}")
    print(f"   • 🚀 3D Catalyst (F8) ➔ {res['p_f8']}")
    print(f"   • Rotation            ➔ {res['p_rot']}")

    print()
    print("🎯 2. เจาะชุด 3D โดยตรงจากแต่ละสูตร (เน้น 3D Catalyst เป็นหลัก):")
    print(f"   {' / '.join(res['core_3d'])}")

    print()
    print("🎯 3. เจาะชุด 2D โดยตรงจากแต่ละสูตร (ตรง/กลับ):")
    print(f"   {' / '.join(res['core_2d'])}")

    print()
    print("🔥 4. รวมเป็น Ensemble ชุดเดียว (ผสานความถี่ร่วมกับ Formula 8):")
    print(f"   • 4D ตรง/โต๊ด : {res['unified_4d']}")
    print(f"   • 3D ตัวท้าย   : {res['unified_3d']}")
    print(f"   • 2D ตัวท้าย   : {res['unified_2d']} (กลับ: {res['unified_rev2']})")
    print("====================================================================")

def show_history():
    print("\n" + LINE)
    print("📚 HISTORY")
    print(LINE)
    for i, (base, res) in enumerate(history, 1):
        four = "WAIT" if res == "WAIT" else get_lao_4d(res)
        print(f"{i:03d}. Base={base} | Result={res} | 4D={four}")
    print(SUBLINE, f"Total: {len(history)}")

def menu_delete():
    show_history()
    try:
        idx = int(input("เลือกลำดับที่ต้องการลบ: ")) - 1
        if 0 <= idx < len(history):
            print("ลบรายการ:", history.pop(idx))
            save_history()
    except Exception:
        print("❌ รายการไม่ถูกต้อง")

# ============================================================
# MAIN CONTROLLER
# ============================================================

def menu():
    print("\n1. 🔄 อัปเดตผลรางวัล / เพิ่มงวดใหม่")
    print("2. 📚 แสดงประวัติทั้งหมด (History)")
    print("3. 🎯 รันพยากรณ์ Top-Down (เจาะลึกสูตรหลัก)")
    print("4. 🧪 Backtest (ตรวจสอบย้อนหลังสูตรหลัก)")
    print("5. 🗑️ ลบข้อมูลในประวัติ")
    print("0. ออกจากโปรแกรม")
    return input("\nเลือกเมนู : ").strip()

def main():
    global history
    history = load_history()
    while True:
        print("\n" + LINE)
        print(f"🤖 LAO AI | {VERSION}")
        print(LINE)
        c = menu()
        if c == "1":
            menu_update_result()
        elif c == "2":
            show_history()
        elif c == "3":
            menu_ensemble_predictor()
        elif c == "4":
            detailed_core_formula_backtest()
        elif c == "5":
            menu_delete()
        elif c == "0":
            print("👋 Goodbye")
            break
        else:
            print("❌ เมนูไม่ถูกต้อง")

if __name__ == "__main__":
    main()
