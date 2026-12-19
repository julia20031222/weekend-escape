"""產生單一檔案的網頁版 App：docs/app.html

地點資料（data/places.csv）、提示詞、關鍵字都直接從 Python 版讀取，
所以修改資料或提示詞後，重新執行這個檔案即可更新網頁版：

    python scripts/build_web_app.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from escape import nlp  # noqa: E402
from escape.data import ALL_CATEGORIES, CATEGORY_EMOJI, START_AREAS, load_places  # noqa: E402
from escape.render import CARD_BG, DEFAULT_BG  # noqa: E402

EXAMPLES = [
    ("🍰 散步＋甜點", "台北車站／中正", "14:00", 4, 800, "開車", "星期六下午想散步和吃甜點，避開熱門景點。", []),
    ("🌇 夕陽夜景", "內湖／松山", "15:30", 5, 1000, "開車", "想看夕陽和夜景，順便吃點小吃，不要爬太多樓梯。", ["步道"]),
    ("☔ 雨天室內", "板橋／新莊", "13:00", 3, 500, "大眾運輸", "今天下雨，想找室內的地方逛逛，看看展覽。", []),
    ("🌊 海邊咖啡", "士林／北投", "09:00", 6, 1500, "開車", "想去海邊吹風拍照，再找一間咖啡廳坐坐，人少一點。", ["老街"]),
    ("💸 小預算河邊", "新店／中永和", "14:00", 2, 300, "機車", "預算不多，只想去河邊走走放空。", []),
]


def main():
    df = load_places()
    places = []
    for r in df.to_dict("records"):
        r["indoor"] = bool(r["indoor"])
        for k in ["cost", "stay_min", "popularity", "parking_fee"]:
            r[k] = int(r[k])
        r["lat"], r["lng"] = float(r["lat"]), float(r["lng"])
        places.append(r)
    data = {
        "PLACES": places,
        "START_AREAS": {k: list(v) for k, v in START_AREAS.items()},
        "ALL_CATEGORIES": ALL_CATEGORIES,
        "CATEGORY_EMOJI": CATEGORY_EMOJI,
        "CARD_BG": {**CARD_BG, "_default": DEFAULT_BG},
        "KEYWORDS": nlp.KEYWORDS,
        "CROWD_WORDS": nlp.CROWD_WORDS,
        "PARSE_PROMPT": nlp.PARSE_PROMPT,
        "NOTES_PROMPT": nlp.NOTES_PROMPT,
        "GROQ_MODELS": list(dict.fromkeys(nlp.GROQ_MODELS)),
        "EXAMPLES": [
            dict(label=l, start=s, time=t, hours=h, budget=b, transport=tr, text=x, dislikes=d)
            for l, s, t, h, b, tr, x, d in EXAMPLES
        ],
    }
    tpl = (ROOT / "scripts" / "web_app_template.html").read_text(encoding="utf-8")
    js = "const DATA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";"
    out = tpl.replace("/*__DATA__*/", js)
    (ROOT / "docs" / "app.html").write_text(out, encoding="utf-8")
    print(f"已產生 docs/app.html（{len(places)} 個地點，{len(out) // 1024} KB）")


if __name__ == "__main__":
    main()
