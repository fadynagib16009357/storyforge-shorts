"""Per-language settings: Arabic (ar) or English (en, the default).

A job's "language" option ("en-US", "en-GB" or "ar") decides the narration voice, the script language, the scripture
translation, the subtitle font and every viewer-facing string (labels, descriptions, caption track name).
"""
from . import config

VOICETUT_MALE = ("Mohammed", "Ahmed", "Ali", "Hassan", "Karim", "Mahmoud", "Mostafa", "Ramy", "Shaker", "Tareq", "Yehia",
                 "Youssef")
VOICETUT_FEMALE = ("Yasmin", "Hadeer", "Hanan", "Mariam", "Rana", "Sarah", "Yara")
AR_VOICE = "ar-VoiceTut-Mohammed"  # owner 2026-12-23: VoiceTut-TTS (free, Egyptian) voices the Arabic videos
AR_FALLBACK_MALE = "ar-EG-ShakirNeural"  # Microsoft neural voices, used when VoiceTut can't run
AR_FALLBACK_FEMALE = "ar-EG-SalmaNeural"
AR_FONT = "Noto Sans Arabic"

AR_RULE = """LANGUAGE: write every viewer-facing text in Modern Standard Arabic (فصحى) with full, correct grammar:
narration "text", "intro", titles, hook lines, screen hooks, thumbnail text, chapter titles, descriptions, angles,
pinned comments and hashtags (plus #Shorts). Use the familiar Arabic names (يوسف، داود، موسى، إبراهيم، مصر).
Keep JSON keys, "visual" descriptions, "camera", "sfx", "delivery", "beat" values and "scripture" references in English
(for example "Genesis 37:3"). Write numbers as words when they are read aloud. No English words inside Arabic narration."""


def voicetut_speaker(voice):
    """"ar-VoiceTut-Yasmin" -> "Yasmin"; None for any other voice."""
    return voice.split("-", 2)[2] if str(voice).startswith("ar-VoiceTut-") else None


def fallback_voice(voice):
    """The normal Arabic voice (same gender) for a VoiceTut voice; other voices are returned as they are."""
    sp = voicetut_speaker(voice)
    return voice if sp is None else AR_FALLBACK_FEMALE if sp in VOICETUT_FEMALE else AR_FALLBACK_MALE


STRINGS = {
    "en": {
        "label_start_bible": "A dramatized retelling of {source}",
        "label_end": "AI-generated images and narration",
        "scripture_tag": "WEB",
        "scripture_name": "World English Bible (public domain)",
        "chapters": "Chapters", "sources": "Sources",
        "about": "About this video: narration and images are AI-generated (text-to-speech, FLUX image model); "
                 "the script was written with AI assistance and checked against the sources above. Music is original.",
        "about_bible": "Scripture quotations are from the World English Bible (public domain). Imagined details in the "
                       "visuals and narration are illustrations of the biblical account, not additions to it.",
        "full_video": "▶ Full video: {title}\nhttps://youtu.be/{id}\n(Tap the related video link on this Short, or find it on our channel.)",
        "short_note": "AI-generated narration and images. Original music.",
        "short_note_bible": " Scripture: World English Bible (public domain).",
        "caption_name": "English",
        "about_business": "Charts are drawn from the figures in the sources listed. This video is for education and "
                          "entertainment only and is not financial or investment advice.",
        "short_note_business": " Educational only, not financial advice.",
        "about_space": "Space scenes are AI-generated artist's impressions, not real photos. Charts are drawn from the "
                       "figures in the sources listed.",
        "short_note_space": " Space scenes are artist's impressions, not real photos.",
        "about_history_docs": "Pictures are AI-generated reconstructions, not historical photos. Facts and figures come "
                              "from the sources listed above.",
        "short_note_history_docs": " Pictures are AI reconstructions, not historical photos.",
        "source": " Source: ",
        "playlist_suffix": "",
    },
    "ar": {
        "label_start_bible": "إعادة سرد درامية لـ {source}",
        "label_end": "صور وتعليق صوتي مولّدة بالذكاء الاصطناعي",
        "scripture_tag": "ترجمة فاندايك",
        "scripture_name": "ترجمة سميث وفاندايك (ملكية عامة)",
        "chapters": "الفصول", "sources": "المصادر",
        "about": "عن هذا الفيديو: التعليق الصوتي والصور مولّدة بالذكاء الاصطناعي، والنص مكتوب بمساعدة الذكاء الاصطناعي "
                 "ومراجَع على المصادر المذكورة أعلاه. الموسيقى أصلية.",
        "about_bible": "الاقتباسات من الكتاب المقدس من ترجمة سميث وفاندايك (ملكية عامة). التفاصيل المتخيَّلة في الصور "
                       "والتعليق توضيح للقصة الكتابية وليست إضافة إليها.",
        "full_video": "▶ الفيديو الكامل: {title}\nhttps://youtu.be/{id}\n(اضغط على رابط الفيديو المرتبط في هذا الشورت، أو تجده على قناتنا.)",
        "short_note": "تعليق صوتي وصور مولّدة بالذكاء الاصطناعي. موسيقى أصلية.",
        "short_note_bible": " النصوص الكتابية: ترجمة سميث وفاندايك (ملكية عامة).",
        "caption_name": "العربية",
        "about_business": "الرسوم البيانية مأخوذة من الأرقام الواردة في المصادر المذكورة. هذا الفيديو للتعليم والترفيه فقط "
                          "وليس نصيحة مالية أو استثمارية.",
        "short_note_business": " محتوى تعليمي فقط، وليس نصيحة مالية.",
        "about_space": "مشاهد الفضاء رسوم تخيلية مولّدة بالذكاء الاصطناعي وليست صورًا حقيقية. الرسوم البيانية مأخوذة من "
                       "الأرقام الواردة في المصادر المذكورة.",
        "short_note_space": " مشاهد الفضاء رسوم تخيلية وليست صورًا حقيقية.",
        "about_history_docs": "الصور إعادة تخيل مولّدة بالذكاء الاصطناعي وليست صورًا تاريخية. الحقائق والأرقام من "
                              "المصادر المذكورة أعلاه.",
        "short_note_history_docs": " الصور إعادة تخيل بالذكاء الاصطناعي وليست صورًا تاريخية.",
        "source": " المصدر: ",
        "playlist_suffix": " (عربي)",
    },
}


def code(job_or_lang):
    v = job_or_lang.get("language", "en-US") if isinstance(job_or_lang, dict) else (job_or_lang or "en-US")
    return "ar" if str(v).lower().startswith("ar") else "en"


def is_ar(job_or_lang):
    return code(job_or_lang) == "ar"


def s(job_or_lang, key):
    return STRINGS[code(job_or_lang)][key]


def wpm(job_or_lang):
    """Spoken words per minute used to size scripts. Arabic words carry more syllables (attached particles)."""
    return 92 if is_ar(job_or_lang) else config.NARRATION_WPM  # measured: Arabic TTS reads ~90 words/min


def font(job_or_lang):
    return AR_FONT if is_ar(job_or_lang) else config.CAPTION_FONT
