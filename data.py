"""地點資料與距離估算。"""
from __future__ import annotations

import math
from pathlib import Path
from urllib.parse import quote

import pandas as pd

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "places.csv"

# 出發區域的代表座標（概略）
START_AREAS: dict[str, tuple[float, float]] = {
    "台北車站／中正": (25.0478, 121.5170),
    "信義／大安": (25.0330, 121.5654),
    "內湖／松山": (25.0700, 121.5850),
    "士林／北投": (25.0950, 121.5200),
    "板橋／新莊": (25.0140, 121.4630),
    "新店／中永和": (24.9800, 121.5300),
    "三重／蘆洲": (25.0700, 121.4900),
    "汐止": (25.0650, 121.6500),
}

ALL_CATEGORIES = [
    "散步", "甜點", "下午茶", "小吃", "海邊", "水岸", "山景", "步道", "自然",
    "夜景", "老街", "歷史", "文青", "拍照", "室內", "溫泉",
]

TRANSPORTS = ["開車", "機車", "大眾運輸"]

CATEGORY_EMOJI = {
    "散步": "🚶", "甜點": "🍰", "下午茶": "☕", "小吃": "🥟", "海邊": "🏖️", "水岸": "🌊",
    "山景": "⛰️", "步道": "🥾", "自然": "🌿", "夜景": "🌃", "老街": "🏮",
    "歷史": "🏛️", "文青": "🎨", "拍照": "📷", "室內": "🏠", "溫泉": "♨️",
}


def load_places(path: Path | str = DATA_PATH) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["categories"] = df["categories"].str.split("|")
    df["indoor"] = df["indoor"].astype(bool)
    for col in ["cost", "stay_min", "popularity", "parking_fee"]:
        df[col] = df[col].astype(int)
    return df


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1 = map(math.radians, a)
    lat2, lng2 = map(math.radians, b)
    d = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(d))


def travel(a: tuple[float, float], b: tuple[float, float], transport: str) -> tuple[int, float]:
    """回傳 (預估分鐘數, 道路公里數)。以直線距離 × 1.4 估算道路距離。"""
    km = haversine_km(a, b) * 1.4
    if transport == "大眾運輸":
        speed, overhead = 24, 12
    elif transport == "機車":
        speed, overhead = 28 if km < 10 else 35, 3
    else:  # 開車：市區慢、郊區快，另加找停車位時間
        speed, overhead = 24 if km < 10 else 40, 8
    minutes = overhead + km / speed * 60
    return int(math.floor(minutes / 5.0 + 0.5) * 5) or 5, km


def trip_cost(km: float, transport: str) -> int:
    """單段交通花費估算（每人）。"""
    if transport == "開車":
        return int(km * 2.5)  # 油錢
    if transport == "機車":
        return int(km * 1.0)
    return int(20 + km * 1.2)  # 捷運／公車


def place_map_url(name: str, district: str) -> str:
    return "https://www.google.com/maps/search/?api=1&query=" + quote(f"{name} {district}")


def route_map_url(origin: str, stops: list[dict], transport: str) -> str:
    mode = {"開車": "driving", "機車": "two-wheeler", "大眾運輸": "transit"}.get(transport, "driving")
    if mode == "two-wheeler":
        mode = "driving"
    names = [f"{s['name']} {s['district']}" for s in stops]
    url = (
        "https://www.google.com/maps/dir/?api=1"
        f"&origin={quote(origin)}&destination={quote(names[-1])}&travelmode={mode}"
    )
    if len(names) > 1:
        url += "&waypoints=" + quote("|".join(names[:-1]))
    return url
