"""自動測試：確認不同輸入都能產生合理行程（GitHub Actions 每次 push 都會跑）。"""
import pytest

from escape import feedback
from escape.data import START_AREAS, TRANSPORTS, load_places
from escape.nlp import parse_request_rules
from escape.planner import Request, build_itinerary, _to_min

PLACES = load_places()


def test_data_is_complete():
    assert 20 <= len(PLACES) <= 60
    assert PLACES["id"].is_unique
    assert set(PLACES["city"]) == {"台北市", "新北市"}
    assert PLACES[["lat", "lng", "cost", "stay_min", "popularity"]].notna().all().all()


def test_parse_walk_and_dessert():
    c = parse_request_rules("星期六下午想散步和吃甜點，避開熱門景點。")
    assert "散步" in c["likes"] and "甜點" in c["likes"]
    assert c["avoid_crowds"] is True


def test_parse_dislike():
    c = parse_request_rules("想看海，不想去老街")
    assert "海邊" in c["likes"]
    assert "老街" in c["dislikes"]


def test_parse_rainy_day_prefers_indoor():
    assert parse_request_rules("今天下雨想逛展覽")["prefer_indoor"] is True


@pytest.mark.parametrize("area", list(START_AREAS))
@pytest.mark.parametrize("transport", TRANSPORTS)
@pytest.mark.parametrize("hours,budget", [(2, 300), (4, 800), (6, 1500)])
def test_plan_respects_time_and_budget(area, transport, hours, budget):
    req = Request(start_area=area, hours=hours, budget=budget, transport=transport, likes=["散步"])
    plan = build_itinerary(req, PLACES)
    assert plan.stops, f"{area} {transport} {hours}h 找不到行程"
    assert plan.total_cost <= budget
    used = _to_min(plan.end_time) - _to_min(req.start_time)
    assert used <= hours * 60
    assert len({s["id"] for s in plan.stops}) == len(plan.stops)


def test_dislikes_are_excluded():
    req = Request(likes=["小吃"], dislikes=["老街"], hours=5, budget=1500)
    plan = build_itinerary(req, PLACES)
    assert all("老街" not in s["categories"] for s in plan.stops)


def test_avoid_crowds_lowers_popularity():
    base = Request(likes=["散步", "甜點"], hours=4, budget=1000)
    quiet = Request(likes=["散步", "甜點"], hours=4, budget=1000, avoid_crowds=True)
    avg = lambda p: sum(s["popularity"] for s in p.stops) / len(p.stops)
    assert avg(build_itinerary(quiet, PLACES)) <= avg(build_itinerary(base, PLACES))


def test_likes_are_covered():
    plan = build_itinerary(Request(likes=["散步", "甜點"], hours=4, budget=800), PLACES)
    cats = {c for s in plan.stops for c in s["categories"]}
    assert {"散步", "甜點"} <= cats


def test_skip_and_feedback(tmp_path):
    db = tmp_path / "fb.db"
    req = Request(likes=["散步"], hours=4, budget=800)
    first = build_itinerary(req, PLACES)
    feedback.record(first.stops[:1], "skip", db_path=db)
    cat_w, place_w = feedback.preference_weights(db_path=db)
    assert place_w[first.stops[0]["id"]] < 0
    again = build_itinerary(req, PLACES, exclude_ids={first.stops[0]["id"]}, cat_w=cat_w, place_w=place_w)
    assert first.stops[0]["id"] not in {s["id"] for s in again.stops}


def test_like_increases_category_weight(tmp_path):
    db = tmp_path / "fb.db"
    stop = PLACES.iloc[0].to_dict()
    feedback.record([stop], "like", db_path=db)
    cat_w, _ = feedback.preference_weights(db_path=db)
    assert all(cat_w[c] > 0 for c in stop["categories"])


def test_impossible_request_gives_message():
    plan = build_itinerary(Request(hours=0.5, budget=0), PLACES)
    assert not plan.stops and plan.message


# ---- LLM 路徑（用假的模型回應測試，不需要真的 API 金鑰）----
from escape import nlp  # noqa: E402


def test_llm_output_is_cleaned(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setattr(nlp, "_call_llm_json", lambda prompt: {
        "likes": ["散步", "不存在的類型", "甜點"], "dislikes": ["老街"], "avoid_crowds": "yes", "mood": "放鬆"})
    cond, source = nlp.parse_request("想散步吃甜點")
    assert cond["likes"] == ["散步", "甜點"]  # 不合法的類型會被濾掉
    assert cond["avoid_crowds"] is True and "Groq" in source


def test_llm_failure_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake")

    def boom(prompt):
        raise RuntimeError("quota exceeded")

    monkeypatch.setattr(nlp, "_call_llm_json", boom)
    cond, source = nlp.parse_request("想去海邊")
    assert "海邊" in cond["likes"] and "備援" in source
    plan = build_itinerary(Request(likes=cond["likes"], hours=6, budget=1500), PLACES)
    notes, src = nlp.write_itinerary_notes(cond, plan.stops)
    assert set(notes["reasons"]) == {s["id"] for s in plan.stops} and "備援" in src


def test_llm_missing_reason_is_filled(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setattr(nlp, "_call_llm_json", lambda prompt: {"title": "河岸散步", "reasons": {}})
    plan = build_itinerary(Request(likes=["散步"]), PLACES)
    notes, _ = nlp.write_itinerary_notes({"likes": ["散步"]}, plan.stops)
    assert notes["title"] == "河岸散步"
    assert all(notes["reasons"][s["id"]] for s in plan.stops)


def test_provider_selection(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assert nlp.provider() is None
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    assert nlp.provider() == "Gemini"
    monkeypatch.setenv("GROQ_API_KEY", "y")
    assert nlp.provider() == "Groq"  # 兩個都有時優先用 Groq


# ---- 結果不完全符合條件時要提醒，不能宣稱「避開人潮」 ----
from escape.render import plan_html, plan_warnings  # noqa: E402


def test_crowd_claim_is_honest():
    req = Request(start_area="士林／北投", hours=4, budget=800, transport="大眾運輸", likes=["散步", "甜點"],
                  dislikes=["夜景", "山景", "步道", "歷史", "自然"], avoid_crowds=True, conflicts=["甜點"])
    plan = build_itinerary(req, PLACES)
    crowded = [s for s in plan.stops if s["popularity"] >= 4]
    warns = plan_warnings(plan, req, crowded)
    html = plan_html(plan, {"reasons": {}, "title": "", "summary": "", "tip": ""}, req, req.transport)
    assert any("不想去的類型」排除了" in w for w in warns)
    assert any("甜點" in w and "已依「不想去」排除" in w for w in warns)
    if crowded:
        assert "避開人潮" not in html.split("符合偏好")[1].split("</div>")[0]
        assert any("人潮較多" in w for w in warns)
