# تشغيل الأكاديمية على Windows

## الطريقة الأسهل (بدون أي تثبيت)
1. افتح رابط HTTPS المنشور في Chrome أو Edge.
2. لتثبيته كتطبيق على سطح المكتب: قائمة المتصفح ← «تثبيت التطبيق» / Install app.

## تشغيل محلي من الملفات
1. فك ضغط الحزمة في مجلد واحد كما هو (لا تنقل ملفًا منفردًا).
2. شغّل خادمًا محليًا من مجلد الحزمة، مثلًا: `python -m http.server 8080`
3. افتح `http://localhost:8080` — فتح index.html مباشرة بنقرة مزدوجة يعمل جزئيًا لكنه يعطل التخزين والـ PWA.

## استخدام بيانات المصنع
- Excel: ملفات CSV وXLSX داخل `assets/MAKKOUK_ACADEMY/03_Practice_Data`.
- SQL: افتح `MAKKOUK_FACTORY.sqlite` أو `INDUSTRIAL_V2/makkouk_industrial_v2.sqlite` في DB Browser for SQLite. ملاحظة: الأعمدة مخزنة TEXT للتوافق التعليمي — استخدم CAST عند الجمع.
- Python: سكربتات `07_Scripts` تعمل بـ Python قياسي.
