"""Dynamic UI localization registry & cached translator supporting all 51 frontend languages."""

import html
import json
import re

import httpx

from app.core.logging import get_logger
from app.schemas.localization import TranslatedUiLabels
from app.services.vision_adapter import (
    BaseVisionProvider,
    ProviderExecutionError,
)

logger = get_logger("ai_medical.localization")

LANGUAGE_LABELS = {
    "en": "English",
    "hi": "Hindi",
    "bn": "Bengali",
    "te": "Telugu",
    "ta": "Tamil",
    "mr": "Marathi",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "pa": "Punjabi",
    "or": "Odia",
    "as": "Assamese",
    "ur": "Urdu",
    "ne": "Nepali",
    "sa": "Sanskrit",
    "mai": "Maithili",
    "kok": "Konkani",
    "sd": "Sindhi",
    "ks": "Kashmiri",
    "mni": "Manipuri",
    "doi": "Dogri",
    "brx": "Bodo",
    "sat": "Santali",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "ru": "Russian",
    "ar": "Arabic",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "tr": "Turkish",
    "vi": "Vietnamese",
    "id": "Indonesian",
    "th": "Thai",
    "nl": "Dutch",
    "pl": "Polish",
    "uk": "Ukrainian",
    "fa": "Persian",
    "he": "Hebrew",
    "sw": "Swahili",
    "ro": "Romanian",
    "el": "Greek",
    "cs": "Czech",
    "hu": "Hungarian",
    "sv": "Swedish",
    "da": "Danish",
    "fi": "Finnish",
    "no": "Norwegian",
}

_NAME_TO_CODE = {name.lower(): code for code, name in LANGUAGE_LABELS.items()}
RTL_LANGUAGE_CODES = {"ar", "ur", "fa", "he", "sd", "ks"}

VERIFIED_DISCLAIMERS = {
    "en": (
        "Informational assistance only. Does not diagnose diseases, prescribe "
        "medicines, or alter medication dosages. Verify unclear details with a "
        "qualified healthcare professional."
    ),
    "bn": (
        "এটি শুধুমাত্র তথ্যমূলক সহায়তার জন্য। এটি কোনো রোগ নির্ণয় করে না, কোনো "
        "ওষুধের পরামর্শ দেয় না বা ওষুধের মাত্রা পরিবর্তন করে না। যেকোনো অস্পষ্ট তথ্য "
        "একজন যোগ্য চিকিৎসক বা ফার্মাসিস্টের সাথে যাচাই করুন।"
    ),
    "hi": (
        "यह केवल जानकारी के लिए सहायता है। यह न तो बीमारी का निदान करता है, न ही "
        "दवा लिखता है और न ही दवा की खुराक बदलता है। किसी भी अस्पष्ट विवरण की पुष्टि "
        "योग्य डॉक्टर या फार्मासिस्ट से करें।"
    ),
}

