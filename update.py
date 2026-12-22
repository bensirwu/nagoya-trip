import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

# 1. 讀取現有的 data.json
with open("data.json", "r", encoding="utf-8") as f:
    data = json.load(f)

tw_tz = timezone(timedelta(hours=8))
now_tw = datetime.now(tw_tz)
data["updated_at"] = now_tw.strftime("%Y-%m-%d %H:%M (台灣時間)")

# 2. 抓取名古屋即時與未來 5 天天氣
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

# 3. 跨網站多組關鍵字搜尋最新名古屋動態
queries = [
    "名古屋 旅遊 OR 名古屋 景點 OR 名古屋 活動 OR 名古屋 美食",
    "白川鄉 OR 飛驒高山 OR 犬山城 OR 吉卜力公園 OR 榮商圈",
    "(site:letsgojp.com OR site:kkday.com OR site:klook.com OR site:travel.ettoday.net OR site:supertaste.tvbs.com.tw OR site:yahoo.com.tw) 名古屋"
]

all_news = []
seen_titles = set()

for q in queries:
    try:
        rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
        req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())

        for item in root.findall("./channel/item")[:15]:
            raw_title = (item.find("title").text or "").strip()
            link = (item.find("link").text or "").strip()
            pub_raw = item.find("pubDate").text if item.find("pubDate") is not None else ""
            source_el = item.find("source")
            source = source_el.text.strip() if (source_el is not None and source_el.text) else "網路新聞"

            # 去除重複標題（比對前 18 字）
            clean_key = raw_title[:18]
            if not raw_title or clean_key in seen_titles:
                continue
            seen_titles.add(clean_key)

            # 解析時間並轉為台灣時間
            ts = 0
            date_str = ""
            is_new = False
            if pub_raw:
                try:
                    dt = parsedate_to_datetime(pub_raw).astimezone(tw_tz)
                    ts = int(dt.timestamp())
                    date_str = dt.strftime("%Y/%m/%d %H:%M")
                    # 48 小時內發布的標示為「新消息」
                    is_new = (now_tw - dt).total_seconds() <= 48 * 3600
                except Exception:
                    date_str = pub_raw[:16]

            all_news.append({
                "title": raw_title,
                "link": link,
                "source": source,
                "date": date_str,
                "ts": ts,
                "is_new": is_new
            })
    except Exception as e:
        print(f"抓取失敗 ({q}):", e)

# 依照發布時間由新到舊排序，保留最新 25 則
if all_news:
    all_news.sort(key=lambda x: x["ts"], reverse=True)
    data["news"] = all_news[:25]

# 4. 寫回 data.json
with open("data.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
