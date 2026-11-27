"""Travel specialists share a place, weather and lodging tool service."""

import math
import asyncio
from datetime import date, timedelta

from .tools import remote_json
from .model import obj, STRING

# Offline catalog, estimates in CNY. The live route obtains fresh data separately.
CITIES = {
    "成都": (
        (30.657, 104.066),
        [
            ("人民公园", 30.658, 104.054, 0),
            ("成都博物馆", 30.657, 104.061, 0),
            ("武侯祠", 30.645, 104.049, 50),
            ("杜甫草堂", 30.661, 104.028, 50),
            ("文殊院", 30.677, 104.073, 0),
            ("宽窄巷子", 30.663, 104.052, 0),
            ("望江楼公园", 30.628, 104.098, 20),
            ("浣花溪公园", 30.655, 104.034, 0),
        ],
    ),
    "杭州": (
        (30.25, 120.16),
        [
            ("断桥", 30.259, 120.149, 0),
            ("曲院风荷", 30.25, 120.13, 0),
            ("雷峰塔", 30.231, 120.149, 40),
            ("杭州博物馆", 30.238, 120.167, 0),
            ("太子湾公园", 30.225, 120.139, 0),
            ("中国茶叶博物馆", 30.22, 120.12, 0),
        ],
    ),
}


def distance(a, b):
    lat1, lat2 = map(math.radians, (a[0], b[0]))
    dlat = lat2 - lat1
    dlon = math.radians(b[1] - a[1])
    return (
        6371
        * 2
        * math.asin(
            math.sqrt(
                min(
                    1,
                    math.sin(dlat / 2) ** 2
                    + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2,
                )
            )
        )
    )


class TravelService:
    def __init__(self, city, live):
        self.city, self.live = city, live
        if live:
            geo = remote_json(
                "https://geocoding-api.open-meteo.com/v1/search",
                {"name": city, "count": 1, "language": "zh"},
            )
            if not geo.get("results"):
                raise ValueError("实时地理编码没有找到目的地")
            row = geo["results"][0]
            self.center = (row["latitude"], row["longitude"])
        else:
            if city not in CITIES:
                raise ValueError("离线旅行目录包含成都、杭州；其他城市请使用实时来源")
            self.center = CITIES[city][0]

    def places(self):
        if not self.live:
            return [
                {"name": n, "lat": a, "lon": b, "fee": c, "source": "本地演示目录"}
                for n, a, b, c in CITIES[self.city][1]
            ]
        lat, lon = self.center
        data = remote_json(
            "https://en.wikipedia.org/w/api.php",
            {
                "action": "query",
                "list": "geosearch",
                "gscoord": f"{lat}|{lon}",
                "gsradius": 10000,
                "gslimit": 30,
                "format": "json",
            },
        )
        return [
            {
                "name": p["title"],
                "lat": p["lat"],
                "lon": p["lon"],
                "fee": None,
                "source": "https://en.wikipedia.org/?curid=" + str(p["pageid"]),
            }
            for p in data["query"]["geosearch"]
        ]

    def weather(self):
        if not self.live:
            return {
                "source": "离线情景数据",
                "description": "多云，午后有阵雨",
                "live": False,
            }
        lat, lon = self.center
        data = remote_json(
            "https://api.open-meteo.com/v1/forecast",
            {
                "latitude": lat,
                "longitude": lon,
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": 7,
            },
        )
        return {
            "source": "https://open-meteo.com/",
            "daily": data["daily"],
            "live": True,
        }

    def lodging(self):
        if not self.live:
            return {
                "name": "市中心演示住宿",
                "estimate": 180,
                "source": "情景预算，人民币/晚",
            }
        lat, lon = self.center
        params = {
            "q": "hotel",
            "format": "jsonv2",
            "limit": 4,
            "bounded": 1,
            "viewbox": f"{lon - 0.055},{lat + 0.06},{lon + 0.055},{lat - 0.06}",
        }
        rows = remote_json("https://nominatim.openstreetmap.org/search", params)
        return {
            "options": [
                {
                    "name": p.get("name") or p["display_name"],
                    "source": f"https://www.openstreetmap.org/{p['osm_type']}/{p['osm_id']}",
                }
                for p in rows
            ],
            "estimate": None,
            "source": "© OpenStreetMap contributors；不含实时房价",
        }


def itinerary(service, req, trace):
    city = req.get("city", "成都")
    days = req.get("days", 2)
    budget = req.get("money", 900)
    if (
        not isinstance(city, str)
        or not 1 <= len(city) <= 60
        or type(days) is not int
        or not 1 <= days <= 5
        or type(budget) is not int
        or not 1 <= budget <= 100000
    ):
        raise ValueError("城市、天数或预算无效")
    start = date.fromisoformat(req.get("start") or date.today().isoformat())
    from .mcp_client import travel_bundle

    live = req.get("live_data", False)
    catalog, weather, hotel = asyncio.run(
        travel_bundle(service.repo.path, service.directory, city, live, trace)
    )
    places, center = catalog["places"], catalog["center"]
    if not places:
        raise ValueError("缺少候选地点，无法安排路线")
    base = 90 * days + (hotel.get("estimate") or 0) * (days - 1)
    left = budget - base
    remaining = list(places)
    schedule = []
    notes = []
    for day in range(days):
        point = center
        stops = []
        km = 0
        for _ in range(3):
            viable = [p for p in remaining if (p["fee"] or 0) <= left]
            if not viable:
                break
            dest = min(viable, key=lambda p: distance(point, (p["lat"], p["lon"])))
            here = (dest["lat"], dest["lon"])
            km += distance(point, here)
            point = here
            left -= dest["fee"] or 0
            stops.append(dest)
            remaining.remove(dest)
        schedule.append(
            {
                "date": str(start + timedelta(days=day)),
                "stops": stops,
                "straight_km": round(km, 2),
            }
        )
    if shared_dates := weather.get("daily", {}).get("time"):
        if any(d["date"] not in shared_dates for d in schedule):
            notes.append("部分出行日期超出气象服务当前预报窗口。")
    if budget < base:
        notes.append("预算低于餐饮与住宿估算，行程尚不可行。")
    if any(p["fee"] is None for p in places) or not hotel.get("estimate"):
        notes.append("实时来源缺少价格，所列小计仅含已知费用。")
    if any(not d["stops"] for d in schedule):
        notes.append("部分日期没有符合预算的候选地点。")
    result = {
        "city": city,
        "days": schedule,
        "budget": budget,
        "known_estimate": budget - left,
        "weather": weather,
        "hotel": hotel,
        "notes": notes,
        "source_mode": "live" if live else "fixture",
    }
    if req.get("backend") == "openai":
        out, _, usage = service.model.request(
            "你是旅行规划主笔。用中文解释路线、天气与预算缺口，只依据给定数据。",
            result,
            schema=obj(brief=STRING),
        )
        result.update(out, usage=usage)
    trace(
        "旅行规划师",
        "itinerary.created",
        {"days": days, "known_estimate": budget - left},
    )
    return result
