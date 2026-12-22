# MISTERZXN Clip Studio

เว็บตัดคลิปสำหรับใช้คนเดียว รันในเครื่อง (รับเฉพาะ localhost) วิดีโอไม่ถูกส่งออกไปไหน

## เปิดใช้
- **Windows**: ดับเบิลคลิก `start.bat` (ต้องมี Python 3.10+ ส่วน ffmpeg จะติดตั้งให้ผ่าน winget)
- **Mac**: `brew install ffmpeg python` แล้วดับเบิลคลิก `start.command`
- เปิดเอง: `pip install -r requirements.txt` แล้ว `python server.py` เข้า http://localhost:8765

ครั้งแรกที่ถอดเสียง โปรแกรมโหลดโมเดล Whisper `large-v3-turbo` ราว 1.6 GB ครั้งเดียว
เครื่องช้า ตั้งตัวแปร `CLIP_WHISPER=small` ได้ (เร็วขึ้น แต่สะกดไทยผิดมากขึ้น)
ถ้าโหลดค้าง ลองตั้ง `HF_HUB_DISABLE_XET=1`

## ทำอะไรได้
ตัดช่วงเงียบ · ถอดเสียงไทย · ตัดเทคซ้ำ/คำนับ · แก้และสลับประโยค · แยกหลายคลิป · จัดเฟรมตามหน้าคนพูด ·
ซูม · เสียงเอฟเฟกต์ (ไม่มีดนตรี) · รูปแทรก · Hook · ซับ 4 สไตล์ · บันทึก MP4 มี/ไม่มีซับ และ SRT

## ไฟล์
- `server.py` เว็บเซิร์ฟเวอร์ · `pipeline.py` ขั้นตอนตัดต่อ · `web/` หน้าเว็บ
- `engine/` สคริปต์ซูม/เสียงจากสกิล misterzxn-story-motion, เสียง SFX Kit (CC0), ตัวจับหน้า YuNet (MIT)
- `fonts/` ฟอนต์จาก Google Fonts (OFL) · `data/` โปรเจกต์และคลิป (ไม่ขึ้น git)
