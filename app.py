"""週末小逃跑 - AI 個人化自駕行程規劃器（Gradio 介面）"""
from __future__ import annotations

import json

import gradio as gr
import pandas as pd

from escape import feedback, nlp
from escape.data import ALL_CATEGORIES, START_AREAS, TRANSPORTS, load_places
from escape.planner import Request, build_itinerary
from escape.render import CSS, empty_html, plan_html

PLACES = load_places()
HOURS = ["2 小時", "3 小時", "4 小時", "5 小時", "6 小時"]
BUDGETS = ["NT$300", "NT$500", "NT$800", "NT$1000", "NT$1500", "NT$2000"]
START_TIMES = [f"{h:02d}:{m:02d}" for h in range(8, 19) for m in (0, 30)]

HEADER = """
<div id="we-header">
  <div class="logo">⛰️🚗</div>
  <div><h1>週末小逃跑</h1><p>AI 個人化自駕行程規劃器｜台北・新北半日行程</p></div>
  <div class="badge">{mode}</div>
</div>
"""

EXAMPLES = [
    ["台北車站／中正", "14:00", "4 小時", "NT$800", "開車", "星期六下午想散步和吃甜點，避開熱門景點。", []],
    ["內湖／松山", "15:30", "5 小時", "NT$1000", "開車", "想看夕陽和夜景，順便吃點小吃，不要爬太多樓梯。", ["步道"]],
    ["板橋／新莊", "13:00", "3 小時", "NT$500", "大眾運輸", "今天下雨，想找室內的地方逛逛，看看展覽。", []],
    ["士林／北投", "09:00", "6 小時", "NT$1500", "開車", "想去海邊吹風拍照，再找一間咖啡廳坐坐，人少一點。", ["老街"]],
    ["新店／中永和", "14:00", "2 小時", "NT$300", "機車", "預算不多，只想去河邊走走放空。", []],
]


def _parse_inputs(start, start_time, hours, budget, transport, text, dislikes):
    cond, source = nlp.parse_request(text or "")
    merged_dislikes = sorted(set(cond["dislikes"]) | set(dislikes or []))
    likes = [c for c in cond["likes"] if c not in merged_dislikes]
    conflicts = [c for c in cond["likes"] if c in merged_dislikes]
    req = Request(conflicts=conflicts, 
        start_area=start, hours=float(hours.split()[0]), budget=int(budget.replace("NT$", "")),
        transport=transport, start_time=start_time, likes=likes, dislikes=merged_dislikes,
        avoid_crowds=cond["avoid_crowds"], prefer_indoor=cond["prefer_indoor"],
    )
    cond = {**cond, "likes": likes, "dislikes": merged_dislikes}
    return req, cond, source


def _plan_and_render(req: Request, cond: dict, parse_source: str, st: dict):
    cat_w, place_w = feedback.preference_weights()
    for pid in st.get("recent", []):  # 換一組：降低剛剛推薦過的地點
        place_w[pid] = place_w.get(pid, 0) - 4
    plan = build_itinerary(req, PLACES, seed=st.get("seed", 0), exclude_ids=set(st.get("skipped", [])),
                           cat_w=cat_w, place_w=place_w)
    notes, notes_source = nlp.write_itinerary_notes(cond, plan.stops, req.transport)
    st.update(req=req.__dict__, cond=cond, stops=plan.stops,
              recent=list(dict.fromkeys(st.get("recent", []) + [s["id"] for s in plan.stops]))[-9:])

    analysis = {
        "1. 表單條件": {"出發區域": req.start_area, "出發時間": req.start_time, "可用時間(小時)": req.hours,
                      "預算": req.budget, "交通方式": req.transport},
        "2. AI 從文字解析出的條件": cond,
        "3. 資料篩選": {"資料庫地點數": len(PLACES), "被刷掉的原因": plan.filtered_out,
                     "通過篩選的候選地點": plan.candidates},
        "4. 你的回饋造成的類型加權": {k: round(v, 2) for k, v in cat_w.items() if v},
        "5. 排出的行程": [f'{s["arrive"]} {s["name"]}' for s in plan.stops],
    }
    info_md = (
        f"**需求解析：** {parse_source}　**推薦說明：** {notes_source}\n\n"
        f"AI 只負責「理解需求」和「寫推薦原因」，地點一律來自資料庫，避免模型編造不存在的景點。"
    )
    skip_choices = [(f'{s["name"]}', s["id"]) for s in plan.stops]
    return (
        plan_html(plan, notes, req, req.transport),
        json.dumps(analysis, ensure_ascii=False, indent=2),
        info_md,
        gr.update(link=plan.route_url or None, interactive=bool(plan.stops)),
        gr.update(choices=skip_choices, value=skip_choices[0][1] if skip_choices else None),
        st,
    )


def generate(start, start_time, hours, budget, transport, text, dislikes, st):
    st = {"seed": 0, "skipped": [], "recent": []}
    req, cond, source = _parse_inputs(start, start_time, hours, budget, transport, text, dislikes)
    st["parse_source"] = source
    return _plan_and_render(req, cond, source, st)


def _restore(st):
    if not st or not st.get("req"):
        raise gr.Error("請先按「生成行程」")
    return Request(**st["req"]), st["cond"]


def reroll(st):
    req, cond = _restore(st)
    st["seed"] = st.get("seed", 0) + 1
    return _plan_and_render(req, cond, st.get("parse_source", ""), st)


def like(st):
    if not st or not st.get("stops"):
        raise gr.Error("目前沒有行程可以按喜歡")
    feedback.record(st["stops"], "like")
    gr.Info("已記錄！之後會多推薦類似的地點 👍")
    return history_df(), weights_md()