CANONICAL_EN_UI = TranslatedUiLabels(
    analysis_complete="Analysis Complete",
    processed_summary_tpl="{pages} page(s) processed • {tests} tests • {meds} medicines • {diagrams} diagrams",
    full_report_and_chat="Full Report & Chat",
    detected_type="Detected Type",
    language_tile="Language",
    pages_tile="Pages",
    page_count_tpl="{count} page(s)",
    clarity_score="Clarity Score",
    important_label="Important:",
    safety_verification_label="Safety & Verification Notice:",
    no_summary_returned="No summary returned.",
    explanation_language="Explanation Language",
    translating="Translating...",
    translate_safely="Translate Safely",
    visit_overview_title="Prescription & Visit Overview",
    patient_name="Patient Name",
    doctor_clinic="Doctor & Clinic",
    visit_date="Visit Date",
    health_reason_symptoms="Health Reason / Symptoms",
    advised_tests_title_tpl="Tests Recommended to Get Done ({count})",
    measured_vitals_title_tpl="Measured Vitals & Test Values ({count})",
    unclear_ask_doctor="Unclear — Ask doctor",
    ref_label="Ref:",
    medicines_schedule_title_tpl="Your Medicines Schedule ({count})",
    used_for_contains="Used for / Contains:",
    medicine_name_unclear="Medicine Name Unclear — Verify Paper",
    how_much_dose="How Much (Dose)",
    when_to_take="When to Take",
    how_many_days="How Many Days",
    confirm_with_doctor="Confirm with doctor",
    ask_doctor_or_pharmacist="Ask doctor or pharmacist",
    as_advised_by_doctor="As advised by doctor",
    special_note="Special Note:",
    unclear_handwriting_prefix="Unclear handwriting — Pass 1 read:",
    vs_pass2_read="vs Pass 2 read:",
    showing_first_tpl="Showing first {shown} of {total} medicines. Click {button} above to view all {total}.",
    diagrams_title_tpl="Visual Diagrams & Redrawn Schematics ({count})",
    page_badge_tpl="Page {page}",
    ai_redrawn_caption="AI Redrawn Clarity Sketch (Educational Only)",
    connections_label="Connections:",
    ask_questions_title="Ask Questions About This Document",
    grounded_only_badge="Grounded Only • No Diagnosis",
    chat_safety_subtext="Responses are strictly grounded in extracted fields. Requests for medical diagnosis, prescriptions, or dosage changes are automatically refused.",
    quick_prompt_1="Summarize this document in simple words",
    quick_prompt_2="Which values or medicines need verification?",
    quick_prompt_3="List all visible tests or labels",
    grounded_in="Grounded in:",
    chat_placeholder="Ask about a test value, medicine spelling, or unit...",
    checking="Checking...",
    ask_button="Ask",
    doc_prescription="Prescription",
    doc_lab_report="Lab Report",
    doc_mixed="Mixed Document",
    doc_unknown="Medical Document",
    range_within_report_range="Normal (Within Range)",
    range_below_report_range="Low (Below Range)",
    range_above_report_range="High (Above Range)",
    range_range_not_provided="Recorded Value",
    range_invalid_range="Check Printed Range",
    range_unknown="Needs Verification",
    badge_mismatch="Check Spelling",
    badge_matched="Matched",
    badge_verify="Verify",
    form_injection="Injection",
    form_tablet="Tablet",
    form_capsule="Capsule",
    form_syrup="Syrup / Liquid",
    form_drops="Drops",
    form_topical="Topical",
    form_medicine="Medicine",
    timing_ask_doctor="Ask doctor or pharmacist",
    timing_route_im=" (via muscle injection)",
    timing_route_iv=" (via IV injection)",
    timing_stat_tpl="Right away — Single dose{route}{freq}",
    timing_before_breakfast_tpl="Before breakfast{freq}",
    timing_before_meals_tpl="Before meals{freq}",
    timing_after_meals_tpl="After meals{freq}",
    timing_once_daily_tpl="Once a day{freq}",
    timing_twice_daily_tpl="Twice a day — Morning & Night{freq}",
    timing_thrice_daily_tpl="3 times a day{freq}",
    timing_bedtime_tpl="At bedtime{freq}",
    timing_sos_tpl="Only when needed{freq}",
    how_it_works_title="How It Works",
    how_it_works_subtitle="4-step safe pipeline",
    step_upload="Upload",
    step_upload_desc="Upload your medical report or prescription.",
    step_vision="Vision AI",
    step_vision_desc="Analyze the visual content of the document.",
    step_validation="Validation",
    step_validation_desc="Check extracted values and information.",
    step_explanation="Explanation",
    step_explanation_desc="Explain accepted information clearly.",
    multilingual_ready_tpl="Multilingual Ready: Currently set to {language} for {doc_type} explanations.",
    verified_disclaimer=VERIFIED_DISCLAIMERS["en"],
)

