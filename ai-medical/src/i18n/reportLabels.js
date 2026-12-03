const STORAGE_PREFIX = "ai-medical-ui-schema-v1:";
const RTL_CODES = new Set(["ar", "ur", "fa", "he", "sd", "ks"]);

const PRESEEDED_UI_SCHEMAS = {
  en: {
    analysis_complete: "Analysis Complete",
    processed_summary_tpl:
      "{pages} page(s) processed • {tests} tests • {meds} medicines • {diagrams} diagrams",
    full_report_and_chat: "Full Report & Chat",
    detected_type: "Detected Type",
    language_tile: "Language",
    pages_tile: "Pages",
    page_count_tpl: "{count} page(s)",
    clarity_score: "Clarity Score",
    important_label: "Important:",
    safety_verification_label: "Safety & Verification Notice:",
    no_summary_returned: "No summary returned.",
    explanation_language: "Explanation Language",
    translating: "Translating...",
    translate_safely: "Translate Safely",
    visit_overview_title: "Prescription & Visit Overview",
    patient_name: "Patient Name",
    doctor_clinic: "Doctor & Clinic",
    visit_date: "Visit Date",
    health_reason_symptoms: "Health Reason / Symptoms",
    advised_tests_title_tpl: "Tests Recommended to Get Done ({count})",
    measured_vitals_title_tpl: "Measured Vitals & Test Values ({count})",
    unclear_ask_doctor: "Unclear — Ask doctor",
    ref_label: "Ref:",
    medicines_schedule_title_tpl: "Your Medicines Schedule ({count})",
    used_for_contains: "Used for / Contains:",
    medicine_name_unclear: "Medicine Name Unclear — Verify Paper",
    how_much_dose: "How Much (Dose)",
    when_to_take: "When to Take",
    how_many_days: "How Many Days",
    confirm_with_doctor: "Confirm with doctor",
    ask_doctor_or_pharmacist: "Ask doctor or pharmacist",
    as_advised_by_doctor: "As advised by doctor",
    special_note: "Special Note:",
    unclear_handwriting_prefix: "Unclear handwriting — Pass 1 read:",
    vs_pass2_read: "vs Pass 2 read:",
    showing_first_tpl:
      "Showing first {shown} of {total} medicines. Click {button} above to view all {total}.",
    diagrams_title_tpl: "Visual Diagrams & Redrawn Schematics ({count})",
    page_badge_tpl: "Page {page}",
    ai_redrawn_caption: "AI Redrawn Clarity Sketch (Educational Only)",
    connections_label: "Connections:",
    ask_questions_title: "Ask Questions About This Document",
    grounded_only_badge: "Grounded Only • No Diagnosis",
    chat_safety_subtext:
      "Responses are strictly grounded in extracted fields. Requests for medical diagnosis, prescriptions, or dosage changes are automatically refused.",
    quick_prompt_1: "Summarize this document in simple words",
    quick_prompt_2: "Which values or medicines need verification?",
    quick_prompt_3: "List all visible tests or labels",
    grounded_in: "Grounded in:",
    chat_placeholder: "Ask about a test value, medicine spelling, or unit...",
    checking: "Checking...",
    ask_button: "Ask",
    doc_prescription: "Prescription",
    doc_lab_report: "Lab Report",
    doc_mixed: "Mixed Document",
    doc_unknown: "Medical Document",
    range_within_report_range: "Normal (Within Range)",
    range_below_report_range: "Low (Below Range)",
    range_above_report_range: "High (Above Range)",
    range_range_not_provided: "Recorded Value",
    range_invalid_range: "Check Printed Range",
    range_unknown: "Needs Verification",
    badge_mismatch: "Check Spelling",
    badge_matched: "Matched",
    badge_verify: "Verify",
    form_injection: "Injection",
    form_tablet: "Tablet",
    form_capsule: "Capsule",
    form_syrup: "Syrup / Liquid",
    form_drops: "Drops",
    form_topical: "Topical",
    form_medicine: "Medicine",
    timing_ask_doctor: "Ask doctor or pharmacist",
    timing_route_im: " (via muscle injection)",
    timing_route_iv: " (via IV injection)",
    timing_stat_tpl: "Right away — Single dose{route}{freq}",
    timing_before_breakfast_tpl: "Before breakfast{freq}",
    timing_before_meals_tpl: "Before meals{freq}",
    timing_after_meals_tpl: "After meals{freq}",
    timing_once_daily_tpl: "Once a day{freq}",
    timing_twice_daily_tpl: "Twice a day — Morning & Night{freq}",
    timing_thrice_daily_tpl: "3 times a day{freq}",
    timing_bedtime_tpl: "At bedtime{freq}",
    timing_sos_tpl: "Only when needed{freq}",
    how_it_works_title: "How It Works",
    how_it_works_subtitle: "4-step safe pipeline",
    step_upload: "Upload",
    step_upload_desc: "Upload your medical report or prescription.",
    step_vision: "Vision AI",
    step_vision_desc: "Analyze the visual content of the document.",
    step_validation: "Validation",
    step_validation_desc: "Check extracted values and information.",
    step_explanation: "Explanation",
    step_explanation_desc: "Explain accepted information clearly.",
    multilingual_ready_tpl:
      "Multilingual Ready: Currently set to {language} for {doc_type} explanations.",
    verified_disclaimer:
      "Informational assistance only. Does not diagnose diseases, prescribe medicines, or alter medication dosages. Verify unclear details with a qualified healthcare professional.",
  },

  bn: {
    analysis_complete: "বিশ্লেষণ সম্পন্ন হয়েছে",
    processed_summary_tpl:
      "{pages}টি পৃষ্ঠা দেখা হয়েছে • {tests}টি পরীক্ষা • {meds}টি ওষুধ • {diagrams}টি চিত্র",
    full_report_and_chat: "সম্পূর্ণ রিপোর্ট ও প্রশ্নোত্তর",
    detected_type: "নথির ধরন",
    language_tile: "ভাষা",
    pages_tile: "পৃষ্ঠা",
    page_count_tpl: "{count}টি পৃষ্ঠা",
    clarity_score: "স্পষ্টতার মাত্রা",
    important_label: "গুরুত্বপূর্ণ:",
    safety_verification_label: "সতর্কতা ও যাচাইকরণ বিজ্ঞপ্তি:",
    no_summary_returned: "কোনো সারসংক্ষেপ পাওয়া যায়নি।",
    explanation_language: "ব্যাখ্যার ভাষা",
    translating: "অনুবাদ করা হচ্ছে...",
    translate_safely: "নিরাপদ অনুবাদ করুন",
    visit_overview_title: "প্রেসক্রিপশন ও সাক্ষাতের সংক্ষিপ্ত বিবরণ",
    patient_name: "রোগীর নাম",
    doctor_clinic: "চিকিৎসক ও ক্লিনিক",
    visit_date: "তারিখ",
    health_reason_symptoms: "স্বাস্থ্য সমস্যা / উপসর্গ",
    advised_tests_title_tpl: "করানোর জন্য প্রস্তাবিত পরীক্ষা ({count})",
    measured_vitals_title_tpl: "পরিমাপ করা ভাইটালস ও পরীক্ষার মান ({count})",
    unclear_ask_doctor: "অস্পষ্ট — ডাক্তারকে জিজ্ঞাসা করুন",
    ref_label: "স্বাভাবিক সীমা:",
    medicines_schedule_title_tpl: "আপনার ওষুধ খাওয়ার সময়সূচী ({count})",
    used_for_contains: "যে কাজে ব্যবহৃত / উপাদান:",
    medicine_name_unclear: "ওষুধের নাম অস্পষ্ট — মূল কাগজ দেখে যাচাই করুন",
    how_much_dose: "কতটুকু (মাত্রা)",
    when_to_take: "কখন খাবেন",
    how_many_days: "কত দিন",
    confirm_with_doctor: "ডাক্তারের সাথে নিশ্চিত করুন",
    ask_doctor_or_pharmacist: "ডাক্তার বা ফার্মাসিস্টকে জিজ্ঞাসা করুন",
    as_advised_by_doctor: "ডাক্তারের পরামর্শ অনুযায়ী",
    special_note: "বিশেষ নির্দেশনা:",
    unclear_handwriting_prefix: "হাতের লেখা অস্পষ্ট — প্রথম পাঠ:",
    vs_pass2_read: "এবং দ্বিতীয় পাঠ:",
    showing_first_tpl:
      "মোট {total}টি ওষুধের মধ্যে প্রথম {shown}টি দেখানো হচ্ছে। সব {total}টি দেখতে উপরের {button} বোতামে ক্লিক করুন।",
    diagrams_title_tpl: "ডাক্তারের আঁকা চিত্র ও পরিষ্কার স্কেচ ({count})",
    page_badge_tpl: "পৃষ্ঠা {page}",
    ai_redrawn_caption: "AI দ্বারা পরিষ্কার করে আঁকা চিত্র (শুধুমাত্র বোঝার সুবিধার জন্য)",
    connections_label: "সম্পর্ক / নির্দেশনা:",
    ask_questions_title: "এই নথি সম্পর্কে প্রশ্ন করুন",
    grounded_only_badge: "শুধুমাত্র নথির তথ্যের ওপর ভিত্তি করে • কোনো রোগ নির্ণয় নয়",
    chat_safety_subtext:
      "উত্তরগুলো কেবল আপনার আপলোড করা নথিতে থাকা তথ্যের ওপর ভিত্তি করে দেওয়া হয়। রোগ নির্ণয়, নতুন ওষুধ বা মাত্রা পরিবর্তনের অনুরোধ স্বয়ংক্রিয়ভাবে প্রত্যাখ্যান করা হয়।",
    quick_prompt_1: "সহজ ভাষায় এই নথির সারসংক্ষেপ দিন",
    quick_prompt_2: "কোন মান বা ওষুধ যাচাই করা প্রয়োজন?",
    quick_prompt_3: "নথিতে থাকা সব পরীক্ষা ও লেবেলের তালিকা দিন",
    grounded_in: "নথির উৎস:",
    chat_placeholder: "কোনো পরীক্ষার মান, ওষুধের বানান বা মাত্রা সম্পর্কে জিজ্ঞাসা করুন...",
    checking: "যাচাই করা হচ্ছে...",
    ask_button: "জিজ্ঞাসা করুন",
    doc_prescription: "প্রেসক্রিপশন (ব্যবস্থাপত্র)",
    doc_lab_report: "ল্যাব রিপোর্ট",
    doc_mixed: "মিশ্র নথি",
    doc_unknown: "চিকিৎসা নথি",
    range_within_report_range: "স্বাভাবিক (সীমার মধ্যে)",
    range_below_report_range: "কম (সীমার নিচে)",
    range_above_report_range: "বেশি (সীমার উপরে)",
    range_range_not_provided: "নথিভুক্ত মান",
    range_invalid_range: "ছাপানো সীমা যাচাই করুন",
    range_unknown: "যাচাই প্রয়োজন",
    badge_mismatch: "বানান যাচাই করুন",
    badge_matched: "নিশ্চিত পাঠ",
    badge_verify: "যাচাই করুন",
    form_injection: "ইনজেকশন",
    form_tablet: "ট্যাবলেট",
    form_capsule: "ক্যাপসুল",
    form_syrup: "সিরাপ / তরল",
    form_drops: "ড্রপস",
    form_topical: "মলম / ক্রিম",
    form_medicine: "ওষুধ",
    timing_ask_doctor: "ডাক্তার বা ফার্মাসিস্টকে জিজ্ঞাসা করুন",
    timing_route_im: " (পেশিতে ইনজেকশন)",
    timing_route_iv: " (শিরায় ইনজেকশন)",
    timing_stat_tpl: "এখনই — এক ডোজ{route}{freq}",
    timing_before_breakfast_tpl: "সকালে নাস্তার আগে{freq}",
    timing_before_meals_tpl: "খাবারের আগে{freq}",
    timing_after_meals_tpl: "খাবারের পর{freq}",
    timing_once_daily_tpl: "দিনে ১ বার{freq}",
    timing_twice_daily_tpl: "দিনে ২ বার — সকাল ও রাত{freq}",
    timing_thrice_daily_tpl: "দিনে ৩ বার{freq}",
    timing_bedtime_tpl: "রাতে ঘুমানোর আগে{freq}",
    timing_sos_tpl: "শুধুমাত্র প্রয়োজনে{freq}",
    how_it_works_title: "কিভাবে কাজ করে",
    how_it_works_subtitle: "৪-ধাপের নিরাপদ প্রক্রিয়া",
    step_upload: "আপলোড",
    step_upload_desc: "আপনার মেডিকেল রিপোর্ট বা প্রেসক্রিপশন আপলোড করুন।",
    step_vision: "ভিশন AI",
    step_vision_desc: "নথির ভিজ্যুয়াল তথ্য ও লেখা বিশ্লেষণ করে।",
    step_validation: "যাচাইকরণ",
    step_validation_desc: "প্রাপ্ত মান ও ওষুধের তথ্য যাচাই করে।",
    step_explanation: "সহজ ব্যাখ্যা",
    step_explanation_desc: "যাচাই করা তথ্য সহজ ভাষায় বুঝিয়ে বলে।",
    multilingual_ready_tpl:
      "বহুভাষিক সুবিধা চালু: বর্তমানে {doc_type} ব্যাখ্যার জন্য {language} নির্বাচিত রয়েছে।",
    verified_disclaimer:
      "এটি শুধুমাত্র তথ্যমূলক সহায়তার জন্য। এটি কোনো রোগ নির্ণয় করে না, কোনো ওষুধের পরামর্শ দেয় না বা ওষুধের মাত্রা পরিবর্তন করে না। যেকোনো অস্পষ্ট তথ্য একজন যোগ্য চিকিৎসক বা ফার্মাসিস্টের সাথে যাচাই করুন।",
  },

  hi: {
    analysis_complete: "विश्लेषण पूरा हुआ",
    processed_summary_tpl:
      "{pages} पेज देखे गए • {tests} जांच • {meds} दवाएं • {diagrams} चित्र",
    full_report_and_chat: "पूरी रिपोर्ट और चैट",
    detected_type: "दस्तावेज़ का प्रकार",
    language_tile: "भाषा",
    pages_tile: "पेज",
    page_count_tpl: "{count} पेज",
    clarity_score: "स्पष्टता स्कोर",
    important_label: "महत्वपूर्ण:",
    safety_verification_label: "सुरक्षा और सत्यापन सूचना:",
    no_summary_returned: "कोई सारांश उपलब्ध नहीं है।",
    explanation_language: "व्याख्या की भाषा",
    translating: "अनुवाद हो रहा है...",
    translate_safely: "सुरक्षित अनुवाद करें",
    visit_overview_title: "पर्चे और विज़िट का सारांश",
    patient_name: "रोगी का नाम",
    doctor_clinic: "डॉक्टर और क्लिनिक",
    visit_date: "विज़िट की तारीख",
    health_reason_symptoms: "स्वास्थ्य समस्या / लक्षण",
    advised_tests_title_tpl: "करवाने के लिए सुझाई गई जांच ({count})",
    measured_vitals_title_tpl: "दर्ज वाइटल्स और जांच के मान ({count})",
    unclear_ask_doctor: "अस्पष्ट — डॉक्टर से पूछें",
    ref_label: "सामान्य सीमा:",
    medicines_schedule_title_tpl: "आपकी दवाओं की समय-सारिणी ({count})",
    used_for_contains: "उपयोग / मुख्य घटक:",
    medicine_name_unclear: "दवा का नाम अस्पष्ट — मूल पर्चा जांचें",
    how_much_dose: "कितनी मात्रा (खुराक)",
    when_to_take: "कब लें",
    how_many_days: "कितने दिन",
    confirm_with_doctor: "डॉक्टर से पुष्टि करें",
    ask_doctor_or_pharmacist: "डॉक्टर या फार्मासिस्ट से पूछें",
    as_advised_by_doctor: "डॉक्टर की सलाह के अनुसार",
    special_note: "विशेष निर्देश:",
    unclear_handwriting_prefix: "अस्पष्ट लिखावट — पहला पाठ:",
    vs_pass2_read: "बनाम दूसरा पाठ:",
    showing_first_tpl:
      "कुल {total} दवाओं में से पहली {shown} दिख रही हैं। सभी {total} देखने के लिए ऊपर {button} पर क्लिक करें।",
    diagrams_title_tpl: "चिकित्सा चित्र और स्पष्ट स्केच ({count})",
    page_badge_tpl: "पेज {page}",
    ai_redrawn_caption: "AI द्वारा स्पष्ट बनाया गया स्केच (केवल समझने के लिए)",
    connections_label: "संबंध:",
    ask_questions_title: "इस दस्तावेज़ के बारे में सवाल पूछें",
    grounded_only_badge: "केवल दस्तावेज़ पर आधारित • कोई निदान नहीं",
    chat_safety_subtext:
      "उत्तर केवल आपके अपलोड किए गए दस्तावेज़ की जानकारी पर आधारित होते हैं। बीमारी के निदान, नई दवा या खुराक बदलने के अनुरोध स्वतः अस्वीकार कर दिए जाते हैं।",
    quick_prompt_1: "इस दस्तावेज़ का सरल शब्दों में सारांश दें",
    quick_prompt_2: "किन मानों या दवाओं की पुष्टि ज़रूरी है?",
    quick_prompt_3: "सभी दिखने वाली जांच और लेबल की सूची दें",
    grounded_in: "आधार:",
    chat_placeholder: "किसी जांच के मान, दवा की वर्तनी या मात्रा के बारे में पूछें...",
    checking: "जांचा जा रहा है...",
    ask_button: "पूछें",
    doc_prescription: "पर्चा (प्रिस्क्रिप्शन)",
    doc_lab_report: "लैब रिपोर्ट",
    doc_mixed: "मिश्रित दस्तावेज़",
    doc_unknown: "चिकित्सा दस्तावेज़",
    range_within_report_range: "सामान्य (सीमा के भीतर)",
    range_below_report_range: "कम (सीमा से नीचे)",
    range_above_report_range: "अधिक (सीमा से ऊपर)",
    range_range_not_provided: "दर्ज मान",
    range_invalid_range: "प्रिंटेड सीमा जांचें",
    range_unknown: "सत्यापन आवश्यक",
    badge_mismatch: "वर्तनी जांचें",
    badge_matched: "मिलान सही",
    badge_verify: "जांचें",
    form_injection: "इंजेक्शन",
    form_tablet: "टैबलेट",
    form_capsule: "कैप्सूल",
    form_syrup: "सिरप / तरल",
    form_drops: "ड्रॉप्स",
    form_topical: "मलहम / क्रीम",
    form_medicine: "दवा",
    timing_ask_doctor: "डॉक्टर या फार्मासिस्ट से पूछें",
    timing_route_im: " (मांसपेशी में इंजेक्शन)",
    timing_route_iv: " (नस में इंजेक्शन)",
    timing_stat_tpl: "तुरंत — एक खुराक{route}{freq}",
    timing_before_breakfast_tpl: "नाश्ते से पहले{freq}",
    timing_before_meals_tpl: "भोजन से पहले{freq}",
    timing_after_meals_tpl: "भोजन के बाद{freq}",
    timing_once_daily_tpl: "दिन में 1 बार{freq}",
    timing_twice_daily_tpl: "दिन में 2 बार — सुबह और रात{freq}",
    timing_thrice_daily_tpl: "दिन में 3 बार{freq}",
    timing_bedtime_tpl: "रात को सोने से पहले{freq}",
    timing_sos_tpl: "केवल ज़रूरत पड़ने पर{freq}",
    how_it_works_title: "यह कैसे काम करता है",
    how_it_works_subtitle: "4-चरणीय सुरक्षित प्रक्रिया",
    step_upload: "अपलोड",
    step_upload_desc: "अपनी मेडिकल रिपोर्ट या पर्चा अपलोड करें।",
    step_vision: "विज़न AI",
    step_vision_desc: "दस्तावेज़ की सामग्री का विश्लेषण करता है।",
    step_validation: "सत्यापन",
    step_validation_desc: "निकाले गए मान और दवाओं की जांच करता है।",
    step_explanation: "सरल व्याख्या",
    step_explanation_desc: "सत्यापित जानकारी को सरल भाषा में समझाता है।",
    multilingual_ready_tpl:
      "बहुभाषी सुविधा सक्रिय: {doc_type} की व्याख्या के लिए अभी {language} चुनी गई है।",
    verified_disclaimer:
      "यह केवल जानकारी के लिए सहायता है। यह न तो बीमारी का निदान करता है, न ही दवा लिखता है और न ही दवा की खुराक बदलता है। किसी भी अस्पष्ट विवरण की पुष्टि योग्य डॉक्टर या फार्मासिस्ट से करें।",
  },
};

