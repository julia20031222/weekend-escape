"""一次跑多組不同情境，列出產生的行程（展示「不同輸入 → 不同結果」）。

用法：python scripts/run_scenarios.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from escape.nlp import parse_request  # noqa: E402
from escape.planner import Request, build_itinerary  # noqa: E402

SCENARIOS = [
    ("台北車站／中正", "14:00", 4, 800, "開車", "星期六下午想散步和吃甜點，避開熱門景點。", []),
    ("內湖／松山", "15:30", 5, 1000, "開車", "想看夕陽和夜景，順便吃點小吃，不要爬太多樓梯。", ["步道"]),
    ("板橋／新莊", "13:00", 3, 500, "大眾運輸", "今天下雨，想找室內的地方逛逛，看看展覽。", []),
    ("士林／北投", "09:00", 6, 1500, "開車", "想去海邊吹風拍照，再找一間咖啡廳坐坐，人少一點。", ["老街"]),
    ("新店／中永和", "14:00", 2, 300, "機車", "預算不多，只想去河邊走走放空。", []),
    ("汐止", "10:00", 5, 1200, "開車", "想爬個小山、接近大自然，中午吃點東西。", []),
]


def main():
    print("| # | 條件 | AI 解析出的喜好 | 行程 | 花費 / 預算 | 回到出發地 |")
    print("|---|---|---|---|---|---|")
    for i, (area, t, h, b, tr, text, dis) in enumerate(SCENARIOS, 1):
        cond, source = parse_request(text)
        req = Request(area, h, b, tr, t, cond["likes"], sorted(set(cond["dislikes"]) | set(dis)),
                      cond["avoid_crowds"], cond["prefer_indoor"])
        plan = build_itinerary(req)
        route = " → ".join(f'{s["arrive"]} {s["name"]}' for s in plan.stops) or plan.message
        likes = "、".join(cond["likes"]) + ("（避開人潮）" if cond["avoid_crowds"] else "")
        print(f"| {i} | {area} {t} 出發・{h} 小時・{tr}・「{text}」 | {likes} | {route} | "
              f"NT${plan.total_cost} / NT${b} | {plan.end_time} |")
    print(f"\n需求解析來源：{source}")


if __name__ == "__main__":
    main()
