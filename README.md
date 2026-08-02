# تشغيل الـ Backend محليًا

## المتطلبات
- Python 3.11+
- PostgreSQL 15+ يشتغل محليًا أو على سيرفر

## الخطوات

```bash
cd backend
python -m venv venv
source venv/bin/activate      # على Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# افتح .env وعدّل DATABASE_URL و JWT_SECRET_KEY على الأقل

# أنشئ قاعدة البيانات وطبّق الجداول (استخدم ملف docs/DATABASE_SCHEMA.sql مباشرة بالمرحلة الحالية):
psql -U postgres -c "CREATE DATABASE coffee_roastery;"
psql -U postgres -d coffee_roastery -f ../docs/DATABASE_SCHEMA.sql

# لازم نضيف صفوف roles الأساسية يدويًا أول مرة إذا الملف ما نفذها (موجودة فعليًا بأول السكربت):
# INSERT INTO roles (name) VALUES ('owner'), ('employee'), ('customer');

uvicorn app.main:app --reload --port 8000
```

بعدها الـ API يشتغل على: `http://localhost:8000`
والتوثيق التفاعلي (Swagger) تلقائيًا على: `http://localhost:8000/docs`

## تجربة سريعة

```bash
# تسجيل عميل جديد
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"full_name":"أحمد","phone":"96899999999","password":"pass1234"}'

# تسجيل دخول
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"phone":"96899999999","password":"pass1234"}'
```

## ملاحظة مهمة: إنشاء أول حساب Owner

النظام حاليًا يسجّل كل مستخدم جديد كـ `customer` تلقائيًا (هذا هو السلوك الآمن الصحيح — لا يمكن لأي شخص يسجل نفسه أن يصبح مالكًا). لإنشاء أول حساب Owner، نفّذ هذا مباشرة بقاعدة البيانات بعد تسجيل حسابك العادي:

```sql
UPDATE users SET role_id = (SELECT id FROM roles WHERE name = 'owner')
WHERE phone = '96899999999';
```

## ما تم بناؤه في هذه المرحلة (Phase 2)
- ✅ الاتصال بقاعدة البيانات (SQLAlchemy)
- ✅ نظام تسجيل/دخول آمن (bcrypt + JWT + Refresh Token + Rate Limiting)
- ✅ حماية RBAC حقيقية على مستوى الـ API (`require_role`)
- ✅ لوحة تحكم المالك: مبيعات يومي/أسبوعي/شهري، ربح صافي تقريبي، عدد الطلبات والعملاء، المنتجات الأكثر مبيعًا، تنبيهات المخزون المنخفض

## ما لم يُبنَ بعد (المراحل القادمة)
- Alembic migrations (حاليًا نطبّق DATABASE_SCHEMA.sql مباشرة كبداية سريعة)
- Products/Inventory/Coffee Batches CRUD APIs
- Orders/Cart/Checkout + Thawani Payment integration
- Discount Codes, Subscriptions, Referrals APIs
- WhatsApp integration (رسائل تلقائية حسب حالة الطلب)
- Finance reports export (PDF/Excel)
- Frontend (Next.js) بالكامل
