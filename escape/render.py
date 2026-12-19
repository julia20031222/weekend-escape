"""把行程轉成介面上顯示的 HTML。"""
from __future__ import annotations

import html

from .data import CATEGORY_EMOJI

CARD_BG = {
    "海邊": "linear-gradient(135deg,#d6e8f3,#b3d3e8)",
    "水岸": "linear-gradient(135deg,#dcebf1,#bcd8e4)",
    "山景": "linear-gradient(135deg,#e2ecd9,#c6dbb7)",
    "步道": "linear-gradient(135deg,#e2ecd9,#c6dbb7)",
    "自然": "linear-gradient(135deg,#e6efdc,#cfe2c0)",
    "甜點": "linear-gradient(135deg,#f8e6dc,#f0cfc0)",
    "下午茶": "linear-gradient(135deg,#f3e8da,#e6d3bb)",
    "小吃": "linear-gradient(135deg,#f7ead6,#eed6b3)",
    "夜景": "linear-gradient(135deg,#e1e0f0,#c8c6e4)",
    "老街": "linear-gradient(135deg,#f5e3d3,#e9c9ad)",
}
DEFAULT_BG = "linear-gradient(135deg,#ebeee5,#d8e0cf)"


def _e(x) -> str:
    return html.escape(str(x))


def crowd_dots(n: int) -> str:
    return "".join("●" if i < n else "○" for i in range(5))


def empty_html() -> str:
    return """
<div class="we-empty">
  <div class="we-empty-icon">🗺️</div>
  <div>在左邊輸入條件，按下「生成行程」</div>
  <div class="we-muted">系統會從台北、新北的地點資料庫挑出最順路的半日行程</div>
</div>"""


def plan_warnings(plan, req, crowded) -> list[str]:
    """結果不完全符合條件時，誠實提醒使用者。"""
    warns = []
    conflicts = getattr(req, "conflicts", [])
    if conflicts:
        warns.append(f"「{'、'.join(conflicts)}」同時出現在需求描述和不想去的類型，已依「不想去」排除。")
    if req.avoid_crowds and crowded:
        names = "、".join(s["name"] for s in crowded)
        warns.append(f"符合條件的地點不多，{names}的人潮較多，沒辦法完全避開人潮。")
    cut = plan.filtered_out.get("不想去的類型", 0)
    if cut >= 20:
        warns.append(f"「不想去的類型」排除了 {cut} 個地點，只剩 {plan.candidates} 個候選。少勾幾個類型，可以得到更好的行程。")
    return warns


def plan_html(plan, notes: dict, req, transport: str) -> str:
    if not plan.stops:
        return f'<div class="we-empty"><div class="we-empty-icon">🤔</div><div>{_e(plan.message)}</div></div>'

    parts = [
        f'<div class="we-head"><span class="we-head-icon">📅</span>'
        f'<div><div class="we-title">{_e(notes.get("title") or "推薦行程")}</div>'
        f'<div class="we-sub">{_e(notes.get("summary", ""))}</div></div></div>'
    ]
    mode_icon = {"開車": "🚗", "機車": "🛵", "大眾運輸": "🚇"}.get(transport, "🚗")
    likes = set(req.likes)
    for i, s in enumerate(plan.stops):
        lead = "出發" if i == 0 else "移動"
        parts.append(
            f'<div class="we-leg">{mode_icon} {lead}約 {s["travel_min"]} 分鐘（{s["travel_km"]} km）</div>'
        )
        main_cat = next((c for c in s["categories"] if c in likes), s["categories"][0])
        emojis = "".join(CATEGORY_EMOJI.get(c, "") for c in s["categories"][:3])
        tags = "".join(
            f'<span class="we-tag{" we-tag-hit" if c in likes else ""}">{_e(c)}</span>' for c in s["categories"]
        )
        parking = (
            f'<div class="we-park">🅿️ {_e(s["parking"])}（預估 NT${s["parking_fee"]}/小時）</div>'
            if transport == "開車" else ""
        )
        cost = "免費" if s["cost"] == 0 else f"約 NT${s['cost']}"
        parts.append(f"""
<div class="we-card">
  <div class="we-time">{_e(s["arrive"])}</div>
  <div class="we-body">
    <div class="we-name">{_e(s["name"])} <span class="we-stay">｜{s["stay_min"]} 分鐘</span></div>
    <div class="we-meta">{_e(s["city"])}{_e(s["district"])} · {cost} · 人潮 <span class="we-dots">{crowd_dots(s["popularity"])}</span></div>
    <div class="we-reason">{_e(notes["reasons"].get(s["id"], s["highlight"]))}</div>
    <div class="we-tags">{tags}</div>
    {parking}
    <a class="we-link" href="{_e(s["map_url"])}" target="_blank" rel="noopener">📍 在地圖上查看</a>
  </div>
  <div class="we-art" style="background:{CARD_BG.get(main_cat, DEFAULT_BG)}">{emojis}</div>
</div>""")
    parts.append(
        f'<div class="we-leg">{mode_icon} 回程約 {plan.return_min} 分鐘，預計 {plan.end_time} 回到出發地</div>'
    )

    hit = [c for c in req.likes if any(c in s["categories"] for s in plan.stops)]
    pref_bits = hit[:]
    crowded = [s for s in plan.stops if s["popularity"] >= 4]
    if req.avoid_crowds and not crowded:
        pref_bits.append("避開人潮")
    if req.prefer_indoor:
        pref_bits.append("室內優先")
    pref = "、".join(pref_bits) or "依距離與時間安排"
    cost_bits = " ＋ ".join(f"{k} {v}" for k, v in plan.cost_breakdown.items())
    over = plan.total_cost > req.budget
    for w in plan_warnings(plan, req, crowded):
        parts.append(f'<div class="we-strip we-warn">⚠️ {_e(w)}</div>')
    parts.append(f"""
<div class="we-strip">🍃 符合偏好：{_e(pref)}</div>
<div class="we-strip we-strip-cost{' we-over' if over else ''}">💰 預估每人花費 NT${plan.total_cost}（{_e(cost_bits)}）／預算 NT${req.budget}</div>
<div class="we-strip we-strip-tip">💡 {_e(notes.get("tip", ""))}</div>
""")
    return "\n".join(parts)


