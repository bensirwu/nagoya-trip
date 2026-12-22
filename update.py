import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

# 1. 讀取現有的 data.json（保留你的行程與推薦清單）
with open("data.json", "r", encoding="utf-8") as f:
    data = json.load(f)

# 更新時間（台灣時間 UTC+8）
tw_time = datetime.now(timezone(timedelta(hours=8)))
data["updated_at"] = tw_time.strftime("%Y-%m-%d %H:%M (台灣時間)")

# 2. 抓取名古屋即時與未來 5 天天氣（Open-Meteo 免費免金鑰）
try:
    weather_url = "https://api.open-meteo.com/v1/forecast?latitude=35.1815&longitude=136.9066&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=Asia%2FTokyo&forecast_days=5"
    with urllib.request.urlopen(weather_url, timeout=15) as resp:
        w = json.loads(resp.read().decode("utf-8"))
    code = w["current"]["weather_code"]
    desc = "晴朗" if code <= 1 else ("多雲" if code <= 3 else ("陰雨" if code < 70 else "降雪/雨雪"))
    daily_list = []
    for i in range(len(w["daily"]["time"])):
        daily_list.append({
            "date": w["daily"]["time"][i][5:],
            "min": round(w["daily"]["temperature_2m_min"][i]),
            "max": round(w["daily"]["temperature_2m_max"][i]),
            "rain": w["daily"]["precipitation_probability_max"][i]
        })
    data["weather"] = {
        "temp": round(w["current"]["temperature_2m"], 1),
        "desc": desc,
        "daily": daily_list
    }
except Exception as e:
    print("天氣抓取失敗:", e)

# 3. 抓取 Google News 名古屋旅遊最新動態 RSS
try:
    query = urllib.parse.quote("名古屋 旅遊 OR 名古屋 景點 OR 名古屋 活動 OR 白川鄉")
    rss_url = f"https://news.google.com/rss/search?q={query}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        root = ET.fromstring(resp.read())
    news_list = []
    for item in root.findall("./channel/item")[:10]:
        news_list.append({
            "title": item.find("title").text,
            "link": item.find("link").text,
            "date": item.find("pubDate").text[:16] if item.find("pubDate") is not None else ""
        })
    if news_list:
        data["news"] = news_list
except Exception as e:
    print("新聞抓取失敗:", e)

# 4. 寫回 data.json
with open("data.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