_PRESEEDED_CACHE: dict[str, TranslatedUiLabels] = {
    "en": CANONICAL_EN_UI,
    "bn": TranslatedUiLabels(
        analysis_complete="বিশ্লেষণ সম্পন্ন হয়েছে",
        processed_summary_tpl="{pages}টি পৃষ্ঠা দেখা হয়েছে • {tests}টি পরীক্ষা • {meds}টি ওষুধ • {diagrams}টি চিত্র",
        full_report_and_chat="সম্পূর্ণ রিপোর্ট ও প্রশ্নোত্তর",
        detected_type="নথির ধরন",
        language_tile="ভাষা",
        pages_tile="পৃষ্ঠা",
        page_count_tpl="{count}টি পৃষ্ঠা",
        clarity_score="স্পষ্টতার মাত্রা",
        important_label="গুরুত্বপূর্ণ:",
        safety_verification_label="সতর্কতা ও যাচাইকরণ বিজ্ঞপ্তি:",
        no_summary_returned="কোনো সারসংক্ষেপ পাওয়া যায়নি।",
        explanation_language="ব্যাখ্যার ভাষা",
        translating="অনুবাদ করা হচ্ছে...",
        translate_safely="নিরাপদ অনুবাদ করুন",
        visit_overview_title="প্রেসক্রিপশন ও সাক্ষাতের সংক্ষিপ্ত বিবরণ",
        patient_name="রোগীর নাম",
        doctor_clinic="চিকিৎসক ও ক্লিনিক",
        visit_date="তারিখ",
        health_reason_symptoms="স্বাস্থ্য সমস্যা / উপসর্গ",
        advised_tests_title_tpl="করানোর জন্য প্রস্তাবিত পরীক্ষা ({count})",
        measured_vitals_title_tpl="পরিমাপ করা ভাইটালস ও পরীক্ষার মান ({count})",
        unclear_ask_doctor="অস্পষ্ট — ডাক্তারকে জিজ্ঞাসা করুন",
        ref_label="স্বাভাবিক সীমা:",
        medicines_schedule_title_tpl="আপনার ওষুধ খাওয়ার সময়সূচী ({count})",
        used_for_contains="যে কাজে ব্যবহৃত / উপাদান:",
        medicine_name_unclear="ওষুধের নাম অস্পষ্ট — মূল কাগজ দেখে যাচাই করুন",
        how_much_dose="কতটুকু (মাত্রা)",
        when_to_take="কখন খাবেন",
        how_many_days="কত দিন",
        confirm_with_doctor="ডাক্তারের সাথে নিশ্চিত করুন",
        ask_doctor_or_pharmacist="ডাক্তার বা ফার্মাসিস্টকে জিজ্ঞাসা করুন",
        as_advised_by_doctor="ডাক্তারের পরামর্শ অনুযায়ী",
        special_note="বিশেষ নির্দেশনা:",
        unclear_handwriting_prefix="হাতের লেখা অস্পষ্ট — প্রথম পাঠ:",
        vs_pass2_read="এবং দ্বিতীয় পাঠ:",
        showing_first_tpl="মোট {total}টি ওষুধের মধ্যে প্রথম {shown}টি দেখানো হচ্ছে। সব {total}টি দেখতে উপরের {button} বোতামে ক্লিক করুন।",
        diagrams_title_tpl="ডাক্তারের আঁকা চিত্র ও পরিষ্কার স্কেচ ({count})",
        page_badge_tpl="পৃষ্ঠা {page}",
        ai_redrawn_caption="AI দ্বারা পরিষ্কার করে আঁকা চিত্র (শুধুমাত্র বোঝার সুবিধার জন্য)",
        connections_label="সম্পর্ক / নির্দেশনা:",
        ask_questions_title="এই নথি সম্পর্কে প্রশ্ন করুন",
        grounded_only_badge="শুধুমাত্র নথির তথ্যের ওপর ভিত্তি করে • কোনো রোগ নির্ণয় নয়",
        chat_safety_subtext="উত্তরগুলো কেবল আপনার আপলোড করা নথিতে থাকা তথ্যের ওপর ভিত্তি করে দেওয়া হয়। রোগ নির্ণয়, নতুন ওষুধ বা মাত্রা পরিবর্তনের অনুরোধ স্বয়ংক্রিয়ভাবে প্রত্যাখ্যান করা হয়।",
        quick_prompt_1="সহজ ভাষায় এই নথির সারসংক্ষেপ দিন",
        quick_prompt_2="কোন মান বা ওষুধ যাচাই করা প্রয়োজন?",
        quick_prompt_3="নথিতে থাকা সব পরীক্ষা ও লেবেলের তালিকা দিন",
        grounded_in="নথির উৎস:",
        chat_placeholder="কোনো পরীক্ষার মান, ওষুধের বানান বা মাত্রা সম্পর্কে জিজ্ঞাসা করুন...",
        checking="যাচাই করা হচ্ছে...",
        ask_button="জিজ্ঞাসা করুন",
        doc_prescription="প্রেসক্রিপশন (ব্যবস্থাপত্র)",
        doc_lab_report="ল্যাব রিপোর্ট",
        doc_mixed="মিশ্র নথি",
        doc_unknown="চিকিৎসা নথি",
        range_within_report_range="স্বাভাবিক (সীমার মধ্যে)",
        range_below_report_range="কম (সীমার নিচে)",
        range_above_report_range="বেশি (সীমার উপরে)",
        range_range_not_provided="নথিভুক্ত মান",
        range_invalid_range="ছাপানো সীমা যাচাই করুন",
        range_unknown="যাচাই প্রয়োজন",
        badge_mismatch="বানান যাচাই করুন",
        badge_matched="নিশ্চিত পাঠ",
        badge_verify="যাচাই করুন",
        form_injection="ইনজেকশন",
        form_tablet="ট্যাবলেট",
        form_capsule="ক্যাপসুল",
        form_syrup="সিরাপ / তরল",
        form_drops="ড্রপস",
        form_topical="মলম / ক্রিম",
        form_medicine="ওষুধ",
        timing_ask_doctor="ডাক্তার বা ফার্মাসিস্টকে জিজ্ঞাসা করুন",
        timing_route_im=" (পেশিতে ইনজেকশন)",
        timing_route_iv=" (শিরায় ইনজেকশন)",
        timing_stat_tpl="এখনই — এক ডোজ{route}{freq}",
        timing_before_breakfast_tpl="সকালে নাস্তার আগে{freq}",
        timing_before_meals_tpl="খাবারের আগে{freq}",
        timing_after_meals_tpl="খাবারের পর{freq}",
        timing_once_daily_tpl="দিনে ১ বার{freq}",
        timing_twice_daily_tpl="দিনে ২ বার — সকাল ও রাত{freq}",
        timing_thrice_daily_tpl="দিনে ৩ বার{freq}",
        timing_bedtime_tpl="রাতে ঘুমানোর আগে{freq}",
        timing_sos_tpl="শুধুমাত্র প্রয়োজনে{freq}",
        how_it_works_title="কিভাবে কাজ করে",
        how_it_works_subtitle="৪-ধাপের নিরাপদ প্রক্রিয়া",
        step_upload="আপলোড",
        step_upload_desc="আপনার মেডিকেল রিপোর্ট বা প্রেসক্রিপশন আপলোড করুন।",
        step_vision="ভিশন AI",
        step_vision_desc="নথির ভিজ্যুয়াল তথ্য ও লেখা বিশ্লেষণ করে।",
        step_validation="যাচাইকরণ",
        step_validation_desc="প্রাপ্ত মান ও ওষুধের তথ্য যাচাই করে।",
        step_explanation="সহজ ব্যাখ্যা",
        step_explanation_desc="যাচাই করা তথ্য সহজ ভাষায় বুঝিয়ে বলে।",
        multilingual_ready_tpl="বহুভাষিক সুবিধা চালু: বর্তমানে {doc_type} ব্যাখ্যার জন্য {language} নির্বাচিত রয়েছে।",
        verified_disclaimer=VERIFIED_DISCLAIMERS["bn"],
    ),
    "hi": TranslatedUiLabels(
        analysis_complete="विश्लेषण पूरा हुआ",
        processed_summary_tpl="{pages} पेज देखे गए • {tests} जांच • {meds} दवाएं • {diagrams} चित्र",
        full_report_and_chat="पूरी रिपोर्ट और चैट",
        detected_type="दस्तावेज़ का प्रकार",
        language_tile="भाषा",
        pages_tile="पेज",
        page_count_tpl="{count} पेज",
        clarity_score="स्पष्टता स्कोर",
        important_label="महत्वपूर्ण:",
        safety_verification_label="सुरक्षा और सत्यापन सूचना:",
        no_summary_returned="कोई सारांश उपलब्ध नहीं है।",
        explanation_language="व्याख्या की भाषा",
        translating="अनुवाद हो रहा है...",
        translate_safely="सुरक्षित अनुवाद करें",
        visit_overview_title="पर्चे और विज़िट का सारांश",
        patient_name="रोगी का नाम",
        doctor_clinic="डॉक्टर और क्लिनिक",
        visit_date="विज़िट की तारीख",
        health_reason_symptoms="स्वास्थ्य समस्या / लक्षण",
        advised_tests_title_tpl="करवाने के लिए सुझाई गई जांच ({count})",
        measured_vitals_title_tpl="दर्ज वाइटल्स और जांच के मान ({count})",
        unclear_ask_doctor="अस्पष्ट — डॉक्टर से पूछें",
        ref_label="सामान्य सीमा:",
        medicines_schedule_title_tpl="आपकी दवाओं की समय-सारिणी ({count})",
        used_for_contains="उपयोग / मुख्य घटक:",
        medicine_name_unclear="दवा का नाम अस्पष्ट — मूल पर्चा जांचें",
        how_much_dose="कितनी मात्रा (खुराक)",
        when_to_take="कब लें",
        how_many_days="कितने दिन",
        confirm_with_doctor="डॉक्टर से पुष्टि करें",
        ask_doctor_or_pharmacist="डॉक्टर या फार्मासिस्ट से पूछें",
        as_advised_by_doctor="डॉक्टर की सलाह के अनुसार",
        special_note="विशेष निर्देश:",
        unclear_handwriting_prefix="अस्पष्ट लिखावट — पहला पाठ:",
        vs_pass2_read="बनाम दूसरा पाठ:",
        showing_first_tpl="कुल {total} दवाओं में से पहली {shown} दिख रही हैं। सभी {total} देखने के लिए ऊपर {button} पर क्लिक करें।",
        diagrams_title_tpl="चिकित्सा चित्र और स्पष्ट स्केच ({count})",
        page_badge_tpl="पेज {page}",
        ai_redrawn_caption="AI द्वारा स्पष्ट बनाया गया स्केच (केवल समझने के लिए)",
        connections_label="संबंध:",
        ask_questions_title="इस दस्तावेज़ के बारे में सवाल पूछें",
        grounded_only_badge="केवल दस्तावेज़ पर आधारित • कोई निदान नहीं",
        chat_safety_subtext="उत्तर केवल आपके अपलोड किए गए दस्तावेज़ की जानकारी पर आधारित होते हैं। बीमारी के निदान, नई दवा या खुराक बदलने के अनुरोध स्वतः अस्वीकार कर दिए जाते हैं।",
        quick_prompt_1="इस दस्तावेज़ का सरल शब्दों में सारांश दें",
        quick_prompt_2="किन मानों या दवाओं की पुष्टि ज़रूरी है?",
        quick_prompt_3="सभी दिखने वाली जांच और लेबल की सूची दें",
        grounded_in="आधार:",
        chat_placeholder="किसी जांच के मान, दवा की वर्तनी या मात्रा के बारे में पूछें...",
        checking="जांचा जा रहा है...",
        ask_button="पूछें",
        doc_prescription="पर्चा (प्रिस्क्रिप्शन)",
        doc_lab_report="लैब रिपोर्ट",
        doc_mixed="मिश्रित दस्तावेज़",
        doc_unknown="चिकित्सा दस्तावेज़",
        range_within_report_range="सामान्य (सीमा के भीतर)",
        range_below_report_range="कम (सीमा से नीचे)",
        range_above_report_range="अधिक (सीमा से ऊपर)",
        range_range_not_provided="दर्ज मान",
        range_invalid_range="प्रिंटेड सीमा जांचें",
        range_unknown="सत्यापन आवश्यक",
        badge_mismatch="वर्तनी जांचें",
        badge_matched="मिलान सही",
        badge_verify="जांचें",
        form_injection="इंजेक्शन",
        form_tablet="टैबलेट",
        form_capsule="कैप्सूल",
        form_syrup="सिरप / तरल",
        form_drops="ड्रॉप्स",
        form_topical="मलहम / क्रीम",
        form_medicine="दवा",
        timing_ask_doctor="डॉक्टर या फार्मासिस्ट से पूछें",
        timing_route_im=" (मांसपेशी में इंजेक्शन)",
        timing_route_iv=" (नस में इंजेक्शन)",
        timing_stat_tpl="तुरंत — एक खुराक{route}{freq}",
        timing_before_breakfast_tpl="नाश्ते से पहले{freq}",
        timing_before_meals_tpl="भोजन से पहले{freq}",
        timing_after_meals_tpl="भोजन के बाद{freq}",
        timing_once_daily_tpl="दिन में 1 बार{freq}",
        timing_twice_daily_tpl="दिन में 2 बार — सुबह और रात{freq}",
        timing_thrice_daily_tpl="दिन में 3 बार{freq}",
        timing_bedtime_tpl="रात को सोने से पहले{freq}",
        timing_sos_tpl="केवल ज़रूरत पड़ने पर{freq}",
        how_it_works_title="यह कैसे काम करता है",
        how_it_works_subtitle="4-चरणीय सुरक्षित प्रक्रिया",
        step_upload="अपलोड",
        step_upload_desc="अपनी मेडिकल रिपोर्ट या पर्चा अपलोड करें।",
        step_vision="विज़न AI",
        step_vision_desc="दस्तावेज़ की सामग्री का विश्लेषण करता है।",
        step_validation="सत्यापन",
        step_validation_desc="निकाले गए मान और दवाओं की जांच करता है।",
        step_explanation="सरल व्याख्या",
        step_explanation_desc="सत्यापित जानकारी को सरल भाषा में समझाता है।",
        multilingual_ready_tpl="बहुभाषी सुविधा सक्रिय: {doc_type} की व्याख्या के लिए अभी {language} चुनी गई है।",
        verified_disclaimer=VERIFIED_DISCLAIMERS["hi"],
    ),
}

