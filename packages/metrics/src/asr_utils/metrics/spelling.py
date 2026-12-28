"""The letters and words combined_wer treats as the same, on top of normalize_text's own.

Picked from the most common mismatches of two published models on six public test
sets. Words are only here when both sides are the same word spelled another way.
Different words with a similar meaning ("طب" and "طيب", "هذه" and "هذي") are not,
because then a wrong word would count as correct.
"""

# letter -> what it becomes
COMBINED_LETTERS = {
    "ة": "ه",   # many references write every ة as ه: "البداية" = "البدايه"
    "ى": "ي",   # final ى and ي are often swapped: "إلى" = "إلي" (also makes "على" = "علي")
    "ؤ": "و",   # hamza left out: "سؤال" = "سوال"
    "ئ": "ي",   # hamza left out: "دقائق" = "دقايق"
    "ء": "",    # hamza left out: "شيء" = "شي" (also makes "ماء" = "ما")
}


def _same(word, *spellings):
    return {spelling: word for spelling in spellings}


# spelling -> the word it is scored as. A leading و or ف is handled ("وانو").
COMBINED_WORDS = {
    # "which/that" written with one ل (also makes "إلى" = "اللي")
    **_same("اللي", "الي"),
    # "you": the short vowel at the end written as a letter
    **_same("انت", "انتي", "انته", "انتا"),
    # the "his/it" ending written as و, the way it sounds
    **_same("انه", "انو"), **_same("لانه", "لانو"), **_same("عنده", "عندو"),
    # the silent ا after a plural و left out
    **_same("انتوا", "انتو"), **_same("كانوا", "كانو"), **_same("قالوا", "قالو"),
    **_same("شوفوا", "شوفو"), **_same("تنسوا", "تنسو"),
    # "this/that" and "like this": extra ا, or ذ written as د or ظ
    **_same("هذا", "هاذا", "هادا", "هاظا"), **_same("هذي", "هاذي"), **_same("هداك", "هاداك"),
    **_same("هدشي", "هادشي"), **_same("ده", "دا"), **_same("كده", "كدا"),
    # final ه written as ا
    **_same("ايوه", "ايوا"), **_same("هسه", "هسا"), **_same("بكره", "بكرا"), **_same("بره", "برا"),
    **_same("لسه", "لسا"), **_same("برضه", "برضو"), **_same("يمه", "يما"), **_same("يبه", "يبا", "يوبا"),
    # a long vowel written or left out
    **_same("راح", "رح"), **_same("معك", "معاك"), **_same("معه", "معاه"), **_same("معي", "معاي", "معايا"),
    **_same("لي", "ليا"), **_same("وش", "ويش"), **_same("لكن", "لاكن"), **_same("يلا", "يللا", "يلاه"),
    **_same("داوود", "داود"), **_same("الفيلم", "الفلم"),
    **_same("تلفزيون", "تليفزيون"), **_same("التلفزيون", "التليفزيون"),
    # longer and shorter form of the same word
    **_same("عشان", "علشان"), **_same("تفضل", "اتفضل"),
    # ث written as ت, ذ as د or ز, ض as ظ or ز, the way they sound in dialect
    **_same("كثير", "كتير"), **_same("اكثر", "اكتر"), **_same("ثاني", "تاني"), **_same("ثانيه", "تانيه"),
    **_same("اذا", "ازا"), **_same("ذحين", "دحين"), **_same("ضابط", "ظابط"), **_same("الضابط", "الظابط"),
    **_same("بالضبط", "بالزبط", "بالظبط"),
    # two spellings of America
    **_same("امريكا", "اميركا"), **_same("امريكي", "اميركي"), **_same("الامريكي", "الاميركي"),
    **_same("امريكيه", "اميركيه"), **_same("الامريكيه", "الاميركيه"),
}
