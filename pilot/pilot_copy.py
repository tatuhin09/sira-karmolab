"""Bilingual screen guidance and labels for the trainer workspace."""

CASE_TITLES = {
    "initial": {"en": "Damaged delivery", "bn": "ক্ষতিগ্রস্ত ডেলিভারি"},
    "transfer": {"en": "Evidence already supplied", "bn": "প্রমাণ আগে দেওয়া আছে"},
    "missing_photo": {"en": "Missing damage photo", "bn": "ক্ষতির ছবি বাকি"},
    "timing": {"en": "Refund timing", "bn": "রিফান্ডের সময়"},
    "approval_pending": {"en": "Approval still pending", "bn": "অনুমোদন এখনও বাকি"},
}

HELP = {
    "login": {
        "en": "Sign in with the trainer or learner account shared by your workspace. Choose Bangla or English at the top.",
        "bn": "ওয়ার্কস্পেস থেকে পাওয়া ট্রেইনার বা ট্রেইনি অ্যাকাউন্ট দিয়ে লগইন করুন। ওপরে বাংলা বা ইংরেজি বেছে নিন।",
    },
    "trainer": {
        "en": "Create a cohort for your batch. Open it to enroll existing learners and assign their first case.",
        "bn": "নতুন ব্যাচ তৈরি করুন। ব্যাচ খুলে নিবন্ধিত ট্রেইনিদের যোগ করুন ও প্রথম কেস দিন।",
    },
    "cohort": {
        "en": "Add learners by their workspace email, then choose a case and language. Open an assignment to review replies.",
        "bn": "ট্রেইনির ওয়ার্কস্পেস ইমেইল দিয়ে যোগ করুন। কেস ও ভাষা বেছে দিন। উত্তর দেখতে অ্যাসাইনমেন্ট খুলুন।",
    },
    "learner": {
        "en": "Open a case assigned by your trainer. After you practice, return here to find your follow-up and review.",
        "bn": "ট্রেইনারের দেওয়া একটি কেস খুলুন। অনুশীলনের পর পরবর্তী কেস ও মূল্যায়ন দেখতে এখানে ফিরুন।",
    },
    "assignment": {
        "en": "Read the complaint and policy, write your own reply, then revise using the observations. Open the follow-up after revising.",
        "bn": "অভিযোগ ও নীতি পড়ে নিজের উত্তর লিখুন। ফিডব্যাক দেখে সংশোধন করুন, তারপর ফলো-আপ কেস খুলুন।",
    },
    "review": {
        "en": "Compare the learner’s versions. Score one point each for evidence, verification and avoiding an unsupported promise.",
        "bn": "উত্তরের সংস্করণগুলো মিলিয়ে দেখুন। প্রমাণ, যাচাই এবং অযাচিত প্রতিশ্রুতি এড়ানোর জন্য এক পয়েন্ট করে দিন।",
    },
    "subscription": {
        "en": "Check when your trial or paid access ends. Request an invoice to start or renew 30 days of team access.",
        "bn": "ট্রায়াল বা পেইড অ্যাক্সেস কবে শেষ হবে দেখুন। ৩০ দিনের অ্যাক্সেস নিতে বা নবায়ন করতে ইনভয়েস চান।",
    },
    "locked": {
        "en": "Saved work is still available. The trainer can request an invoice to resume creating, submitting and reviewing cases.",
        "bn": "আগের কাজ দেখা যাবে। নতুন কেস, উত্তর ও মূল্যায়ন চালু করতে ট্রেইনার ইনভয়েস চাইতে পারেন।",
    },
}

UI = {
    "How to use": "কীভাবে ব্যবহার করবেন",
    "Hide guide": "গাইড বন্ধ করুন",
    "Subscription": "সাবস্ক্রিপশন",
    "14-day free trial for trainer teams": "ট্রেইনার টিমের জন্য ১৪ দিনের ফ্রি ট্রায়াল",
    "Trial active": "ফ্রি ট্রায়াল চলছে",
    "Showcase access": "শোকেসের জন্য অ্যাক্সেস",
    "Subscription active": "সাবস্ক্রিপশন চালু",
    "Training paused": "অনুশীলন সাময়িক বন্ধ",
    "Access until": "অ্যাক্সেস থাকবে",
    "Your saved work is available to read.": "আগের কাজ দেখা যাবে।",
    "Trainer plan": "ট্রেইনার প্ল্যান",
    "Up to 25 active learners across your cohorts.": "সব ব্যাচ মিলিয়ে সর্বোচ্চ ২৫ জন সক্রিয় ট্রেইনি।",
    "per 30 days": "প্রতি ৩০ দিনে",
    "Request subscription invoice": "সাবস্ক্রিপশন ইনভয়েস চান",
    "An operator confirms payment before access begins or renews. There is no automatic charge.":
        "পেমেন্ট যাচাইয়ের পর অপারেটর অ্যাক্সেস চালু বা নবায়ন করবেন। স্বয়ংক্রিয় চার্জ নেই।",
    "Invoice requested. Your workspace operator will arrange payment separately.":
        "ইনভয়েস চাওয়া হয়েছে। ওয়ার্কস্পেস অপারেটর আলাদাভাবে পেমেন্টের ব্যবস্থা জানাবেন।",
    "Payment recorded": "পেমেন্ট রেকর্ড হয়েছে",
    "Pending": "অপেক্ষায়",
    "Invoice history": "ইনভয়েসের ইতিহাস",
    "Open subscription": "সাবস্ক্রিপশন খুলুন",
    "Ask your trainer to renew the workspace.": "ওয়ার্কস্পেস নবায়নের জন্য ট্রেইনারকে বলুন।",
    "Back to dashboard": "ড্যাশবোর্ডে ফিরুন",
    "Follow-up practice": "ফলো-আপ অনুশীলন",
    "Open follow-up case": "ফলো-আপ কেস খুলুন",
    "Read the store policy": "স্টোরের নীতি পড়ুন",
    "Gemini feedback": "Gemini ফিডব্যাক",
    "Rule-based fallback": "নিয়মভিত্তিক বিকল্প ফিডব্যাক",
    "Rule-based feedback": "নিয়মভিত্তিক ফিডব্যাক",
    "Learners submitted": "যতজন উত্তর দিয়েছেন",
    "Latest replies reviewed": "সর্বশেষ উত্তর মূল্যায়ন হয়েছে",
    "Trainer": "ট্রেইনার",
    "Learner": "ট্রেইনি",
    "Use the practice demo": "অনুশীলনের ডেমো ব্যবহার করুন",
    "Paid access scheduled until": "পেইড অ্যাক্সেস নির্ধারিত আছে",
}
