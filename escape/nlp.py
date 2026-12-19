"""大型語言模型（Gemini）相關功能：
1. parse_request：把自然語言需求整理成結構化條件（JSON）
2. write_itinerary_notes：依「資料庫中真的有的資訊」寫推薦原因

沒有設定 GEMINI_API_KEY、或 API 呼叫失敗時，自動改用規則式備援，
確保 Demo 不會因為網路或額度問題中斷。
"""
from __future__ import annotations

import json
import os
import re

from .data import ALL_CATEGORIES

DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
FALLBACK_MODELS = ["gemini-3.5-flash", "gemini-2.5-flash"]

_client = None
last_model_used = "規則式備援（未使用 LLM）"


def llm_available() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))


def _get_client():
    global _client
    if _client is None:
        from google import genai
        from google.genai import types

        _client = genai.Client(http_options=types.HttpOptions(timeout=25_000))
    return _client


def _call_gemini_json(prompt: str) -> dict:
    """呼叫 Gemini 並要求回傳 JSON。依序嘗試可用的模型。"""
    global last_model_used
    from google.genai import types

    client = _get_client()
    errors = []
    for model in [DEFAULT_MODEL, *[m for m in FALLBACK_MODELS if m != DEFAULT_MODEL]]:
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.4,
                ),
            )
            last_model_used = model
            return json.loads(resp.text)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{model}: {e}")
    raise RuntimeError("; ".join(errors))


# ---------------------------------------------------------------------------
# 1. 需求解析
# ---------------------------------------------------------------------------
PARSE_PROMPT = """你是行程規劃系統的「需求解析器」。請把使用者的中文描述整理成 JSON，只輸出 JSON。

可用的活動類型（只能從這些選）：{categories}

輸出格式：
{{
  "likes": [想做的活動類型，依重要程度排序],
  "dislikes": [不想去或不想做的活動類型],
  "avoid_crowds": true 或 false（是否想避開人潮、熱門景點）,
  "prefer_indoor": true 或 false（是否偏好室內，例如提到下雨、太熱）,
  "mood": "用 10 個字以內描述使用者今天的心情或氛圍",
  "notes": "其他無法對應到類型的需求，沒有就空字串"
}}

對應規則範例：
- 「走走、逛逛、散心」→ 散步；「蛋糕、冰、甜的」→ 甜點；「咖啡、喝茶」→ 下午茶
- 「看海、海邊、沙灘」→ 海邊；「河邊、湖邊」→ 水岸；「爬山」→ 步道、山景；「吃東西」→ 小吃
- 「不要人擠人、避開熱門、人少一點」→ avoid_crowds = true

使用者描述：「{text}」
"""

KEYWORDS: dict[str, list[str]] = {
    "散步": ["散步", "走走", "逛逛", "散心", "閒晃", "漫步"],
    "甜點": ["甜點", "蛋糕", "冰", "甜的", "鬆餅", "甜食", "布丁"],
    "下午茶": ["咖啡", "下午茶", "喝茶", "茶", "cafe", "咖啡廳"],
    "小吃": ["小吃", "吃東西", "美食", "吃飯", "宵夜"],
    "海邊": ["海", "沙灘", "海岸", "吹海風"],
    "水岸": ["河", "湖", "水邊", "溪"],
    "山景": ["山", "看山", "山景"],
    "步道": ["爬山", "步道", "健行", "登山"],
    "自然": ["自然", "大自然", "綠", "森林", "賞花", "花田", "草原"],
    "夜景": ["夜景", "夕陽", "看燈"],
    "老街": ["老街"],
    "歷史": ["歷史", "古蹟", "老房子", "博物館"],
    "文青": ["文青", "展覽", "藝術", "文創", "選物"],
    "拍照": ["拍照", "網美", "打卡", "攝影"],
    "室內": ["室內", "下雨", "雨天", "冷氣", "太熱"],
    "溫泉": ["溫泉", "泡湯"],
}
CROWD_WORDS = ["避開", "人少", "不要人多", "人潮", "熱門", "擠", "安靜", "清幽", "冷門", "小眾"]
NEG_PATTERN = re.compile(r"(?:不想|不要|不去|避開|討厭|不喜歡|別)([^，。,.!！？\s]{1,8})")


def parse_request_rules(text: str) -> dict:
    text = text or ""
    neg_spans = [m.group(1) for m in NEG_PATTERN.finditer(text)]
    neg_text = " ".join(neg_spans)
    likes, dislikes = [], []
    for cat, words in KEYWORDS.items():
        if any(w in neg_text for w in words):
            dislikes.append(cat)
        elif any(w in text for w in words):
            likes.append(cat)
    if "室內" in likes:
        prefer_indoor = True
    else:
        prefer_indoor = False
    avoid = any(w in text for w in CROWD_WORDS)
    # 「避開熱門」裡的「熱門」不是活動類型，不需要放進 dislikes
    return {
        "likes": likes,
        "dislikes": [d for d in dislikes if d not in likes],
        "avoid_crowds": avoid,
        "prefer_indoor": prefer_indoor,
        "mood": "輕鬆出走" if not likes else "想" + "、".join(likes[:2]),
        "notes": "",
    }


