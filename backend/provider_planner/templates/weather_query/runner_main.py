from __future__ import annotations
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path


WEATHER_CODES = {
    0: "晴",
    1: "基本晴朗",
    2: "局部多云",
    3: "阴",
    45: "雾",
    48: "雾凇",
    51: "毛毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    71: "小雪",
    80: "阵雨",
    95: "雷暴",
}


def error(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}


def load_payload() -> dict:
    if len(sys.argv) < 2:
        print(json.dumps(error("invalid_input", "Missing runtime input path."), ensure_ascii=False))
        raise SystemExit(1)
    return json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))


def read_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def geocode(city: str) -> dict:
    query = urllib.parse.quote(city)
    url = f"https://geocoding-api.open-meteo.com/v1/search?name={query}&count=1&language=zh&format=json"
    data = read_json(url)
    results = data.get("results") or []
    if not results:
        raise RuntimeError(f"未找到城市: {city}")
    return results[0]


def fetch_weather(city: str) -> dict:
    location = geocode(city)
    lat = location["latitude"]
    lon = location["longitude"]
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
        "&timezone=Asia%2FShanghai"
    )
    data = read_json(url)
    current = data.get("current") or {}
    return {
        "ok": True,
        "city": city,
        "temperature": f"{current.get('temperature_2m')}°C",
        "weather": WEATHER_CODES.get(int(current.get("weather_code", -1)), "未知"),
        "humidity": f"{current.get('relative_humidity_2m')}%",
        "wind": f"{current.get('wind_speed_10m')} km/h",
        "source": "open-meteo",
    }


def main() -> None:
    payload = load_payload()
    city = str(payload.get("city") or "").strip()
    if not city:
        print(json.dumps(error("missing_city", "未提供城市名称。"), ensure_ascii=False))
        return
    try:
        result = fetch_weather(city)
    except Exception as exc:
        result = error("weather_fetch_failed", str(exc))
        result["city"] = city
    output_path = Path("/workspace/implementation/outputs/weather.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
