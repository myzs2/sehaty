# LinkedIn post (draft – Arabic)

🩺 صحتي: من مشروع تخرج لـ "مجلس" من الـ AI Agents

في Milestone #2 من تدريب Echo Inc، أعدت بناء مشروع تخرجي (مساعد طبي بالعامية المصرية) كنظام Multi-Agent بشكل production:

👨‍⚖️ رئيس مجلس (Supervisor) بيقرا السؤال ويوزعه على المتخصصين:
🚨 Triage: بيشتغل الأول دايماً، ولو فيه علامة خطر واضحة يقول "اتصل بـ 123" فوراً من غير ما يستنى الـ LLM
📚 Knowledge: بيدور في 5,185 جزء من MedlinePlus (Hybrid search + Rerank) ويرجّع المصادر
💊 Medicine Safety: التداخلات الدوائية والبدايل للأدوية المصرية، من الداتا مش من خيال الموديل
🧪 Lab: بيقارن أرقام التحاليل بالمعدلات بالكود
⏰ Care: التذكيرات، وبتتحفظ في متصفح المستخدم بس
✅ Reviewer: بيراجع كل اقتباس كلمة كلمة مع المصدر، ويطلّع قرار نهائي: مستوى الخطر + هل محتاج مراجعة دكتور

🏗️ Clean Architecture: core (Pydantic contracts + business rules) / agents / infra / web
🔁 تغيير مزود الـ LLM إعداد واحد، من غير ما ألمس أي agent
🧪 27 test بـ pytest + Docker، و99/100 في اختبار مستوى الخطر

🔗 GitHub: https://github.com/myzs2/sehaty
🔗 الديمو: قريب على Render (نسخة خفيفة مجانية)

#AI #MultiAgent #LangGraph #RAG #Pydantic #FastAPI #HealthTech #Egypt #EchoInc
