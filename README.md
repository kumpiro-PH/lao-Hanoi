# Unified Lottery AI — ThaiORC Data Center

## เริ่มต้นใช้งาน
```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run unified_lottery_data_center.py
```

## ไฟล์ข้อมูล
- `data/history_lao.csv`: วันที่, เลข 6 หลัก, 3 ตัวบน, 2 ตัวบน, 2 ตัวล่าง
- `data/history_hanoi.csv`: วันที่, รางวัลพิเศษ, รางวัลที่ 1, 3 ตัวบน, 2 ตัวล่าง
- `data/sync_log.csv`: ประวัติการ Sync

เลขทั้งหมดเก็บเป็นข้อความ (string) เพื่อรักษาเลข 0 ด้านหน้า
และแยกฐานข้อมูลหวยลาว/ฮานอยออกจากกัน

## ข้อจำกัดในรุ่นเริ่มต้น
ตัวเชื่อมต่ออ่านตาราง HTML จากหน้า ThaiORC แบบแบ่งหน้า เมื่อเว็บไซต์เปลี่ยนโครงสร้าง
หรือบล็อกการเรียกอัตโนมัติ อาจต้องปรับตัวอ่านตารางใหม่
รุ่นนี้ยังไม่แก้ไขสูตรเดิม และยังไม่แปลงผลหวยลาวไปเป็นรูปแบบ legacy 4 หลัก
เพราะต้องยืนยันก่อนว่าโปรแกรมลาวเดิมใช้คอลัมน์ใดเป็นผล 4 หลัก
