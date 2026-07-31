# النشر على GitHub وRailway

## 1) رفع المشروع إلى GitHub

أنشئ مستودعًا جديدًا، ويفضل أن يكون **Private**، ولا تضف README أو .gitignore عند الإنشاء لأنهما موجودان في المشروع.

افتح الطرفية داخل هذا المجلد ونفّذ:

```bash
git init
git add .
git commit -m "Initial cloud cashbook"
git branch -M main
git remote add origin https://github.com/USERNAME/cloud-cashbook.git
git push -u origin main
```

استبدل `USERNAME` باسم حسابك في GitHub.

> ارفع **محتويات هذا المجلد** إلى جذر المستودع، بحيث يظهر `Dockerfile` و`app.py` مباشرة في الصفحة الرئيسية للمستودع.

## 2) إنشاء المشروع في Railway

1. افتح Railway واختر **New Project**.
2. اختر **Deploy from GitHub repo**.
3. اربط حساب GitHub، ثم اختر المستودع.
4. سيكتشف Railway ملف `Dockerfile` وملف `railway.json` تلقائيًا.

## 3) متغيرات البيئة

من خدمة التطبيق افتح **Variables** وأضف:

```text
SECRET_KEY=<قيمة عشوائية طويلة>
DATABASE_PATH=/app/data/cashbook.db
COOKIE_SECURE=1
```

لا تضف `PORT` يدويًا؛ Railway يضبطه تلقائيًا والتطبيق يقرأه.

لتوليد `SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## 4) إضافة التخزين الدائم

أضف **Volume** إلى نفس خدمة التطبيق، واجعل **Mount Path**:

```text
/app/data
```

هذه الخطوة إلزامية لأن قاعدة البيانات SQLite موجودة في:

```text
/app/data/cashbook.db
```

بدون Volume قد تفقد البيانات بعد إعادة النشر أو إعادة تشغيل الخدمة.

## 5) إنشاء رابط الموقع

من إعدادات الخدمة افتح **Networking** واضغط **Generate Domain**.

افتح الرابط؛ في أول زيارة سيطلب التطبيق إنشاء كلمة مرور خاصة بك.

## 6) التحقق

افتح:

```text
https://YOUR-DOMAIN.railway.app/health
```

يجب أن يظهر:

```json
{"status":"ok"}
```

## 7) النسخ الاحتياطي

فعّل نسخ Volume الاحتياطية من إعدادات Railway. قاعدة البيانات كاملة محفوظة في الملف:

```text
/app/data/cashbook.db
```

## تحديث التطبيق لاحقًا

بعد تعديل الملفات:

```bash
git add .
git commit -m "Update application"
git push
```

سيبدأ Railway نشر نسخة جديدة تلقائيًا من الفرع المرتبط.
