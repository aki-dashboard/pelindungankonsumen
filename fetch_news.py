"""Ambil berita dari Google News RSS, simpan ke site/news.csv."""
import csv, json, time, urllib.parse, urllib.request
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

PROGRES = Path("site/progres.json")
BATAS = 30  # jumlah pencarian arsip per run

def arsip():
    """Satu bulan per jendela, dari bulan terbaru ke terlama."""
    start = date.fromisoformat(CFG["start"])
    month = date.today().replace(day=1)
    while month >= start.replace(day=1):
        nxt = (month + timedelta(days=32)).replace(day=1)
        yield month.strftime("%Y-%m"), f" after:{month - timedelta(days=1)} before:{nxt}"
        month = (month - timedelta(days=1)).replace(day=1)

def main():
    rows = {}
    if OUT.exists():
        with OUT.open(newline="", encoding="utf-8-sig") as f:
            rows = {r["link"]: r for r in csv.DictReader(f)}
    done = set(json.loads(PROGRES.read_text())) if PROGRES.exists() else set()
    recent = f" after:{date.today() - timedelta(days=7)}"
    jobs = [(None, t, q + recent) for t, q in CFG["topics"].items()]
    old = [(f"{m}|{t}|{q}", t, f"({q}){w}") for m, w in arsip() for t, q in CFG["topics"].items()]
    jobs = [(k, t, f"({CFG['topics'][t]}){recent}") for k, t, _ in jobs]
    pending = [j for j in old if j[0] not in done]
    jobs += pending[:BATAS]
    ok = streak = 0
    for key, topic, query in jobs:
        try:
            items = fetch(query)
        except Exception as e:
            print("Gagal:", topic, e)
            streak += 1
            if streak >= 3:
                print("Google membatasi permintaan. Berhenti, lanjut di run berikutnya.")
                break
            time.sleep(30)
            continue
        ok, streak = ok + 1, 0
        if key:
            done.add(key)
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
        time.sleep(6)
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: r["tanggal"], reverse=True))
    PROGRES.write_text(json.dumps(sorted(done)))
    sisa = len([j for j in old if j[0] not in done])
    print(len(rows), "berita tersimpan,", ok, "pencarian berhasil, sisa arsip:", sisa)

if __name__ == "__main__":
    main()
