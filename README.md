# FTTHTicket

نظام تكتات لشركة FTTH Fiber. الواجهة والخلفية صفحات خادم، بدون API.

## التشغيل

```bash
cd /home/storm/FTTHTicket
.venv/bin/python app.py
```

يفتح على المنفذ 5055.

## الدخول

- `admin` مدير · كلمة المرور `ftth123`

## الصفحات

- الداشبورد
- التكتات
- OLT: أجهزة التخطيط مع OLT Board وOLT Port
- Ring: 3 Ring، كل Ring فيه 288 Core على 24 Feeder tube و12 Fiber لكل tube
- ODF: 6 ODF، كل واحدة 144 Core
- FDT: تخطيط FDT مع مسار Core، والحالة Active أو Backup حسب Gpon active
- FAT: كل FAT مرتبط بـ FDT
- ورك سكجول
- الشفتات
- البصمات
- الإجازات
- الزمنيات
- الموظفون
- الأقسام
