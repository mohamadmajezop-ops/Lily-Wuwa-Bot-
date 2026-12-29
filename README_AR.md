# Lily — Wuthering Waves Discord Bot

هذه نسخة البداية من مشروع Lily. تحتوي على:
- `/ping` لاختبار اتصال البوت.
- `/شخصيات` لمحاولة جلب قائمة الشخصيات من Resonance REST API.
- ردود خاصة بالمستخدم (Ephemeral).

## تشغيل محلياً أو على استضافة Python

1. ثبّت Python 3.11 أو أحدث.
2. ثبّت الحزم:
   `pip install -r requirements.txt`
3. انسخ `.env.example` إلى ملف باسم `.env`.
4. ضع Bot Token داخل `.env` بعد `DISCORD_TOKEN=`.
5. شغّل:
   `python bot.py`

## حماية الرمز
- لا ترسل Bot Token لأي شخص.
- لا ترفع ملف `.env` إلى GitHub.
- إذا انكشف الرمز، أعد توليده من Discord Developer Portal فوراً.

## ملاحظات التطوير
هذه نسخة تأسيسية لا تحتوي بعد على أدلة البناء الكاملة أو مراحل Next/Previous.
سنضيف ذلك بعد اختبار اتصال البوت ومصدر البيانات. يجب التحقق من استجابة API الفعلية قبل بناء واجهة الشخصيات النهائية.
