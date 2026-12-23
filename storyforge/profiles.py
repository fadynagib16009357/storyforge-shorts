"""Content profiles: niche-specific writing rules, research sources, look, sound and YouTube settings.

Add a new niche by adding an entry here; nothing else is hard-coded to a niche.
mood -> keys of audio.MOODS / render.GRADES (mystery, horror, emotional, psychological, scifi, lesson).
YouTube categories: 22 People & Blogs, 24 Entertainment, 27 Education, 28 Science & Technology.
"""
from . import lang

COMMON_RULES = """- Write original narration in your own words. Never copy text from books, articles, films or other videos.
- Plain, vivid spoken English for listening: short sentences, concrete details, no filler, no generic AI phrases
  ("delve", "tapestry", "in today's fast-paced world", "buckle up", "let's dive in").
- Never invent facts, quotes, statistics, dates or sources. If something is uncertain or legendary, say so.
- No graphic violence or gore, sexual content, slurs, or profanity. Advertiser-friendly.
- Do not tell viewers to like/subscribe more than once; end with one natural call to action."""

PROFILES = {
    "bible": {
        "label": "Bible Stories",
        "rules": """- Retell the biblical account faithfully. Keep the events, people and order of the text.
- Clearly separate what the Bible says from historical background or interpretation ("Historians think...",
  "Many readers see...") and from dramatization (imagined sensory details are fine; invented events or words are not).
- Scripture quotations: NEVER write scripture text yourself. Put a scene with "scripture": "Book C:V" or
  "Book C:V-V" (a real reference) and leave "text" empty; the system inserts the exact World English Bible wording.
  Use 2-6 short quotations in a long video, at key moments.
- Respectful toward faith; avoid denominational controversy. Draw honest lessons and reflections for daily life.
- BIBLE ONLY (owner rule): this is a Christian Bible channel. Never mention, quote or cite the Quran, surahs, hadith,
  Islam or Islamic tradition, in any language, anywhere (narration, Shorts, titles, tags, hashtags, descriptions,
  pinned comments, visuals). Never use Islamic honorifics or phrasing such as "عليه السلام" or "نبي الله". Use the
  Bible's own names (for example يونان, not يونس). Only Bible references in "scripture".""",
        "research": ["bible", "wikipedia"],
        "style": "epic cinematic biblical-era film still, warm golden-hour light, ancient Near East setting, "
                 "historically plausible clothing and architecture, painterly realism, 35mm, rich earth tones",
        "voice": "bm_george", "short_voice": "bm_george", "mood": "emotional", "category_id": "27",
        "tags": ["bible stories", "bible", "christian", "faith", "old testament"],
        "label_start": "A dramatized retelling of {source}", "label_end": "AI-generated images and narration",
    },
    "history": {
        "label": "History",
        "rules": """- Accurate dates, names and places. Distinguish established facts from debated interpretations.
- Give context: why it happened, why it mattered, what changed.""",
        "research": ["wikipedia"], "style": "cinematic historical film still, period-accurate costume and setting, natural light, 35mm",
        "voice": "bm_fable", "short_voice": "bm_fable", "mood": "mystery", "category_id": "27",
        "tags": ["history", "history documentary"],
        "label_start": "Historical retelling · illustrated with AI images", "label_end": "AI-generated images and narration",
    },
    "science": {
        "label": "Science",
        "rules": """- Scientifically correct and up to date. Explain with everyday analogies. Mark open questions as open.""",
        "research": ["wikipedia"], "style": "cinematic science documentary still, clean dramatic lighting, high detail",
        "voice": "af_heart", "short_voice": "af_heart", "mood": "scifi", "category_id": "28",
        "tags": ["science", "science explained"],
        "label_start": "", "label_end": "AI-generated images and narration",
    },
    "education": {
        "label": "Educational",
        "rules": """- Teach one clear idea at a time, building from basics. Recap key points at the end.""",
        "research": ["wikipedia"], "style": "clean cinematic illustrative still, soft light, uncluttered composition",
        "voice": "af_heart", "short_voice": "af_heart", "mood": "lesson", "category_id": "27",
        "tags": ["education", "explained"],
        "label_start": "", "label_end": "AI-generated images and narration",
    },
    "book_summary": {
        "label": "Book Summaries",
        "rules": """- Summarize the book's key ideas in your own words; never reproduce passages. Name the author and title.
- Add takeaways the viewer can apply. Note that the video is a summary, not a substitute for the book.""",
        "research": ["wikipedia"], "style": "cinematic conceptual still life and scenes, warm library light, painterly",
        "voice": "bm_fable", "short_voice": "bm_fable", "mood": "lesson", "category_id": "27",
        "tags": ["book summary", "books"],
        "label_start": "Book summary · not affiliated with the author or publisher", "label_end": "AI-generated images and narration",
    },
    "biography": {
        "label": "Biographies",
        "rules": """- Accurate life events in order. Never invent quotes. For living people, stick to well-documented public facts.""",
        "research": ["wikipedia"], "style": "cinematic biographical film still, period-appropriate setting, natural light (no realistic likeness of real faces)",
        "voice": "am_michael", "short_voice": "am_michael", "mood": "emotional", "category_id": "27",
        "tags": ["biography", "life story"],
        "label_start": "Illustrations are AI-generated, not real photos", "label_end": "AI-generated images and narration",
    },
    "technology": {
        "label": "Technology",
        "rules": """- Accurate, current, no hype. Explain how things work and trade-offs.""",
        "research": ["wikipedia"], "style": "sleek cinematic tech still, cool tones, shallow depth of field",
        "voice": "am_michael", "short_voice": "am_michael", "mood": "scifi", "category_id": "28",
        "tags": ["technology", "tech explained"],
        "label_start": "", "label_end": "AI-generated images and narration",
    },
    "philosophy": {
        "label": "Philosophy",
        "rules": """- Present ideas fairly with their strongest arguments and main objections. Attribute ideas correctly.""",
        "research": ["wikipedia"], "style": "contemplative cinematic still, classical architecture, chiaroscuro light, painterly",
        "voice": "bm_george", "short_voice": "bm_george", "mood": "psychological", "category_id": "27",
        "tags": ["philosophy", "stoicism", "wisdom"],
        "label_start": "", "label_end": "AI-generated images and narration",
    },
    "business": {
        "label": "Business Stories",
        "rules": """- Business storytelling: how companies started, made money, competed, failed or recovered. Hook with the
  turning point, then tell it as a story with real people, decisions, conflicts and consequences; end with one clear
  business lesson.
- Every number (revenue, price, valuation, market share, dates) must come from the research notes. If a figure is
  not in the notes, describe it without a number. Never invent statistics, quotes, scandals or financial results.
- Clearly separate facts from interpretation or speculation ("Analysts argued...", "One explanation is...").
- Not financial advice: never tell viewers to buy, sell or invest in anything.
- Charts: when the notes contain 3-8 comparable figures (e.g. yearly revenue), add a scene with a "chart" object
  instead of an image (see the format). Use only numbers that appear in the notes, with the source in "source".
- Do not show or describe real people's faces; use silhouettes, products, buildings, places and symbols.""",
        "research": ["wikipedia"],
        "style": "cinematic corporate documentary still, dramatic lighting, shallow depth of field, rich teal and amber "
                 "grade, premium editorial look, people only as silhouettes or from behind, no faces, no logos, no "
                 "brand marks, no signs, no readable text or letters anywhere",
        "voice": "am_michael", "short_voice": "am_michael", "mood": "mystery", "category_id": "27",
        "tags": ["business", "business stories", "company history", "how companies make money", "entrepreneurship"],
        "label_start": "", "label_end": "AI-generated images and narration · not financial advice",
        "charts": True, "quick_shorts": True,
        "playlists": ["Company Origins", "How They Make Money", "Billion-Dollar Failures", "Business Rivalries",
                      "Billionaire Stories", "Marketing & Pricing", "Corporate Scandals", "Everyday Economics"],
    },
    # Owner 2026-12-17: Money Mechanics left business storytelling for space and physics. In faceless-channel data
    # (VIDIO, Nov 2026) science & space had the highest median Shorts views (104K) and money & business one of the
    # lowest (3.8K); kept as an option; the channel went to "history_docs" instead (see below).
    "space": {
        "label": "Space & Physics",
        "rules": """- Curiosity-driven space and physics: the scale of the universe, black holes, planets and moons, stars,
  strange objects, real missions and discoveries, and "what if" thought experiments (what if you fell into a black
  hole, what if the Moon disappeared). Hook with the most mind-bending fact in plain words, then build understanding
  step by step; every chapter opens with a new question and pays it off.
- Make scale tangible with everyday analogies and comparisons ("if the Sun were a beach ball, Earth would be a pea
  26 metres away"), and work the numbers out correctly from the research notes.
- Every number (distance, size, mass, temperature, date, mission detail) must come from the research notes. Never
  invent discoveries, quotes, missions or figures. Mark hypotheses and open questions as open ("scientists think",
  "one idea is", "nobody knows yet"). "What if" scenarios are thought experiments: say so, and base them on real physics.
- No pseudoscience, astrology, conspiracy theories or fake alien claims; no doom fear-mongering (asteroid or solar
  storm topics state the real risk calmly). Recent news only if it is in the notes.
- Narrator voice: a curious, confident guide, short vivid sentences, "you". Never pose as a scientist or astronaut and
  never invent personal experience. One natural call to action at the end: "Subscribe for more of the universe."
- Charts: when the notes contain 3-8 comparable figures (planet sizes, distances, temperatures, star masses), add a
  "chart" scene, using only numbers that appear in the notes, with the source.
- Visuals: cinematic space scenes (planets, stars, nebulae, spacecraft, surfaces, diagrams of scale), no astronauts'
  faces, no real people, no logos, flags, mission patches or readable text.""",
        "research": ["wikipedia"],
        "style": "cinematic photorealistic space art, deep black space, vivid nebula colours, dramatic rim light on "
                 "planets, enormous sense of scale, IMAX documentary still, high detail, no people's faces, no logos, "
                 "no flags, no text or letters anywhere",
        # Edge "Andrew": the owner's chosen natural voice (Kokoro sounded slow and AI on Body Decoded)
        "voice": "en-US-AndrewNeural", "short_voice": "en-US-AndrewNeural", "mood": "scifi", "category_id": "28",
        "voice_variety": True,
        "tags": ["space", "universe", "astronomy", "physics", "black holes", "planets", "science explained",
                 "cosmos", "space documentary"],
        "label_start": "", "label_end": "AI-generated visuals and narration · artist's impressions, not real photos",
        "charts": True, "quick_shorts": True,
        "hook_example": "A teaspoon of a neutron star weighs a billion tonnes.",
        "short_cta": 'watch the full video, ending with exactly: "The full video is on the channel."',
        "playlists": ["What If...", "Black Holes", "Planets & Moons", "Scale of the Universe", "Stars & Supernovae",
                      "Space Missions", "Physics Explained", "Strange Space Objects"],
    },
    # Owner 2026-12-17 (final): the old Money Mechanics channel becomes History Decoded: famous disasters, mysteries
    # and turning points. Chosen for earnings: strong Shorts AND long-video views in faceless-channel data (VIDIO, Nov
    # 2026: history 79K / 27K median), long videos bring the watch hours monetization needs, and it is not a sensitive
    # (health / finance) topic. Its own key so Bible Chronicles' "history" profile keeps going to Bible Chronicles.
    "history_docs": {
        "label": "History: Disasters, Mysteries & Turning Points",
        "rules": """- Famous history people already search for: disasters (Titanic, Pompeii, the Hindenburg), unsolved
  mysteries (Roanoke, the Mary Celeste), lost cities and empires, engineering failures and turning points. Hook with
  the most surprising true detail in plain words, then tell it as a story with real people, decisions and
  consequences, and end with why it still matters today and a question for viewers.
- Accurate dates, names, places and numbers, only from the research notes. Never invent quotes, people, events or
  figures. Clearly separate established fact from theory, legend and debate ("historians disagree", "one theory is").
  No conspiracy theories, no fake "hidden history".
- Have a point of view: one clear thesis in the first 30 seconds ("The Titanic didn't sink because of the iceberg
  alone"), argued with evidence; add at least one thing most people miss.
- Advertiser-friendly and respectful: no graphic descriptions of death, injury or violence (say what happened,
  not how bodies looked), no sensationalising victims, and no events from the last 30 years, terror attacks,
  genocides or school shootings. Wars only at the level of decisions and consequences, never combat gore.
- Narrator, never a historian or eyewitness: no invented personal experience, no "as a historian".
- The channel's call to action is "Subscribe for more history." Use it once, as the closing line.
- Charts: when the notes contain 3-8 comparable figures (dates, sizes, costs, distances), add a "chart" scene using
  only numbers from the notes, with the source.
- Visuals: cinematic, period-accurate scenes, places, ships, buildings, objects and maps; real people only from
  behind, in silhouette or at a distance (no realistic portraits of real people); no gore, no bodies, no logos,
  flags with readable text, or readable text anywhere.""",
        "research": ["wikipedia"],
        "style": "cinematic historical documentary film still, period-accurate setting, costume and architecture, "
                 "moody natural light, rich film colour grade, 35mm, epic sense of place, people only from behind, "
                 "in silhouette or at a distance, no faces in close-up, no gore, no text or letters anywhere",
        # Edge "Andrew": the owner's chosen natural voice (Kokoro sounded slow and AI on Body Decoded)
        "voice": "en-US-AndrewNeural", "short_voice": "en-US-AndrewNeural", "mood": "mystery", "category_id": "27",
        "voice_variety": True,
        "tags": ["history", "history documentary", "history mysteries", "historical disasters", "unsolved mysteries",
                 "ancient history", "history explained", "what really happened"],
        "label_start": "", "label_end": "AI-generated visuals and narration · reconstructions, not historical photos",
        "charts": True, "quick_shorts": True,
        "hook_example": "The Titanic's lookouts had no binoculars.",
        "short_cta": 'watch the full video, ending with exactly: "The full video is on the channel."',
        # rotated by planner.pick_format so no two videos in a row share a shape
        "formats": {
            "documentary": "the full story in order, from the warning signs to the aftermath",
            "investigation": "open with the mystery or question, test the theories one by one, reveal the best answer",
            "countdown": "4-6 decisions, mistakes or moments that led to it, each a mini-story, best last",
            "myth_vs_fact": "what most people believe about it, then what the evidence really shows, point by point",
            "turning_point": "the one moment everything changed: before, the moment itself, and how the world after differs",
        },
        "playlists": ["History's Mysteries", "Disasters That Changed History", "Turning Points", "Lost Cities & Empires",
                      "Engineering Failures", "Ancient Worlds", "Myths vs History"],
    },
    # Owner 2026-12-23: History Decoded becomes an ARABIC channel about Arab history, narrated by VoiceTut (Mohammed).
    "arab_history": {
        "label": "Arab Tales, the Prophet's Battles & Arab History (Arabic)",
        "rules": """- Famous Arab tales and stories from Arab history that Arabic-speaking viewers already know or search for: pre-Islamic Arabia
  and its kingdoms (Petra and the Nabataeans, Palmyra and Queen Zenobia, the kingdom of Saba), the great Arab cities
  and states (Damascus of the Umayyads, Abbasid Baghdad and the House of Wisdom, Fatimid and Mamluk Cairo, Kairouan,
  Al-Andalus from Cordoba to the fall of Granada), famous figures (scientists, travellers, rulers, poets: Ibn Battuta,
  Ibn Khaldun, Al-Khwarizmi, Ibn al-Haytham, Saladin, Shajar al-Durr), turning points, lost cities, mysteries and
  great building projects. Hook with the most surprising true detail, then tell it as a story with real people,
  decisions and consequences, and end with why it still matters and a question for viewers.
- Accurate dates, names, places and numbers, only from the research notes. Never invent quotes, people, events or
  figures. Clearly separate established fact from legend, tradition and debate ("يقول المؤرخون", "تروي الحكاية",
  "اختلف المؤرخون"). No conspiracy theories, no fake "hidden history".
- Two kinds of videos, mixed (owner 2026-12-23, final): (1) the battles of the Prophet ﷺ with Quraysh and the events
  around them (the Hijra, Badr, Uhud, the Trench, Hudaybiyya, the conquest of Mecca) and (2) Arab tales ("حكايات
  العرب"): heroes, poets and tribes of old Arabia (عنترة بن شداد، حاتم الطائي، امرؤ القيس، الزير سالم وحرب البسوس، داحس
  والغبراء، زرقاء اليمامة), famous Arab sayings and the stories behind them, and tales from Arab history.
- The Prophet's battles: tell them with deep respect, following the well-known accounts of the Sira and the research
  notes: say "النبي محمد صلى الله عليه وسلم" or "النبي عليه الصلاة والسلام" (in narration write
  the blessing in full after his name every time, because the voice cannot read the ﷺ sign; ﷺ only in titles,
  descriptions and pinned comments), "رضي الله عنه" after a companion's name;
  never invent words, thoughts or dialogue for the Prophet or the companions, never joke about them, and say "تذكر كتب
  السيرة" when an event comes from the Sira. Battles at the level of plans, decisions, places and consequences.
- Arab tales: many are legend or poetry tradition: say so clearly ("تروي الحكاية"، "تقول الرواية"، "يختلف المؤرخون"),
  keep what the sources say, never present legend as proven fact.
- Respectful and neutral on religion, sects and today's countries and politics: tell history, never take sides in
  religious or sectarian disputes, never insult a people, faith or country, and nothing about events of the last 30
  years.
- Advertiser-friendly: no graphic descriptions of death, injury or violence; wars only at the level of decisions and
  consequences, never combat gore.
- Sound (owner 2026-12-23): give scenes fitting "sfx": "horses" when riders or armies move, "battle" for the clash of
  armies and men shouting, "swords" for single fights, "sand" or "wind" for the desert, "crowd" for markets and
  gatherings, "footsteps" for walking; about one scene in three gets an effect, not every scene. Calm desert music plays
  softly under the voice by itself.
- STORYTELLING, not reading (owner 2026-12-23: "it sounds like someone reading, not someone telling a story"):
  narrate like a حكواتي telling the story to friends, in Egyptian colloquial (see the LANGUAGE rule). Short spoken
  sentences of 6-14 words, one idea each, everyday words. Put the listener inside the scene ("تخيّل الصحراء في تلك الليلة..."),
  build suspense with questions and turns ("لكن..."، "وفجأة..."، "وهنا بدأت الحكاية الحقيقية."), tell what people
  did, decided and felt, then what happened next. Never a row of dates, numbers or names: at most one date per
  chapter. Every scene moves the story forward; recap nothing.
- Write for the voice: commas where a storyteller takes a breath, "..." for a dramatic pause, vowel marks only on a
  name or word the voice would clearly misread (not everywhere). Never put two sentences that start with the same words
  next to each other.
- The narrator was NOT there: never "we", "us", "our army", "قررنا"، "اجتمعنا"، "جيشنا"; always "المسلمين"، "قريش"، "هم".
- NEVER put words in the mouth of the Prophet or a companion: no "قال النبي إن..." and no invented speech or thoughts.
  Tell what they did ("استشار أصحابه"، "اختار المكان جنب الآبار") and, only if the research notes quote it, a famous
  saying word for word with "زي ما بتقول كتب السيرة". No invented details at all: if it is not in the notes, leave it out.
- Narrator, never a historian or eyewitness: no invented personal experience.
- The app itself adds "صلّوا على النبي" as the first line and the call to action as the last line of every video and
  Short (owner 2026-12-23): do NOT write any greeting, prayer line or like/subscribe request yourself.
- Charts: when the notes contain 3-8 comparable figures (dates, sizes, distances), add a "chart" scene using only
  numbers from the notes, with the source.
- Visuals: cinematic, period-accurate scenes of places, cities, markets, ships, manuscripts, buildings, objects and
  maps; people only from behind, in silhouette or at a distance (no realistic portraits of real people); no gore, no
  flags or readable text anywhere.
- Pictures follow the story's ERA, written in English in every "visual": old Arabia before Islam (Antarah, Hatim,
  the Basus war, Imru al-Qais) = open desert, Bedouin tents of black goat hair, camels, Arabian horses, campfires,
  oases, wells, rocky valleys, tribal gatherings; NO mosques, minarets, domes or cities. Early Islam (the Hijra and the
  battles) = Mecca and Medina as small towns of mud-brick and stone houses, palm groves, wells, desert valleys and
  hills, camps and armies seen far away; no big domes or tall minarets (they came centuries later). Later eras
  (Damascus, Baghdad, Cairo, Al-Andalus) = palaces, mosques, markets and libraries of that city and century. Vary the
  shots: wide landscapes, close-ups of objects (a sword, a saddle, a bowl, a camel's head), maps, riders, campfires,
  crowds at a distance; never the same "man from behind in front of a building" twice in a row.
- NEVER depict the Prophet ﷺ, any prophet, the Prophet's family or the companions in any picture, not even as a
  silhouette, from behind or as a light: in their scenes show only places, landscapes, the desert, wells, tents,
  camels, palm trees, distant armies of unidentifiable figures, maps, swords or banners without text. Never write a
  "visual" that names them.""",
        "research": ["wikipedia"], "needs_research": True,
        "dialect": "egyptian",  # planner.to_egyptian: the Egyptian agent re-reads every line
        # owner 2026-12-23: the first pictures showed mosques and street lamps in a pre-Islamic story: the look follows
        # the story's era, set in each scene's "visual" (see the rules), never a generic Islamic city
        "style": "cinematic historical documentary film still, period-accurate setting for the story's exact era, natural "
                 "desert sunlight or campfire light, rich film colour grade, 35mm, epic sense of place, people only from "
                 "behind, in silhouette or at a distance, no faces in close-up, no gore, no text, letters, signs or "
                 "calligraphy anywhere, no modern objects, no street lamps",
        "voice": "ar-VoiceTut-Mohammed", "short_voice": "ar-VoiceTut-Mohammed", "mood": "desert", "category_id": "27",
        "tags": ["تاريخ العرب", "التاريخ العربي", "حكايات التاريخ", "تاريخ", "قصص تاريخية", "الأندلس", "التاريخ الإسلامي",
                 "وثائقي"],
        "label_start": "", "label_end": "صور وتعليق صوتي بالذكاء الاصطناعي · مشاهد تخيلية وليست صورًا تاريخية",
        "charts": True, "quick_shorts": True,
        "hook_example": "سقطت غرناطة دون معركة كبيرة.",
        "short_cta": 'watch the full video, ending with exactly: "الحكاية كاملة على القناة."',
        # owner 2026-12-23: every long video and Short starts and ends with these lines (added by planner._bookend)
        "open_line": "صلّوا على النبي، عليه الصلاة والسلام.",
        "close_line": "ماتنسوش اللايك والاشتراك، وصلّوا على النبي، وهستناكم بكرة على القهوة في قصة جديدة.",
        # owner 2026-12-23: VoiceTut is trained on Egyptian Arabic only; narration in فصحى came out slurred and read.
        # The narration is now told in Egyptian colloquial, like a café storyteller.
        "ar_rule": """LANGUAGE: the narration ("text" of every scene, in the long video and the Shorts) is spoken EGYPTIAN
COLLOQUIAL Arabic (العامية المصرية), exactly like a man telling the story to his friends on an ahwa (قهوة) in Cairo
(owner 2026-12-23): warm, relaxed, talking TO the listeners, asking them questions, reacting to the story himself
("يا نهار أبيض!"، "تصدّق؟"), never reading. Examples: "تخيّل يا سيدي...",
"بص بقى..."، "وهنا بقى الحكاية قلبت"، "عارف حصل إيه؟". Natural Egyptian words and grammar (ده، دي، كان عايز، راح، مش،
إزاي، ليه، عشان، دلوقتي), never فصحى sentence structure. Names, places, poetry lines and any Quran verse or hadith stay in
their original wording (say "زي ما بيقول القرآن" / "زي ما قال الشاعر" before them). EVERYTHING else the viewer
sees is Egyptian colloquial too (owner 2026-12-23: "خلي كله بالعامية المصرية"): titles, hook lines, screen hooks,
thumbnail text, chapter titles, descriptions, hashtags and pinned comments ("إزاي عنترة اتحول من عبد لأشهر فارس
عند العرب؟"). Keep the main names and keywords people search for (عنترة بن شداد، غزوة بدر) in every title. Keep JSON keys, "visual" descriptions (ENGLISH), "camera", "sfx", "delivery"
and "beat" values in English. Write numbers as words. No English words inside the narration. Vowel marks only on a
word the voice would clearly misread.""",
        "formats": {
            "documentary": "the full story in order, from the beginning to what it left behind",
            "investigation": "open with the mystery or question, test the explanations one by one, reveal the best answer",
            "countdown": "4-6 decisions, moments or achievements that shaped it, each a mini-story, best last",
            "myth_vs_fact": "what most people believe about it, then what the sources really say, point by point",
            "turning_point": "the one moment everything changed: before, the moment itself, and what came after",
        },
        "playlists": ["غزوات الرسول ﷺ", "حكايات العرب", "أبطال وشعراء العرب", "حكايات من تاريخ العرب", "مدن عربية مفقودة", "علماء ورحالة عرب", "الأندلس", "لحظات غيرت التاريخ",
                      "ألغاز التاريخ العربي"],
    },
    "fitness": {
        "label": "Fitness & the Human Body",
        "rules": """- Curiosity-driven fitness science: what happens to the body with a habit, exercise or routine. When the
  science supports it, tell it as a progressive timeline (Day 1, Week 1, Week 2..., Day 30) and use those as chapter
  titles; if evidence doesn't support exact timing, use broader stages ("first days", "after a few weeks").
- Explain the anatomy involved, what the body does, realistic adaptations, benefits, limits, common mistakes,
  recovery and safe practical advice. End with what the habit cannot do alone and a question for viewers.
- Open with the most surprising thing that happens to the viewer's body, said plainly in under 12 words; no slow
  scene-setting. Talk to "you" in short, punchy sentences; each chapter opens with a new question and pays it off fast.
- Voice (owner 2026-12-12): a confident coach who knows the science: direct, sure of itself, short plain sentences,
  "you". At most ONE light joke per chapter; no running gags, roasting or sarcasm. Shorts: the same coach voice,
  faster, very short sentences and fragments. Give an easy-to-hard ladder and a tiny starting program, and end by
  looping back to the opening line. Every chapter must teach a concrete fact (a number, a study result, a mechanism). Say "not a clean study" only right after naming a specific small or uncontrolled
  study. No dares that could hurt someone (no heavy lifts or max efforts "right now"). No sponsor reads or product plugs.
  Hedge where the evidence needs it, but not in every line.
- The channel's call to action is "Subscribe to build your body." Use it as the closing line of the final chapter
  (once, no other like/subscribe requests).
- Use only facts from the research notes (scientific abstracts and Wikipedia). Never invent studies, numbers,
  percentages or timelines. Say "studies suggest" / "in one trial" and keep claims as strong as the evidence.
- Never promise guaranteed muscle growth, fat loss or transformations; never claim spot fat reduction; no dangerous
  challenges, steroids or supplement hype. Say results depend on training history, nutrition, intensity, genetics,
  sleep and recovery. Educational only, not medical advice; suggest seeing a professional for health conditions.
- Visuals (owner 2026-12-12, the ONLY look): the character library's anime anatomy guy, a black-and-white ink drawing
  of a young man in dark green shorts on a dark navy-black background, with the working muscle glowing purple. Use
  ONLY these character ids: "skinny" (thin beginner), "beginner" (everyday build, a little soft belly) and "athlete"
  (trained build); e.g. "beginner" for Day 1 / before and "athlete" for Day 30 / after. In each "visual" say which
  character, the view (front view / side view / back view), the simplest still moment of the exercise (top of a
  push-up, bottom of a squat, forearm plank, hanging from a bar) and which muscle glows purple, ending with "wearing
  his dark green shorts, dark navy-black background". Never the old blue x-ray hologram, never a realistic photo.
- Charts: only when the notes contain comparable numbers (e.g. results of a study), with the source.""",
        "research": ["papers", "wikipedia"], "clean_query": True,
        # Owner 2026-12-12: the anime anatomy look of the character library (the old blue x-ray look is retired)
        "style": "black and white anime-style anatomy illustration, clean confident ink line art with soft grey "
                 "shading, the figure drawn in white with grey shading, plain dark navy-black background, the named "
                 "muscle filled with soft glowing purple-violet colour, everything else black and white except the dark "
                 "green shorts, educational fitness illustration, no text, no logos",
        # Owner 2026-12-08: no human faces; copies on other channels (also_upload) reuse the original 3D anatomy
        # images (the photo-real athlete copy look was removed).
        # Owner 2026-12-17: Edge "Andrew" at normal speed (picked from voice samples; Kokoro Fenrir sounded slow and AI)
        "voice": "en-US-AndrewNeural", "short_voice": "en-US-AndrewNeural", "mood": "energy", "category_id": "27",
        # Owner 2026-12-15: the narration's tune changes line by line (pitch and pace per delivery), never one flat tune
        "voice_variety": True,
        "tags": ["fitness", "workout", "human body", "exercise science", "muscle", "anatomy", "health"],
        "label_start": "", "label_end": "AI-generated visuals and narration · educational, not medical advice",
        "charts": True,
        # Body Decoded call to action at the end of each Short that has a long video
        "short_cta": 'watch the full video, ending with exactly: "Go watch the whole video, and subscribe to build your body."',
        "playlists": ["30-Day Challenges", "What Happens If...", "Muscle Science", "Nutrition & Supplements",
                      "Recovery & Sleep", "Myths Busted"],
    },
    # Owner 2026-12-22: the default channel (repo key "bible-chronicles", on YouTube "English@studios") becomes an
    # English-learning channel for learners everywhere, taught in simple English only. 1 long video + 2 Shorts a day.
    "english_lessons": {
        "label": "Learn English",
        "rules": """- Teach English to learners from any country, in simple, clear English only (no other language).
  Aim at intermediate learners (about CEFR B1): common words, short sentences, a calm steady pace.
- One clear lesson per video: everyday phrases, phrasal verbs, idioms, common mistakes, words that are often
  confused, grammar made simple, pronunciation tips, or English for real situations (travel, work, the doctor, small
  talk).
- The opening (owner 2026-12-23, channel audit): the very first sentence, under 15 words, IS the lesson's sharpest
  example - the exact wrong sentence ("Do you say 'I am agree'?"), the confusing phrase in a sentence, or the first
  quiz question. Never open with "Have you ever", a greeting, or a general claim about learning. The second sentence
  names the lesson and what the viewer will be able to say, in under 15 words. Never use the wording "By the end of
  this lesson/video/quiz". Get to the first real example within 15 seconds.
- Titles (owner 2026-12-23, channel audit): name the exact word, phrase or mistake taught, and vary the shape
  between videos: a question ("What Does 'Call It a Day' Mean?"), "X vs Y", a number ("7 Phrases for ..."), a
  challenge ("Can You Answer These 3?"), a situation ("English at the Doctor's"). Start a title with "Stop" only
  rarely, never two videos in a row. Every Short gets its own distinct title.
- Thumbnail text: 2-4 words of grammatically correct English (an English-teaching channel cannot have a mistake on
  its thumbnail: "SPEAK LIKE A NATIVE", never "SPEAK LIKE NATIVE"), saying something the title does not repeat.
- Teach by example: for every word, phrase or rule give its meaning in plain words and at least two short natural
  example sentences from daily life. Show a wrong example next to the right one when explaining a mistake.
- The narration is shown as captions, so learners read along: keep each scene to one idea, spell everything
  correctly, and say each new word or phrase clearly, then repeat it once ("Run out of. Run out of.").
- Be correct: standard, natural modern English (say when British and American English differ). Never invent
  etymologies, statistics or "rules" that are not true; say "usually" when a rule has exceptions.
- Recap every word or rule at the end, then give the viewer a tiny practice task ("Write your own sentence with
  ... in the comments").
- Friendly, encouraging teacher-narrator; never pose as a certified teacher and never invent personal experience.
- The channel's call to action is "Subscribe and become a fluent English speaker, one lesson at a time." Use it
  once, as the closing line of every long video (owner 2026-12-22: every video and every Short ends with it).
- Visuals: warm, bright illustrated everyday scenes that show the situation (a café, an airport, an office, a
  kitchen, friends talking); people shown naturally, no logos or brand marks, no readable text inside images.""",
        "research": [],  # Wikipedia searches for lesson titles returned unrelated pages (e.g. "Stop motion")
        "style": "bright friendly illustrated everyday scene, clean modern flat-shaded digital illustration, warm soft "
                 "light, cheerful colours, uncluttered composition, no text, no letters, no logos",
        "voice": "en-US-AndrewNeural", "short_voice": "en-US-AndrewNeural", "mood": "lesson", "category_id": "27",
        "tags": ["learn english", "english lesson", "english vocabulary", "english grammar", "speak english",
                 "esl", "english phrases", "english for beginners"],
        "label_start": "", "label_end": "AI-generated visuals and narration",
        "quick_shorts": True,
        "hook_example": "Do you say 'I am agree'? Here is the right way.",
        # owner 2026-12-23 (channel audit): show the writer the channel's recent titles and keep every title unique
        "unique_titles": True,
        "short_cta": 'watch the full lesson and subscribe, ending with exactly: "Full lesson on the channel. Subscribe and become a fluent English speaker."',
        # Shorts with no long lesson (Shorts packs): the same subscribe line (owner 2026-12-22)
        "solo_cta": 'subscribe, ending with exactly: "Subscribe and become a fluent English speaker."',
        # owner 2026-12-23: more quiz Shorts. Most Shorts are quizzes (every 3rd is a normal mini-lesson for variety)
        # quiz Shorts alternate between these two kinds (owner 2026-12-23: level checks too)
        "short_quiz": [
            "three quick questions about everyday English expressions or words (what it means, or which sentence is "
            "correct), each with two short choices A and B and a one-second pause, the answer revealed right after "
            "each; then say exactly: \"Write in the comments how many you got right out of 3.\" and then the "
            "closing line",
            "a quick level check: three questions that get harder (one at A2, one at B1, one at B2, name the level "
            "of each), each with two short choices A and B, the answer revealed right after each; then read the key "
            "as plain sentences: \"If you got 1 or none right, your level is A2 or below. If you got 2 right, your level is B1. If you "
            "got all 3 right, your level is B2 or higher.\" (only a quick guide) and say exactly: \"Write your "
            "level in the comments.\" and then the closing line",
        ],
        "short_quiz_skip_every": 3,
        # rotated by planner.pick_format so no two videos in a row share a shape
        "formats": {
            "phrases": "10-15 useful words or phrases on one theme, each with meaning and two example sentences",
            "mistakes": "5-8 common learner mistakes: the wrong sentence, the right one, and why",
            "situation": "a real-life situation (ordering food, a job interview) taught step by step with a model dialogue",
            "grammar": "one grammar point made simple: the rule, many examples, the exceptions, a quick quiz",
            "confused_words": "pairs of words learners mix up (make/do, say/tell), each explained with examples and a quiz",
            # owner 2026-12-23: expressions quiz; viewers comment how many they got right
            "expressions_quiz": "a quiz on 8-10 everyday English expressions: for each, show it in a sentence, ask what "
                                "it means with three choices (A, B, C), tell the viewer to pause and answer, then reveal "
                                "the right answer with two more examples; recap all of them at the end, then say exactly: "
                                "\"Write in the comments how many you got right out of 10.\" (use the real number of "
                                "questions) before the closing line",
            # owner 2026-12-23: level tests (A1, A2, B1, B2, C1)
            "level_test": "an English level test: 15 questions in 5 rounds of 3 that get harder, round 1 at A1, then "
                          "A2, B1, B2 and C1 (CEFR); name the level of each round as it starts; each question has three "
                          "choices A, B, C, a pause to answer, then the right answer and a short reason; at the end "
                          "read the score key as plain sentences: \"If you got 0 to 3 right, your level is A1. If you "
                          "got 4 to 6 right, your level is A2.\" and so on (7-9: B1, 10-12: B2, 13-15: C1), and say it is "
                          "only a quick guide, not an official test; then say exactly: \"Write your score and your "
                          "level in the comments.\" before the closing line",
        },
        "playlists": ["Everyday English Phrases", "Common English Mistakes", "English Grammar Made Simple",
                      "Phrasal Verbs & Idioms", "English for Real Life", "Vocabulary Builder"],
    },
    "storytelling": {
        "label": "General Storytelling",
        "rules": """- Original fiction unless the topic is a real event. If fiction, never present it as true.""",
        "research": [], "style": "cinematic film still, dramatic lighting, 35mm, rich color grade",
        "voice": "af_heart", "short_voice": "af_heart", "mood": "mystery", "category_id": "24",
        "tags": ["story", "storytime"],
        "label_start": "", "label_end": "AI-generated images and narration",
    },
}

