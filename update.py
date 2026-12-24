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
# 只抓這次行程的人事時地物（2027/2/12-2/16），非行程雜訊排除
queries = [
    "名古屋城 OR 熱田神宮 OR 大須商店街 OR 榮 錦 名古屋",
    "白川鄉合掌村 OR 飛驒高山",
    "リラックマストア 名古屋パルコ OR 3COINS 名古屋 榮 OR イオンモール Nagoya Noritake Garden OR しら河 名駅店 OR KOMEHYO 名古屋 OR セカンドストリート 大須 OR ワークマンカラーズ ナゴヤドーム前",
    "MIRAI TOWER 名古屋 OR オアシス21 OR 中部國際機場 セントレア OR 國泰航空 名古屋 OR 名古屋 退稅"
]
KEYWORDS = ["名古屋城","熱田神宮","大須","榮","栄","錦","久屋","綠洲21","オアシス21","MIRAI","白川鄉","合掌村","飛驒","高山","拉拉熊","リラックマ","名古屋パルコ","3COINS","2nd STREET","セカンドストリート","KOMEHYO","イオンモール","則武","しら河","名古屋駅","中部國際機場","セントレア","國泰","名鐵","地鐵","地下鐵","Workman","ワークマン","イオンモールナゴヤドーム前","退稅","免稅"]
EXCLUDE = ["地震","火災","事故","殺人","選舉","棒球","足球","中日龍","股市","房價","犬山","吉卜力","長島","土岐","松井珠理奈","亞運","アジア大会","獎牌","メダル","スポーツ","卓球","バレーボール"]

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
            if not any(k in raw_title for k in KEYWORDS):
                continue
            if any(k in raw_title for k in EXCLUDE):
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

# 保留人工查證的最新動態（date 含「查證」），自動抓取只補最近 30 天、行程相關的新聞，
# 避免每小時自動更新把查證內容洗掉、塞入舊聞與雜訊
curated = [n for n in data.get("news", []) if "查證" in str(n.get("date", ""))]
curated_keys = {n.get("title", "")[:18] for n in curated}
fresh = [n for n in all_news
         if n["ts"] and (now_tw.timestamp() - n["ts"]) <= 30 * 24 * 3600
         and n["title"][:18] not in curated_keys]
fresh.sort(key=lambda x: x["ts"], reverse=True)
data["news"] = (curated + fresh)[:15]

# 4. 寫回 data.json
with open("data.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