def skip(place_id, st):
    req, cond = _restore(st)
    target = [s for s in st["stops"] if s["id"] == place_id]
    if not target:
        raise gr.Error("請先選擇要跳過的地點")
    feedback.record(target, "skip")
    st["skipped"] = st.get("skipped", []) + [place_id]
    gr.Info(f"已跳過「{target[0]['name']}」，重新安排行程")
    return _plan_and_render(req, cond, st.get("parse_source", ""), st) + (history_df(), weights_md())


def history_df():
    rows = feedback.history(30)
    return pd.DataFrame(
        [(t, n, "👍 喜歡" if a == "like" else "⏭️ 跳過") for t, n, a in rows],
        columns=["時間", "地點", "回饋"],
    )


def weights_md():
    cat_w, _ = feedback.preference_weights()
    if not cat_w:
        return "還沒有回饋紀錄。按「喜歡」或「跳過」後，這裡會顯示系統學到的偏好。"
    ranked = sorted(cat_w.items(), key=lambda x: -x[1])
    return "**系統學到的類型偏好：** " + "　".join(f"{c} {'+' if w > 0 else ''}{w:.1f}" for c, w in ranked if w)


def clear_history():
    feedback.clear()
    gr.Info("已清除回饋紀錄")
    return history_df(), weights_md()


mode = f"{nlp.provider()} 已連線" if nlp.llm_available() else "示範模式（規則式備援）"

with gr.Blocks(title="週末小逃跑 - AI 自駕行程規劃器") as demo:
    st = gr.State({})
    gr.HTML(HEADER.format(mode=mode))
    with gr.Row(equal_height=False):
        with gr.Column(scale=4, elem_classes="we-panel"):
            start = gr.Dropdown(list(START_AREAS), value="台北車站／中正", label="出發區域")
            with gr.Row():
                start_time = gr.Dropdown(START_TIMES, value="14:00", label="出發時間")
                hours = gr.Dropdown(HOURS, value="4 小時", label="可用時間")
            with gr.Row():
                budget = gr.Dropdown(BUDGETS, value="NT$800", label="預算上限（每人）")
                transport = gr.Dropdown(TRANSPORTS, value="開車", label="交通方式")
            text = gr.Textbox(label="需求描述", lines=3,
                              value="星期六下午想散步和吃甜點，避開熱門景點。",
                              placeholder="例如：想看海、吃甜點，不要人擠人")
            dislikes = gr.CheckboxGroup(ALL_CATEGORIES, label="不想去的地點類型（可不選）")
            go = gr.Button("✨ 生成行程", elem_id="we-go")
            gr.Examples(EXAMPLES, [start, start_time, hours, budget, transport, text, dislikes],
                        label="試試不同情境（點一下自動帶入）",
                        example_labels=["🍰 散步＋甜點", "🌇 夕陽夜景", "☔ 雨天室內", "🌊 海邊咖啡", "💸 小預算河邊"])
        with gr.Column(scale=6, elem_classes="we-panel"):
            with gr.Tabs():
                with gr.Tab("推薦行程"):
                    out_html = gr.HTML(empty_html())
                    with gr.Row():
                        map_btn = gr.Button("📍 開啟地圖路線", link=None, interactive=False, variant="secondary")
                        like_btn = gr.Button("👍 喜歡")
                        reroll_btn = gr.Button("🔄 換一組")
                    with gr.Row():
                        skip_dd = gr.Dropdown([], label="不喜歡其中一站？", scale=3)
                        skip_btn = gr.Button("⏭️ 跳過這個地點", scale=1)
                with gr.Tab("AI 解析過程"):
                    info_md = gr.Markdown("生成行程後，這裡會顯示 AI 如何理解你的需求、系統如何篩選地點。")
                    analysis = gr.Code(language="json", label="解析與篩選紀錄")
                with gr.Tab("偏好紀錄"):
                    w_md = gr.Markdown(weights_md())
                    hist = gr.Dataframe(history_df(), interactive=False)
                    clear_btn = gr.Button("清除回饋紀錄", size="sm")

    outs = [out_html, analysis, info_md, map_btn, skip_dd, st]
    inputs = [start, start_time, hours, budget, transport, text, dislikes, st]
    # 手機上按下「生成行程」後，自動捲到結果
    scroll_js = "() => { if (window.innerWidth < 900) document.querySelector('.we-head, .we-empty')?.scrollIntoView({behavior: 'smooth', block: 'start'}); }"
    go.click(generate, inputs, outs).then(None, None, None, js=scroll_js)
    reroll_btn.click(reroll, [st], outs)
    like_btn.click(like, [st], [hist, w_md])
    skip_btn.click(skip, [skip_dd, st], outs + [hist, w_md])
    clear_btn.click(clear_history, None, [hist, w_md])

THEME = gr.themes.Soft(primary_hue="emerald", neutral_hue="stone",
                       font=[gr.themes.GoogleFont("Noto Sans TC"), "sans-serif"])

# 電腦或瀏覽器開深色模式時，Gradio 會自動切換深色配色，和本介面的米白底色衝突，所以固定使用淺色模式
FORCE_LIGHT_JS = """
() => {
  const url = new URL(window.location.href);
  if (url.searchParams.get("__theme") !== "light") {
    url.searchParams.set("__theme", "light");
    window.location.replace(url.href);
  }
}
"""


def launch(**kwargs):
    """啟動介面（本機、Colab、Hugging Face 都用這個）。"""
    return demo.launch(css=CSS, theme=THEME, js=FORCE_LIGHT_JS, **kwargs)


if __name__ == "__main__":
    launch()