def _clean(parsed: dict) -> dict:
    def only_valid(xs):
        return [x for x in (xs or []) if x in ALL_CATEGORIES]

    return {
        "likes": only_valid(parsed.get("likes")),
        "dislikes": only_valid(parsed.get("dislikes")),
        "avoid_crowds": bool(parsed.get("avoid_crowds", False)),
        "prefer_indoor": bool(parsed.get("prefer_indoor", False)),
        "mood": str(parsed.get("mood", ""))[:20],
        "notes": str(parsed.get("notes", ""))[:80],
    }


def parse_request(text: str) -> tuple[dict, str]:
    """回傳 (條件, 來源說明)。"""
    if llm_available() and text.strip():
        try:
            raw = _call_gemini_json(PARSE_PROMPT.format(categories="、".join(ALL_CATEGORIES), text=text))
            return _clean(raw), f"Gemini（{last_model_used}）"
        except Exception as e:  # noqa: BLE001
            return _clean(parse_request_rules(text)), f"規則式備援（LLM 呼叫失敗：{str(e)[:60]}）"
    return _clean(parse_request_rules(text)), "規則式備援（未設定 GEMINI_API_KEY）"


# ---------------------------------------------------------------------------
# 2. 推薦原因
# ---------------------------------------------------------------------------
NOTES_PROMPT = """你是「週末小逃跑」的行程小編。系統已經從資料庫選好地點和順序，請你只根據下方提供的資料寫說明，
不要編造資料中沒有的店名、價格或營業時間。語氣親切、精簡，使用繁體中文。

使用者條件：{conditions}
行程（依順序）：
{stops}

請輸出 JSON：
{{
  "title": "這趟行程的標題，12 字以內",
  "summary": "一句話總結這趟行程為什麼適合使用者，40 字以內",
  "reasons": {{"地點 id": "推薦原因，35 字以內，要提到它符合使用者的哪個條件"}},
  "tip": "一個實用小提醒（例如停車、天氣、時間），30 字以內"
}}
"""


def write_notes_rules(conditions: dict, stops: list[dict]) -> dict:
    reasons = {}
    likes = set(conditions.get("likes", []))
    for s in stops:
        matched = [c for c in s["categories"] if c in likes]
        parts = []
        if matched:
            parts.append("符合你想要的" + "、".join(matched))
        if conditions.get("avoid_crowds") and s["popularity"] <= 2:
            parts.append("人潮較少")
        if not parts:
            parts.append("順路且在預算內")
        reasons[s["id"]] = "，".join(parts) + "。" + s["highlight"]
    first = stops[0]["name"] if stops else ""
    tip = "熱門時段停車不易，建議提早出發。"
    if stops and stops[-1]["best_time"] == "傍晚" and stops[-1].get("arrive", "00:00") >= "16:00":
        tip = "最後一站安排在傍晚，記得留意日落時間。"
    elif any(s["indoor"] for s in stops):
        tip = "行程中有室內地點，天氣不好也能照常出發。"
    return {
        "title": (conditions.get("mood") or "週末小逃跑")[:12],
        "summary": f"第一站從{first}開始，把你想要的活動排成順路、不超預算的半日行程。",
        "reasons": reasons,
        "tip": tip,
    }


def write_itinerary_notes(conditions: dict, stops: list[dict]) -> tuple[dict, str]:
    if llm_available() and stops:
        stop_lines = "\n".join(
            f"- id={s['id']}｜{s['name']}（{s['district']}）｜類型：{'、'.join(s['categories'])}"
            f"｜人潮指數 {s['popularity']}/5｜預估花費 NT${s['cost']}｜特色：{s['highlight']}｜停車：{s['parking']}"
            for s in stops
        )
        try:
            raw = _call_gemini_json(
                NOTES_PROMPT.format(conditions=json.dumps(conditions, ensure_ascii=False), stops=stop_lines)
            )
            fallback = write_notes_rules(conditions, stops)
            reasons = raw.get("reasons") or {}
            merged = {s["id"]: str(reasons.get(s["id"]) or fallback["reasons"][s["id"]]) for s in stops}
            return {
                "title": str(raw.get("title") or fallback["title"])[:20],
                "summary": str(raw.get("summary") or fallback["summary"]),
                "reasons": merged,
                "tip": str(raw.get("tip") or fallback["tip"]),
            }, f"Gemini（{last_model_used}）"
        except Exception as e:  # noqa: BLE001
            return write_notes_rules(conditions, stops), f"規則式備援（LLM 呼叫失敗：{str(e)[:60]}）"
    return write_notes_rules(conditions, stops), "規則式備援"