const _DYNAMIC_CACHE = new Map();

export function normalizeReportLangCode(lang) {
  const raw = (lang || "en").trim().toLowerCase();
  if (!raw) return "en";
  if (raw.startsWith("bn") || raw.includes("bengali") || raw.includes("bangla")) return "bn";
  if (raw.startsWith("hi") || raw.includes("hindi")) return "hi";
  if (raw.startsWith("en") || raw.includes("english")) return "en";
  return raw.split(/[\s(]/)[0];
}

export function isRtlLanguage(langCode) {
  return RTL_CODES.has(normalizeReportLangCode(langCode));
}

function readStoredSchema(code) {
  if (_DYNAMIC_CACHE.has(code)) return _DYNAMIC_CACHE.get(code);
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      const raw = window.localStorage.getItem(`${STORAGE_PREFIX}${code}`);
      if (raw) {
        const parsed = JSON.parse(raw);
        _DYNAMIC_CACHE.set(code, parsed);
        return parsed;
      }
    }
  } catch {
    // Ignore storage quota/access errors
  }
  return null;
}

export function saveDynamicUiLabels(langCode, rawSchema) {
  const code = normalizeReportLangCode(langCode);
  if (!rawSchema || typeof rawSchema !== "object") return;
  const enBase = PRESEEDED_UI_SCHEMAS.en;
  const meaningfulChanges = Object.keys(enBase).filter(
    (k) => rawSchema[k] && rawSchema[k].trim() && rawSchema[k].trim() !== enBase[k]
  ).length;
  if (code !== "en" && meaningfulChanges < 5) return;

  _DYNAMIC_CACHE.set(code, rawSchema);
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      window.localStorage.setItem(`${STORAGE_PREFIX}${code}`, JSON.stringify(rawSchema));
    }
  } catch {
    // Ignore storage errors
  }
}