_DYNAMIC_UI_CACHE: dict[str, TranslatedUiLabels] = dict(_PRESEEDED_CACHE)


def resolve_language(target_language: str | None) -> tuple[str, str]:
    """Normalize a language code or full name into (code, DisplayName)."""
    raw = (target_language or "en").strip()
    low = raw.lower()
    if low in LANGUAGE_LABELS:
        return low, LANGUAGE_LABELS[low]
    if low in _NAME_TO_CODE:
        code = _NAME_TO_CODE[low]
        return code, LANGUAGE_LABELS[code]
    return low, raw


def is_rtl_language(lang_code: str) -> bool:
    return (lang_code or "").strip().lower() in RTL_LANGUAGE_CODES


def get_cached_ui_labels(lang_code: str) -> TranslatedUiLabels | None:
    return _DYNAMIC_UI_CACHE.get((lang_code or "en").strip().lower())


def cache_ui_labels(lang_code: str, labels: TranslatedUiLabels) -> TranslatedUiLabels:
    """Fill any blank keys from English baseline and store in cache only if meaningfully localized."""
    en_dump = CANONICAL_EN_UI.model_dump()
    raw_dump = labels.model_dump()
    merged = {
        k: (raw_dump.get(k) or "").strip() or en_dump[k]
        for k in en_dump
    }
    validated = TranslatedUiLabels.model_validate(merged)
    code = (lang_code or "en").strip().lower()
    if code == "en" or sum(1 for k in en_dump if merged[k] != en_dump[k]) >= 10:
        _DYNAMIC_UI_CACHE[code] = validated
    return validated