VISUAL_STYLES = {
    "cinematic": "",  # profile default
    "painterly": "oil painting, visible brush strokes, classical composition, museum-quality fine art",
    "storybook": "soft watercolor storybook illustration, gentle palette, hand-painted texture",
    "dramatic": "high-contrast chiaroscuro, deep shadows, single strong light source, moody",
    "anime": "detailed anime film background art style, cinematic lighting, original characters",
    # Owner 2026-12-09: Body Decoded character look "B" (wooden artist mannequins). Replaces the profile style.
    "wooden": "clean flat 2D vector illustration, wooden artist's mannequin figures with smooth featureless "
              "egg-shaped heads (no face, no eyes, no mouth), visible round ball joints at shoulders, elbows, hips "
              "and knees, simple soft shading, plain warm beige background, the worked muscles shaded bright red, "
              "clear uncluttered composition, educational fitness illustration, no text, no logos",
    # Owner 2026-12-11: test look "anime anatomy" (black-and-white ink drawing, the named muscle glowing purple),
    # used with the reference sheet assets/characters/anatomy-guy. Replaces the profile style.
    "anime_anatomy": "black and white anime-style anatomy illustration, clean confident ink line art with soft grey "
                     "shading, the figure drawn in white with grey shading, plain dark navy-black background, the named muscle "
                     "filled with soft glowing purple-violet colour, everything else black and white except the dark "
                     "green shorts, educational fitness illustration, no text, no logos",
    # Owner 2026-12-17: the orange mascot look (assets/characters/mascot). Replaces the profile style.
    "mascot": "flat 2D cartoon vector illustration with thick dark outlines, a bald orange-skinned character with a dark "
              "navy visor with two white dots, a black heartbeat line on the chest and navy shorts, plain dark navy "
              "background, simple clear composition, educational fitness illustration, no text, no letters, no logos",
}