export function needsDynamicUiFetch(langCode) {
  const code = normalizeReportLangCode(langCode);
  if (code in PRESEEDED_UI_SCHEMAS) return false;
  return !readStoredSchema(code);
}

function formatTpl(tpl, vars = {}) {
  let out = String(tpl || "");
  for (const [key, value] of Object.entries(vars)) {
    out = out.replaceAll(`{${key}}`, value ?? "");
  }
  return out;
}

function schemaToLabels(s, code) {
  const freqParen = (freq) => (freq ? ` (${freq})` : "");
  return {
    isRtl: RTL_CODES.has(code),
    analysisComplete: s.analysis_complete,
    formatProcessedSummary: (pages, tests, meds, diagrams) =>
      formatTpl(s.processed_summary_tpl, { pages, tests, meds, diagrams }),
    fullReportAndChat: s.full_report_and_chat,
    detectedType: s.detected_type,
    languageTile: s.language_tile,
    pagesTile: s.pages_tile,
    formatPageCount: (count) => formatTpl(s.page_count_tpl, { count }),
    clarityScore: s.clarity_score,
    importantLabel: s.important_label,
    safetyVerificationLabel: s.safety_verification_label,
    verifiedDisclaimer: s.verified_disclaimer,
    noSummaryReturned: s.no_summary_returned,
    explanationLanguage: s.explanation_language,
    translating: s.translating,
    translateSafely: s.translate_safely,
    visitOverviewTitle: s.visit_overview_title,
    patientName: s.patient_name,
    doctorClinic: s.doctor_clinic,
    visitDate: s.visit_date,
    healthReasonSymptoms: s.health_reason_symptoms,
    advisedTestsTitle: (count) => formatTpl(s.advised_tests_title_tpl, { count }),
    measuredVitalsTitle: (count) => formatTpl(s.measured_vitals_title_tpl, { count }),
    unclearAskDoctor: s.unclear_ask_doctor,
    refLabel: s.ref_label,
    medicinesScheduleTitle: (count) => formatTpl(s.medicines_schedule_title_tpl, { count }),
    usedForContains: s.used_for_contains,
    medicineNameUnclear: s.medicine_name_unclear,
    howMuchDose: s.how_much_dose,
    whenToTake: s.when_to_take,
    howManyDays: s.how_many_days,
    confirmWithDoctor: s.confirm_with_doctor,
    askDoctorOrPharmacist: s.ask_doctor_or_pharmacist,
    asAdvisedByDoctor: s.as_advised_by_doctor,
    specialNote: s.special_note,
    unclearHandwritingPrefix: s.unclear_handwriting_prefix,
    vsPass2Read: s.vs_pass2_read,
    getShowingFirstParts: (shown, total) => {
      const filled = formatTpl(s.showing_first_tpl, { shown, total });
      const idx = filled.indexOf("{button}");
      if (idx === -1) return [filled, "", ""];
      return [
        filled.slice(0, idx),
        s.full_report_and_chat,
        filled.slice(idx + "{button}".length),
      ];
    },
    diagramsTitle: (count) => formatTpl(s.diagrams_title_tpl, { count }),
    pageBadge: (page) => formatTpl(s.page_badge_tpl, { page }),
    aiRedrawnCaption: s.ai_redrawn_caption,
    connectionsLabel: s.connections_label,
    askQuestionsTitle: s.ask_questions_title,
    groundedOnlyBadge: s.grounded_only_badge,
    chatSafetySubtext: s.chat_safety_subtext,
    quickPrompts: [s.quick_prompt_1, s.quick_prompt_2, s.quick_prompt_3],
    groundedIn: s.grounded_in,
    chatPlaceholder: s.chat_placeholder,
    checking: s.checking,
    askButton: s.ask_button,
    documentTypes: {
      prescription: s.doc_prescription,
      lab_report: s.doc_lab_report,
      mixed: s.doc_mixed,
      unknown: s.doc_unknown,
    },
    rangeLabels: {
      within_report_range: s.range_within_report_range,
      below_report_range: s.range_below_report_range,
      above_report_range: s.range_above_report_range,
      range_not_provided: s.range_range_not_provided,
      invalid_range: s.range_invalid_range,
      unknown: s.range_unknown,
    },
    agreementBadges: {
      mismatch: s.badge_mismatch,
      matched: s.badge_matched,
      verify: s.badge_verify,
    },
    medicineForms: {
      injection: s.form_injection,
      tablet: s.form_tablet,
      capsule: s.form_capsule,
      syrup: s.form_syrup,
      drops: s.form_drops,
      topical: s.form_topical,
      medicine: s.form_medicine,
    },
    timing: {
      askDoctor: s.timing_ask_doctor,
      routeIM: s.timing_route_im,
      routeIV: s.timing_route_iv,
      statSingle: (route, freq) =>
        formatTpl(s.timing_stat_tpl, { route, freq: freqParen(freq) }),
      beforeBreakfast: (freq) =>
        formatTpl(s.timing_before_breakfast_tpl, { freq: freqParen(freq) }),
      beforeMeals: (freq) =>
        formatTpl(s.timing_before_meals_tpl, { freq: freqParen(freq) }),
      afterMeals: (freq) =>
        formatTpl(s.timing_after_meals_tpl, { freq: freqParen(freq) }),
      onceDaily: (freq) =>
        formatTpl(s.timing_once_daily_tpl, { freq: freqParen(freq) }),
      twiceDaily: (freq) =>
        formatTpl(s.timing_twice_daily_tpl, { freq: freqParen(freq) }),
      thriceDaily: (freq) =>
        formatTpl(s.timing_thrice_daily_tpl, { freq: freqParen(freq) }),
      bedtime: (freq) =>
        formatTpl(s.timing_bedtime_tpl, { freq: freqParen(freq) }),
      sos: (freq) => formatTpl(s.timing_sos_tpl, { freq: freqParen(freq) }),
    },
    howItWorks: {
      title: s.how_it_works_title,
      subtitle: s.how_it_works_subtitle,
      steps: [
        { title: s.step_upload, desc: s.step_upload_desc },
        { title: s.step_vision, desc: s.step_vision_desc },
        { title: s.step_validation, desc: s.step_validation_desc },
        { title: s.step_explanation, desc: s.step_explanation_desc },
      ],
      formatMultilingualReady: (languageLabel, docTypeLabel) =>
        formatTpl(s.multilingual_ready_tpl, {
          language: languageLabel,
          doc_type: docTypeLabel,
        }),
    },
  };
}

