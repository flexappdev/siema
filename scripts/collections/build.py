#!/usr/bin/env python3
"""Build one page with every Siema, grouped into collections.

Writes OUT/index.html (standalone), OUT/artifact.html (body only, for claude.ai),
OUT/works.json and OUT/img/*.jpg. Copy-only: sources are never changed.

  SIEMA_OUT   daily sets folder (default /mnt/c/MS26/IMAGES/siema)
  python3 build.py OUT
"""
import io, json, os, re, sys, urllib.request
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DAILY = Path(os.environ.get("SIEMA_OUT", "/mnt/c/MS26/IMAGES/siema"))
S3 = "https://com27.s3.eu-west-2.amazonaws.com/"
ORDER = ["Polish Masterpieces", "Kraków Sketchbook", "Polish Landmarks", "Legends & Folklore", "History in Sketches",
         "AI news", "AI in 2026", "Originals"]
# lib/paintings.ts gives these placeholder names; use the title lettered on each picture.
LETTERED = {
    "emergence-1": "Bitwa pod Grunwaldem", "emergence-2": "Ancient Stoics", "emergence-3": "The Enlightenment",
    "threshold-1": "Stańczyk", "threshold-2": "The Age of Revolutions", "fragments-1": "Rejtan",
    "fragments-2": "The Industrial Revolution", "digital-reverie-1": "Babie lato",
    "digital-reverie-2": "Empires and Global Trade", "neural-pathways-1": "Somosierra (Michałowski)",
    "neural-pathways-2": "World War I", "abstract-mind-1": "Portret generała Dembińskiego",
    "abstract-mind-2": "World War II", "the-nexus": "The Cold War", "convergence": "Decolonization",
    "dissolution": "The Digital Revolution", "the-infinite": "The Internet Age",
}
MIN_WIDTH = 640  # smaller files are thumbnails, too soft to show full screen


def daily():
    """Newest version of each picture. A remake gets its own id, so a yes/no on the old one doesn't carry over."""
    sets = sorted(DAILY.glob("20??-??-??/manifest.json"))
    first = {}
    for man in sets:
        for it in json.loads(man.read_text())["items"]:
            first.setdefault(it["rank"], man)
    shown = set()
    for man in reversed(sets):
        d = json.loads(man.read_text())
        # qa.json holds my own check notes: {rank: {note, hide?}}. Mat's yes/no stays separate.
        qf = man.parent / "qa.json"
        qa = json.loads(qf.read_text()) if qf.exists() else {}
        for it in d["items"]:
            if not it.get("image"):
                continue
            q = qa.get(str(it["rank"]), {})
            if q.get("hide") or it["rank"] in shown:
                continue
            shown.add(it["rank"])
            remake = "" if first[it["rank"]] == man else f"-r{man.parent.name.replace('-', '')}"
            master = man.parent / (it.get("master") or it["image"])
            yield dict(id=f"top100-{it['rank']:03d}{remake}", collection=it["series"], n=it["rank"], title=it["title"],
                       sub=it.get("subtitle", ""), date=d["date"], qa=q.get("note", ""),
                       src=master if master.exists() else man.parent / it["image"])


def news():
    top = json.loads((REPO / "data/siema-2026-top10.json").read_text())
    for p in top["paintings"]:
        yield dict(id=f"ai2026-{p['slug']}", collection="AI in 2026", n=p["n"], title=p["title"], sub=p["deck"],
                   date=p["date"], link=p.get("url", ""), src=REPO / p["imageFile"])
    for p in json.loads((REPO / "data/siema-index.json").read_text())["paintings"]:
        yield dict(id=f"news-{p['id']}", collection="AI news", title=p["title"], sub=p["description"],
                   date=p["generatedAt"][:10], link=p.get("sourceUrl", ""), src=REPO / "public" / p["s3Key"].lstrip("/"))


def originals():
    ts = (REPO / "lib/paintings.ts").read_text().split("CURATED_PAINTINGS", 1)[1]
    for block in re.findall(r"\{\s*id:.*?\n  \}", ts, re.S):
        f = dict(re.findall(r'(\w+):\s*"((?:[^"\\]|\\.)*)"', block))
        yield dict(id=f"original-{f['id']}", collection="Originals", title=LETTERED.get(f["id"], f["title"]),
                   sub="" if f["id"] in LETTERED else f["description"],
                   date="", src=S3 + f["s3Key"])


def main(out):
    (out / "img").mkdir(parents=True, exist_ok=True)
    works, skipped = [], []
    seen = set()
    for w in [*daily(), *news(), *originals()]:
        src = w.pop("src")
        if src in seen or (w["collection"] == "AI news" and w["title"].lower() in seen):
            skipped.append(f"{w['title']}: already in another collection")
            continue
        seen |= {src, w["title"].lower()}
        try:
            raw = urllib.request.urlopen(src, timeout=60).read() if isinstance(src, str) else src.read_bytes()
            im = Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception as e:
            skipped.append(f"{w['title']}: {type(e).__name__}")
            continue
        if im.width < MIN_WIDTH:
            skipped.append(f"{w['title']}: only {im.width}px wide")
            continue
        im.thumbnail((1400, 1400), Image.LANCZOS)
        w["img"] = f"img/{re.sub(r'[^a-z0-9-]+', '-', w['id'].lower())}.jpg"
        im.save(out / w["img"], quality=84, optimize=True, progressive=True)
        w["w"], w["h"] = im.size
        works.append(w)
    # Newest first: collections in ORDER, then latest date, then number.
    works.sort(key=lambda w: w.get("n", 0))
    works.sort(key=lambda w: w["date"], reverse=True)
    works.sort(key=lambda w: ORDER.index(w["collection"]) if w["collection"] in ORDER else len(ORDER))
    data = json.dumps(works, ensure_ascii=False)
    (out / "works.json").write_text(data)
    body = (HERE / "page.html").read_text().replace("__WORKS__", data.replace("<", "\\u003c"))
    (out / "artifact.html").write_text(body)
    (out / "index.html").write_text(
        '<!doctype html><html lang="en-GB"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        "<style>body{margin:0}[hidden]{display:none!important}</style></head><body>" + body + "</body></html>")
    print(len(works), "works;", len(skipped), "skipped")
    for s in skipped:
        print("  skipped", s)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
