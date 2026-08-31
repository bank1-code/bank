# دفتر الإيداع والسحب السحابي

تطبيق ويب  عربي بسيط وخاص لإدارة الإيداعات والمسحوبات والبيان، مع رصيد تلقائي وتقارير يومية أو بين تاريخين.

## الوظائف

- تسجيل دخول بكلمة مرور تُنشأ عند أول تشغيل.
- إضافة إيداع أو سحب مع التاريخ والبيان.
- تعديل العملية أو حذفها.
- حساب الرصيد تلقائيًا حتى عند تعديل عملية قديمة.
- تقرير يومي أو بين تاريخين.
- طباعة التقرير أو حفظه PDF من المتصفح.
- تنزيل التقرير بصيغة CSV.
- تصميم عربي متجاوب للجوال والكمبيوتر.
- قاعدة بيانات SQLite محفوظة في ملف واحد.

## النشر على Railway

التعليمات العربية الكاملة موجودة في:

```text
DEPLOY_RAILWAY_AR.md
```

المتغيرات المطلوبة:

```text
SECRET_KEY=<قيمة عشوائية طويلة>
DATABASE_PATH=/app/data/cashbook.db
COOKIE_SECURE=1
```

اربط Railway Volume بالمسار:

```text
/app/data
```

## التشغيل محليًا

```bash
python app.py
```

ثم افتح:

```text
http://127.0.0.1:5000
```

## Docker

```bash
docker build -t cloud-cashbook .
docker run --rm -p 5000:5000 \
  -e SECRET_KEY="نص-عشوائي-طويل-وسري" \
  -e COOKIE_SECURE=0 \
  -e DATABASE_PATH=/app/data/cashbook.db \
  -v cashbook_data:/app/data \
  cloud-cashbook
```

## النسخ الاحتياطي

قاعدة البيانات كاملة في:

```text
/app/data/cashbook.db
```