# Owner 2026-12-12: Body Decoded's character library (pictures made by the owner with Gemini). Plans in the
# anime_anatomy look use these ids; finalize() fixes their looks and points them at these pictures.
LIB = "assets/characters/anatomy-guy/"
_INK = "short messy dark hair, plain dark green athletic shorts, barefoot, drawn in black-and-white anime ink style with grey shading"
LIBRARY_CHARACTERS = {
    "skinny": {"name": "The skinny beginner", "look": f"thin young man with a skinny beginner build, {_INK}",
               "refs": {"default": LIB + "skinny.png", "back": LIB + "skinny-back.jpg"}},
    "beginner": {"name": "The beginner", "look": f"young man with an everyday build and a little soft belly, {_INK}",
                 "refs": {"default": LIB + "average.png", "back": LIB + "average-back.jpg"}},
    "athlete": {"name": "The trained man", "look": f"athletic muscular young man, {_INK}",
                "refs": {"default": LIB + "trained.png", "back": LIB + "trained-back.jpg", "lineup": LIB + "sheet.png"}},
}

# Owner 2026-12-17: the orange mascot (bald, dark navy visor with two white dots, heartbeat line on the chest, navy
# shorts), made with fal.ai nano-banana. Pictures: assets/characters/mascot/ (see its README). New pictures are only
# made with the owner's approval (workflow "Mascot new pictures") and then stay in the library for good.
MASC = "assets/characters/mascot/"
_MASC = ("bald orange-skinned cartoon character with a dark navy visor with two white dots over the eyes, a black "
         "heartbeat line on the chest, plain navy shorts, barefoot, flat cartoon style with thick dark outlines")
