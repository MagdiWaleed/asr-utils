"""The letters combined_wer treats as the same, on top of normalize_text's own."""

# letter -> what it becomes
COMBINED_LETTERS = {
    "ة": "ه",   # many references write every ة as ه: "البداية" = "البدايه"
    "ى": "ي",   # final ى and ي are often swapped: "إلى" = "إلي" (also makes "على" = "علي")
    "ؤ": "و",   # hamza left out: "سؤال" = "سوال"
    "ئ": "ي",   # hamza left out: "دقائق" = "دقايق"
    "ء": "",    # hamza left out: "شيء" = "شي" (also makes "ماء" = "ما")
}