_PLACEHOLDER_RE = re.compile(r"\{[a-z_]+\}")


def _protect_placeholders(text: str) -> str:
    escaped = html.escape(text, quote=False)
    return _PLACEHOLDER_RE.sub(lambda m: f'<span translate="no">{m.group(0)}</span>', escaped)


def _restore_placeholders(text: str) -> str:
    cleaned = re.sub(r'<span[^>]*translate=["\']?no["\']?[^>]*>(.*?)</span>', r"\1", text)
    return html.unescape(cleaned).strip()


async def translate_texts_via_cloud_api(
    texts: list[str],
    target_lang_code: str,
    api_key: str | None,
) -> list[str] | None:
    """Optional Google Cloud Translation v2 fallback when Gemini/Ollama text generation is unavailable."""
    clean_key = (api_key or "").strip()
    if not clean_key or not texts or target_lang_code == "en":
        return None

    protected = [_protect_placeholders(t or "") for t in texts]
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                "https://translation.googleapis.com/language/translate/v2",
                params={"key": clean_key},
                json={
                    "q": protected,
                    "target": target_lang_code.split("-")[0],
                    "format": "html",
                },
            )
            if resp.status_code != 200:
                logger.info("Cloud Translation API unavailable (HTTP %s).", resp.status_code)
                return None
            translations = resp.json().get("data", {}).get("translations", [])
            if len(translations) != len(texts):
                return None
            return [
                _restore_placeholders(item.get("translatedText", "")) or texts[i]
                for i, item in enumerate(translations)
            ]
    except Exception as exc:
        logger.info("Cloud Translation fallback skipped: %s", type(exc).__name__)
        return None


