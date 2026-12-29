SPEAKER_BY_LANG = {
    "te-IN": "kavitha_te_conversation",    # Telugu (alt: charan_te_companion, sravani_te_companion)
    "hi-IN": "shubh_hi_customer",          # Hindi (alt: kavya_hi_conversational, priya_hi_recovery)
    "en-IN": "shubh_en_narration",         # English (alt: dev_en_conversational, aditi_en_stories)
    "kn-IN": "chaitra_kn_conversation",    # Kannada
    "ta-IN": "arun_ta_customer",           # Tamil
    "mr-IN": "ishita_mr_conversational",   # Marathi
    "gu-IN": "bhavik_gu_conversation",     # Gujarati
    "bn-IN": "roopa_bn_conversational",    # Bengali
    "ml-IN": "anagha_ml_companion",        # Malayalam
    "pa-IN": "anand_pa_conversation",      # Punjabi
    "or-IN": "subhashree_or_customer",     # Odia
    "as-IN": "kangkana_as_conversational", # Assamese
}


def get_speaker(lang_code: str) -> str:
    return SPEAKER_BY_LANG.get(lang_code, "shubh_enhi_companion")