export function getReportLabels(langCode, dynamicOverride = null) {
  const code = normalizeReportLangCode(langCode);
  const enBase = PRESEEDED_UI_SCHEMAS.en;
  const staticMatch = PRESEEDED_UI_SCHEMAS[code] || {};
  const cachedMatch = readStoredSchema(code) || {};
  const overrideClean = {};
  if (dynamicOverride && typeof dynamicOverride === "object") {
    for (const [k, v] of Object.entries(dynamicOverride)) {
      if (typeof v === "string" && v.trim()) {
        overrideClean[k] = v.trim();
      }
    }
  }
  const merged = { ...enBase, ...staticMatch, ...cachedMatch, ...overrideClean };
  return schemaToLabels(merged, code);
}

export function getMedicineFormLocalized(name = "", langCode = "en", dynamicOverride = null) {
  const forms = getReportLabels(langCode, dynamicOverride).medicineForms;
  const lower = name.trim().toLowerCase();
  if (/^inj\.?\b/.test(lower)) return forms.injection;
  if (/^tab\.?\b/.test(lower)) return forms.tablet;
  if (/^cap\.?\b/.test(lower)) return forms.capsule;
  if (/^(syp|syrup)\b/.test(lower)) return forms.syrup;
  if (/^drops?\b/.test(lower)) return forms.drops;
  if (/^(gel|cream|oint)\b/.test(lower)) return forms.topical;
  return forms.medicine;
}

