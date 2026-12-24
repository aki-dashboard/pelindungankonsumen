"""Ambil berita dari Google News RSS, simpan ke site/news.csv."""
import csv, json, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

CFG = json.loads(Path("config.json").read_text(encoding="utf-8"))
OUT = Path("site/news.csv")
FIELDS = ["tanggal", "judul", "sumber", "topik", "link", "verifikasi"]

def fetch(query):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "id", "gl": "ID", "ceid": "ID:id"})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return ET.fromstring(r.read()).findall(".//item")

def windows(full):
    today = date.today()
    start = date.fromisoformat(CFG["start"]) if full else today - timedelta(days=7)
    while start <= today:
        end = start + timedelta(days=14)
        yield f" after:{start - timedelta(days=1)} before:{end}"
        start = end

def main():
    rows = {}
    if OUT.exists():
        with OUT.open(newline="", encoding="utf-8-sig") as f:
            rows = {r["link"]: r for r in csv.DictReader(f)}
    ok = failed = 0
    for window in windows(not rows or "--full" in sys.argv):
        for topic, query in CFG["topics"].items():
            try:
                items = fetch(f"({query}){window}")
                ok += 1
            except Exception as e:
                failed += 1
                print("Gagal:", topic, e)
                continue
            for it in items:
                link = it.findtext("link", "")
                if not link or not it.findtext("pubDate"):
                    continue
                day = parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
                if day < CFG["start"]:
                    continue
                if link in rows:
                    if topic not in rows[link]["topik"].split("; "):
                        rows[link]["topik"] += "; " + topic
                    continue
                source = it.findtext("source", "")
                title = it.findtext("title", "").removesuffix(f" - {source}")
                rows[link] = dict(tanggal=day, judul=title, sumber=source,
                                  topik=topic, link=link, verifikasi="Belum ditinjau")
            time.sleep(1)
    if not ok:
        sys.exit("Semua permintaan gagal; data lama tidak diubah.")
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: r["tanggal"], reverse=True))
    print(len(rows), "berita tersimpan,", failed, "permintaan gagal")

if __name__ == "__main__":
    main()
