from __future__ import annotations


def weather_query_script() -> str:
    return """from __future__ import annotations
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

WEATHER_LABELS = {
    0: "晴", 1: "大部晴", 2: "局部多云", 3: "阴", 45: "雾", 48: "冻雾",
    51: "小毛毛雨", 53: "毛毛雨", 55: "大毛毛雨", 61: "小雨", 63: "中雨",
    65: "大雨", 71: "小雪", 73: "中雪", 75: "大雪", 80: "阵雨",
    81: "较强阵雨", 82: "强阵雨", 95: "雷暴",
}

def fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=12) as response:
        return json.loads(response.read().decode("utf-8"))

def main() -> None:
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    location = str(payload.get("location") or "").strip()
    if not location:
        print(json.dumps({"ok": False, "error": "missing location", "reply_text": "天气查询需要地点。"}, ensure_ascii=False))
        return
    geo_url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": location, "count": 1, "language": "zh", "format": "json"})
    geo_data = fetch_json(geo_url)
    results = geo_data.get("results") or []
    if not results:
        print(json.dumps({"ok": False, "error": "location_not_found", "reply_text": f"没有找到地点：{location}"}, ensure_ascii=False))
        return
    item = results[0]
    forecast_url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(
        {"latitude": item["latitude"], "longitude": item["longitude"], "current": "temperature_2m,weather_code,wind_speed_10m", "timezone": "auto"}
    )
    forecast = fetch_json(forecast_url)
    current = forecast.get("current") or {}
    weather_code = int(current.get("weather_code") or 0)
    place = item.get("name") or location
    detail = " / ".join(part for part in [item.get("admin1"), item.get("country")] if part)
    label = WEATHER_LABELS.get(weather_code, f"天气代码 {weather_code}")
    temperature = current.get("temperature_2m")
    wind_speed = current.get("wind_speed_10m")
    reply = f"{place}" + (f"（{detail}）" if detail else "") + f" 当前 {label}，气温 {temperature}°C，风速 {wind_speed} km/h。"
    print(json.dumps({
        "ok": True, "location": place, "locationDetail": detail,
        "latitude": item["latitude"], "longitude": item["longitude"],
        "temperature": f"{temperature}°C", "windSpeed": f"{wind_speed} km/h",
        "weather": label, "reply_text": reply,
    }, ensure_ascii=False))

if __name__ == "__main__":
    main()
"""


def file_read_text_script() -> str:
    return """from __future__ import annotations
import json
import sys
from pathlib import Path

ENCODINGS = ["utf-8", "utf-8-sig", "gb18030", "cp936"]

def main() -> None:
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    path = Path(str(payload.get("path") or "").strip())
    original_path = str(payload.get("originalPath") or "").strip()
    if not path or not path.exists() or not path.is_file():
        print(json.dumps({"ok": False, "error": "file_not_found", "reply_text": f"文件不存在：{original_path or path}"}, ensure_ascii=False))
        return
    content = None
    encoding_used = None
    for encoding in ENCODINGS:
        try:
            content = path.read_text(encoding=encoding)
            encoding_used = encoding
            break
        except UnicodeDecodeError:
            continue
    if content is None:
        print(json.dumps({"ok": False, "error": "decode_error", "reply_text": "文件不是可读取的文本文件。"}, ensure_ascii=False))
        return
    if len(content) > 20000:
        content = content[:20000] + "\\n...[truncated by AI-Help]"
    preview = content if len(content) <= 1200 else content[:1200] + "\\n...[truncated by AI-Help]"
    print(json.dumps({
        "ok": True, "path": original_path or str(path), "encoding": encoding_used,
        "content": content,
        "reply_text": f"文件 {original_path or path} 的内容如下：\\n{preview}",
    }, ensure_ascii=False))

if __name__ == "__main__":
    main()
"""
