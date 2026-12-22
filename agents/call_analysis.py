"""Agent 1: تحليل مكالمة واحدة -> JSON منظم يستخدمه Agent 2 و 3."""
from analysis import qwen_analyze
from i18n import CATEGORIES, EMOTIONS
from .llm import AgentError, ask_json, need_text

CHUNK = 500  # كلمة، عشان المكالمات الطويلة ما تنقص بصمت


def sentiment_of(score):
    return "negative" if score >= 70 else "neutral" if score >= 40 else "positive"


def _validate(source):
    def check(d):
        complaints = []
        for c in d.get("complaints") or []:
            evidence = str(c.get("evidence", "")).strip()
            # ما نقبل شكوى بدون دليل منقول من نص المكالمة نفسه
            if not evidence or " ".join(evidence.split()) not in source:
                continue
            complaints.append({"category": c["category"] if c.get("category") in CATEGORIES else "other",
                               "title_ar": need_text(c, "title_ar"), "title_en": need_text(c, "title_en"),
                               "evidence": evidence})
        emotion = d.get("emotion") if d.get("emotion") in EMOTIONS else "neutral"
        keywords = [str(k).strip() for k in d.get("keywords") or [] if str(k).strip() and str(k).strip() in source]
        return {"emotion": emotion, "complaints": complaints, "keywords": keywords[:10],
                "summary_ar": need_text(d, "summary_ar"), "summary_en": need_text(d, "summary_en")}
    return check


def analyze_call(text, llm=None, scorer=None):
    words = text.split()
    if len(words) < 3:
        raise AgentError("النص قصير جداً للتحليل / Transcript too short")
    try:
        _, scores, overall, _ = (scorer or qwen_analyze)(text)   # نفس محرك النبض الأصلي
    except Exception as e:
        raise AgentError(f"Qwen sentiment: {e}")
    parts = []
    for i in range(0, len(words), CHUNK):
        chunk = " ".join(words[i:i + CHUNK])
        parts.append(ask_json(
            "أنت محلل مكالمات خدمة العملاء (لهجة حجازية). حلل النص التالي فقط ولا تخترع شي.\n"
            f"النص:\n<<<{chunk}>>>\n"
            f"emotion واحدة من: {list(EMOTIONS)}\ncategory واحدة من: {list(CATEGORIES)}\n"
            "evidence = عبارة منسوخة حرفياً من النص. لو ما فيه شكوى خل complaints فاضية.\n"
            "keywords = كلمات أو عبارات مهمة أو متكررة منسوخة من النص.\n"
            'أرجع JSON فقط: {"emotion":"","complaints":[{"category":"","title_ar":"","title_en":"","evidence":""}],'
            '"keywords":[],"summary_ar":"","summary_en":""}', _validate(chunk), llm))
    worst = max(range(len(parts)), key=lambda i: len(parts[i]["complaints"]))
    return {
        "score": round(overall, 1), "sentiment": sentiment_of(overall), "negative_experience": overall >= 70,
        "emotion": parts[worst]["emotion"],
        "complaints": [c for p in parts for c in p["complaints"]],
        "keywords": list(dict.fromkeys(k for p in parts for k in p["keywords"]))[:10],
        "summary_ar": " ".join(p["summary_ar"] for p in parts),
        "summary_en": " ".join(p["summary_en"] for p in parts),
        "words": words, "scores": scores,
    }
