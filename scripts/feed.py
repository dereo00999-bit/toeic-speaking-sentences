"""채널 영상 목록(docs/feed.json)을 최신순으로 갱신. GitHub Actions(매시간)와 PC update.py가 같이 씀.
기존 목록은 지우지 않고, 새 영상만 맨 앞에 붙인다."""
import json, os, re, urllib.request, xml.etree.ElementTree as ET

CHANNEL_ID = "UC__e9XY_tOuW5Ye0g719d_Q"  # 토익스피킹훈련소
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED = os.path.join(ROOT, "docs", "feed.json")
UA = {"User-Agent": "Mozilla/5.0", "Accept-Language": "ko"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read().decode("utf-8", "ignore")


def fetch(scrape=True):
    out, seen = [], set()
    root = ET.fromstring(get("https://www.youtube.com/feeds/videos.xml?channel_id=" + CHANNEL_ID))
    ns = {"a": "http://www.w3.org/2005/Atom", "y": "http://www.youtube.com/xml/schemas/2015"}
    for e in root.findall("a:entry", ns):
        vid = e.find("y:videoId", ns).text
        out.append({"id": vid, "title": e.find("a:title", ns).text, "date": e.find("a:published", ns).text[:10]})
        seen.add(vid)
    if scrape:  # 영상 탭에서 RSS(15개)보다 오래된 영상 보충
        try:
            html = get("https://www.youtube.com/channel/%s/videos" % CHANNEL_ID)
            for vid in re.findall(r'"url":"/watch\?v=([\w-]{11})', html):
                if vid in seen:
                    continue
                seen.add(vid)
                try:
                    t = json.loads(get("https://www.youtube.com/oembed?format=json&url=https://youtu.be/" + vid))["title"]
                except Exception:
                    t = vid
                out.append({"id": vid, "title": t, "date": ""})
        except Exception as ex:
            print("scrape fail", ex)
    return out


def update(scrape=True):
    old = json.load(open(FEED, encoding="utf-8")) if os.path.exists(FEED) else []
    new = fetch(scrape)
    have = {v["id"]: v for v in old}
    for v in new:  # 날짜/제목 보강
        if v["id"] in have and v["date"]:
            have[v["id"]].update(v)
    fresh = [v for v in new if v["id"] not in have]
    merged = fresh + old
    if not old:
        merged = new
    if merged != old:
        os.makedirs(os.path.dirname(FEED), exist_ok=True)
        with open(FEED, "w", encoding="utf-8") as fp:
            json.dump(merged, fp, ensure_ascii=False, indent=0)
    print("feed: %d videos, %d new" % (len(merged), len(fresh)))
    return merged


if __name__ == "__main__":
    import sys
    update(scrape="--no-scrape" not in sys.argv)