CSS = """
:root { --we-green:#2f6f62; --we-green-2:#e3ece2; --we-cream:#f7f4ee; --we-ink:#24332f; }
.gradio-container { background: var(--we-cream) !important; max-width: 1240px !important; }
#we-header { display:flex; align-items:center; gap:18px; padding:6px 4px 2px; }
#we-header .logo { font-size:46px; line-height:1; }
#we-header h1 { margin:0; font-size:34px; color:var(--we-ink); letter-spacing:2px; }
#we-header p { margin:2px 0 0; color:#5c6b66; font-size:16px; }
#we-header .badge { margin-left:auto; background:var(--we-green-2); color:var(--we-green); padding:6px 14px; border-radius:999px; font-size:13px; }
.we-panel { background:#fffdf9 !important; border-radius:18px !important; border:1px solid #ece6db !important; box-shadow:0 2px 10px rgba(60,50,30,.05); padding:14px !important; }
#we-go { background:var(--we-green) !important; color:#fff !important; font-size:18px !important; border-radius:12px !important; min-height:52px; }
.we-head { display:flex; gap:12px; align-items:center; background:var(--we-green-2); border-radius:14px; padding:12px 16px; margin-bottom:6px; }
.we-head-icon { font-size:28px; }
.we-title { font-size:21px; font-weight:700; color:var(--we-green); }
.we-sub { font-size:14px; color:#4d5d58; margin-top:2px; }
.we-leg { font-size:13px; color:#7a857f; padding:6px 0 6px 24px; border-left:2px dashed #cfd8cb; margin-left:46px; }
.we-card { display:flex; gap:14px; align-items:stretch; background:#fff; border:1px solid #e6e1d6; border-radius:14px; padding:12px; }
.we-time { align-self:center; background:var(--we-green-2); color:var(--we-ink); font-weight:700; font-size:19px; border-radius:10px; padding:10px 12px; min-width:74px; text-align:center; }
.we-body { flex:1; min-width:0; }
.we-name { font-size:18px; font-weight:700; color:var(--we-ink); }
.we-stay { font-weight:500; color:#5c6b66; font-size:15px; }
.we-meta { font-size:13px; color:#6c7772; margin:2px 0 6px; }
.we-dots { color:#c77d4f; letter-spacing:1px; }
.we-reason { font-size:14px; color:#33413d; line-height:1.55; }
.we-tags { margin-top:6px; display:flex; flex-wrap:wrap; gap:4px; }
.we-tag { font-size:12px; padding:2px 8px; border-radius:999px; background:#f1eee7; color:#6b6458; }
.we-tag-hit { background:#d7e8d8; color:var(--we-green); font-weight:600; }
.we-park { font-size:12px; color:#6c7772; margin-top:6px; }
.we-link { display:inline-block; margin-top:6px; font-size:13px; color:var(--we-green) !important; text-decoration:none; font-weight:600; }
.we-art { width:120px; flex-shrink:0; border-radius:10px; display:flex; align-items:center; justify-content:center; font-size:34px; }
.we-strip { background:var(--we-green-2); border-radius:10px; padding:9px 14px; margin-top:8px; font-size:14px; color:var(--we-ink); }
.we-warn { background:#fdf0d8; color:#7a5214; }
.we-strip-cost { background:#f4efe4; }
.we-strip-tip { background:#fbf6e9; }
.we-over { background:#f9e1dc; }
.we-empty { text-align:center; padding:70px 20px; color:#4d5d58; font-size:16px; }
.we-empty-icon { font-size:48px; margin-bottom:8px; }
.we-muted { color:#8b948f; font-size:13px; margin-top:4px; }
button[role="tab"] { color:#5c6b66 !important; font-weight:600 !important; background:transparent !important; }
button[role="tab"]:hover { color:var(--we-green) !important; background:var(--we-green-2) !important; }
button[role="tab"][aria-selected="true"] { color:var(--we-green) !important; }
@media (max-width: 700px) {
  .we-art { display:none; }
  .we-leg { margin-left:20px; }
  #we-header { flex-wrap:wrap; gap:10px; }
  #we-header .logo { font-size:34px; }
  #we-header h1 { font-size:28px; white-space:nowrap; }
  #we-header p { font-size:14px; }
  #we-header .badge { margin-left:0; font-size:12px; padding:4px 12px; }
  .we-card { flex-direction:column; gap:6px; padding:12px 14px; }
  .we-time { align-self:flex-start; font-size:16px; padding:4px 12px; min-width:0; }
}
"""