MASCOT_CHARACTERS = {
    "skinny": {"name": "The skinny mascot", "look": f"thin skinny build, {_MASC}",
               "refs": {"default": MASC + "skinny-on-scale.jpg"}},
    "muscular": {"name": "The muscular mascot", "look": f"very muscular build, {_MASC}",
                 "refs": {"default": MASC + "muscular-standing.jpg"}},
}
# visual style -> its character library (the channel's one allowed look is one of these)
STYLE_LIBRARIES = {"anime_anatomy": LIBRARY_CHARACTERS, "mascot": MASCOT_CHARACTERS}

# Visual styles that replace the profile's own look instead of being added in front of it
REPLACE_STYLES = {"wooden", "anime_anatomy", "mascot"}

# Kokoro-82M voices (Apache-2.0). Only English voices are offered for now.
VOICES = {
    "bm_george": "George · British male, deep", "bm_fable": "Fable · British male, warm",
    "am_michael": "Michael · American male", "am_fenrir": "Fenrir · American male, dramatic",
    "af_heart": "Heart · American female, warm", "af_bella": "Bella · American female",
    "af_nicole": "Nicole · American female, soft", "bf_emma": "Emma · British female",
    "ar-EG-ShakirNeural": "شاكر · Arabic male (Egypt)", "ar-EG-SalmaNeural": "سلمى · Arabic female (Egypt)",
    "ar-SA-HamedNeural": "حامد · Arabic male (Saudi)",
    "en-US-AndrewNeural": "Andrew · American male, natural (Edge)",
}
VOICES.update({f"ar-VoiceTut-{n}": f"{n} · Egyptian male (VoiceTut)" for n in lang.VOICETUT_MALE})
VOICES.update({f"ar-VoiceTut-{n}": f"{n} · Egyptian female (VoiceTut)" for n in lang.VOICETUT_FEMALE})
LANGUAGES = {"en-US": "English (US)", "en-GB": "English (UK)", "ar": "العربية (Arabic)"}


def get(name):
    return PROFILES.get(name) or PROFILES["storytelling"]


def style_for(profile, visual_style):
    extra = VISUAL_STYLES.get(visual_style or "cinematic", "")
    if visual_style in REPLACE_STYLES:
        return extra
    base = get(profile)["style"]
    return f"{extra}, {base}" if extra else base