async def get_or_translate_ui_labels(
    target_language: str,
    provider: BaseVisionProvider,
    cloud_api_key: str | None = None,
) -> tuple[TranslatedUiLabels, bool, str]:
    """Return pre-seeded, cached, or dynamically translated UI labels for any of the 51+ languages."""
    lang_code, lang_name = resolve_language(target_language)
    cached = get_cached_ui_labels(lang_code)
    if cached is not None:
        return cached, True, ""

    canonical_dict = CANONICAL_EN_UI.model_dump()
    prompt = (
        f"Translate every string value in the JSON object below into natural, patient-friendly {lang_name} "
        f"(using only {lang_name}'s native script).\n"
        "CRITICAL RULES:\n"
        "- Preserve ALL curly-brace template placeholders verbatim (e.g., {pages}, {tests}, {meds}, {diagrams}, "
        "{count}, {shown}, {total}, {button}, {page}, {route}, {freq}, {language}, {doc_type}).\n"
        "- Keep JSON keys unchanged and translate every non-empty value.\n"
        "- For verified_disclaimer, keep the exact informational/non-diagnostic safety meaning.\n\n"
        + json.dumps(canonical_dict, ensure_ascii=False)
    )

    if provider.provider_name != "cloud_vision" and provider.is_configured():
        try:
            translated = await provider.generate_structured_text(prompt, TranslatedUiLabels)
            merged = cache_ui_labels(lang_code, translated)
            return merged, False, ""
        except (ProviderExecutionError, ValueError) as exc:
            logger.info("Dynamic UI translation via %s failed: %s", provider.provider_name, exc)

    # Secondary fallback via Google Cloud Translation v2 if enabled on cloud key
    keys = list(canonical_dict.keys())
    values = [canonical_dict[k] for k in keys]
    cloud_translated = await translate_texts_via_cloud_api(values, lang_code, cloud_api_key)
    if cloud_translated:
        cloud_dict = dict(zip(keys, cloud_translated, strict=True))
        merged = cache_ui_labels(lang_code, TranslatedUiLabels.model_validate(cloud_dict))
        return merged, False, ""

    return (
        CANONICAL_EN_UI,
        False,
        f"Live UI translation for {lang_name} is temporarily unavailable; displaying English UI defaults.",
    )
