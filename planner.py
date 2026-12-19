"""篩選地點、評分、排出順路的半日行程。"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import pandas as pd

from .data import START_AREAS, load_places, place_map_url, route_map_url, travel, trip_cost


@dataclass
class Request:
    start_area: str = "台北車站／中正"
    hours: float = 4
    budget: int = 800
    transport: str = "開車"
    start_time: str = "14:00"
    likes: list[str] = field(default_factory=list)
    dislikes: list[str] = field(default_factory=list)
    avoid_crowds: bool = False
    prefer_indoor: bool = False
    conflicts: list[str] = field(default_factory=list)


@dataclass
class Plan:
    stops: list[dict]
    total_cost: int
    cost_breakdown: dict[str, int]
    end_time: str
    return_min: int
    route_url: str
    filtered_out: dict[str, int]
    candidates: int
    message: str = ""


def _to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _to_hhmm(minutes: int) -> str:
    minutes %= 24 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def filter_places(df: pd.DataFrame, req: Request, exclude_ids: set[str]) -> tuple[pd.DataFrame, dict[str, int]]:
    """硬性條件篩選，並統計每個條件刷掉幾個地點（展示用）。"""
    reasons = {"不想去的類型": 0, "單點超出預算": 0, "距離太遠": 0, "已跳過": 0}
    origin = START_AREAS[req.start_area]
    total_min = int(req.hours * 60)
    keep = []
    for _, row in df.iterrows():
        if row["id"] in exclude_ids:
            reasons["已跳過"] += 1
            continue
        if set(row["categories"]) & set(req.dislikes):
            reasons["不想去的類型"] += 1
            continue
        if row["cost"] > req.budget * 0.7:
            reasons["單點超出預算"] += 1
            continue
        one_way, _ = travel(origin, (row["lat"], row["lng"]), req.transport)
        # 去程 + 停留 + 回程 不能超過可用時間
        if one_way * 2 + row["stay_min"] > total_min:
            reasons["距離太遠"] += 1
            continue
        keep.append(row)
    return pd.DataFrame(keep), reasons


def jitter(seed: int, pid: str) -> float:
    """0～1.2 之間的固定「隨機」值（FNV-1a 雜湊），讓「換一組」有變化，且網頁版能算出一樣的結果。"""
    h = 2166136261
    for ch in f"{seed}-{pid}".encode():
        h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
    return (h % 1000) / 1000 * 1.2


def score_place(row, req: Request, cat_w: dict, place_w: dict, seed: int = 0) -> float:
    cats = set(row["categories"])
    s = 0.0
    if req.avoid_crowds:
        s += (3 - row["popularity"]) * 1.2  # 人潮 1→+2.4，5→-2.4
    if req.prefer_indoor:
        s += 2.0 if row["indoor"] else -1.0
    s += sum(cat_w.get(c, 0) for c in cats)
    s += place_w.get(row["id"], 0)
    s += jitter(seed, row["id"])  # 讓「換一組」有變化
    return s


def build_itinerary(req: Request, df: pd.DataFrame | None = None, *, seed: int = 0,
                    exclude_ids: set[str] | None = None, cat_w=None, place_w=None,
                    max_stops: int = 3) -> Plan:
    df = load_places() if df is None else df
    exclude_ids = exclude_ids or set()
    cat_w = cat_w or {}
    place_w = place_w or {}
    origin = START_AREAS[req.start_area]
    total_min = int(req.hours * 60)
    start = _to_min(req.start_time)

    cand, filtered_out = filter_places(df, req, exclude_ids)
    if cand.empty:
        return Plan([], 0, {}, req.start_time, 0, "", filtered_out, 0,
                    "找不到符合條件的地點，試著放寬預算、時間或不想去的類型。")

    rows = [r.to_dict() for _, r in cand.iterrows()]
    base = {r["id"]: score_place(r, req, cat_w, place_w, seed) for r in rows}

    def evaluate(order: list[dict]):
        """依指定順序計算時間、花費與整體分數；不可行時回傳 None。"""
        pos, t = origin, 0
        fuel = parking = tickets = total_travel = 0
        stops, covered, val = [], set(), 0.0
        for r in order:
            go, km = travel(pos, (r["lat"], r["lng"]), req.transport)
            arrive = start + t + go
            park = r["parking_fee"] * max(1, round(r["stay_min"] / 60)) if req.transport == "開車" else 0
            v = base[r["id"]]
            if r["best_time"] == "傍晚":  # 停留期間要碰到 17:30 之後才看得到夕陽／夜景
                v += 1.5 if arrive + r["stay_min"] >= 17 * 60 + 30 else -1.0
            elif r["best_time"] == "上午":
                v += 0.8 if arrive < 12 * 60 else -0.8
            hits = set(r["categories"]) & set(req.likes)
            v += 3.0 * len(hits - covered) + 0.8 * len(hits & covered)  # 新滿足的喜好加比較多
            val += v
            covered |= set(r["categories"])
            stop = dict(r)
            stop.update(arrive=_to_hhmm(arrive), leave=_to_hhmm(arrive + r["stay_min"]), travel_min=go,
                        travel_km=round(km, 1), map_url=place_map_url(r["name"], r["district"]))
            stops.append(stop)
            t += go + r["stay_min"]
            total_travel += go
            fuel += trip_cost(km, req.transport)
            parking += park
            tickets += r["cost"]
            pos = (r["lat"], r["lng"])
        back, km = travel(pos, origin, req.transport)
        fuel += trip_cost(km, req.transport)
        t += back
        total_travel += back
        if t > total_min or tickets + fuel + parking > req.budget:
            return None
        val -= 15.0 * total_travel / total_min        # 交通時間占比越低越好
        val += 0 if len(stops) > 1 else -3            # 只有一站不夠完整
        info = {"fuel": fuel, "parking": parking, "tickets": tickets, "t": t, "back": back}
        return val, stops, info

    likes = set(req.likes)
    # 候選地點不多（最多約 40 個），取分數前 14 名，窮舉 1～3 站的所有組合與順序，選整體分數最高者
    top = sorted(rows, key=lambda r: -(base[r["id"]] + 3 * len(set(r["categories"]) & likes)))[:14]
    best_plan = None
    for k in range(1, max_stops + 1):
        for perm in itertools.permutations(top, k):
            res = evaluate(list(perm))
            if res and (best_plan is None or res[0] > best_plan[0]):
                best_plan = res
    stops, info = (best_plan[1], best_plan[2]) if best_plan else ([], {})
    label = {"開車": "油資", "機車": "油資", "大眾運輸": "車資"}[req.transport]
    breakdown = {"門票／餐飲": info["tickets"], label: info["fuel"]}
    if req.transport == "開車":
        breakdown["停車費"] = info["parking"]
    origin_str = f"{origin[0]},{origin[1]}"
    return Plan(
        stops=stops,
        total_cost=sum(breakdown.values()),
        cost_breakdown=breakdown,
        end_time=_to_hhmm(start + info["t"]),
        return_min=info["back"],
        route_url=route_map_url(origin_str, stops, req.transport),
        filtered_out=filtered_out,
        candidates=len(rows),
    )