export function formatTimingLocalized(
  frequency,
  instructions,
  langCode = "en",
  dynamicOverride = null
) {
  const t = getReportLabels(langCode, dynamicOverride).timing;
  const freq = (frequency || "").trim();
  const compactFreq = freq.replace(/\s*[-–+]\s*/g, "-");
  const instr = (instructions || "").trim();
  const combined = `${freq} ${instr}`.toLowerCase();

  if (!freq && !instr) return t.askDoctor;
  if (/\bstat\b/.test(combined)) {
    const route = /\bi\/?m\b/.test(combined)
      ? t.routeIM
      : /\bi\/?v\b/.test(combined)
        ? t.routeIV
        : "";
    return t.statSingle(route, freq);
  }
  if (/\bbbf\b|\bbefore\s*breakfast\b/.test(combined)) {
    return t.beforeBreakfast(freq);
  }
  if (/\bb\/?f\b|\bac\b|\bbefore\s*food\b/.test(combined)) {
    return t.beforeMeals(freq);
  }
  if (/\ba\/?f\b|\bpc\b|\bafter\s*food\b/.test(combined)) {
    return t.afterMeals(freq);
  }
  if (/^(od|1-0-0|once daily)$/i.test(compactFreq)) return t.onceDaily(freq);
  if (/^(bd|bid|1-0-1|2-2|twice daily)$/i.test(compactFreq)) return t.twiceDaily(freq);
  if (/^(tds|tid|1-1-1|thrice daily)$/i.test(compactFreq)) return t.thriceDaily(freq);
  if (/^(hs|0-0-1)$/i.test(compactFreq)) return t.bedtime(freq);
  if (/\bsos\b/i.test(compactFreq)) return t.sos(freq);
  return freq || instr;
}
