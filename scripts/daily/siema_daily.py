#!/usr/bin/env python3
"""Siema daily set — Top 100 Siema, built a few items per day.

Steps 1-4 of the daily pipeline (no Claude, no paid APIs):
  1. pick the next N un-done entries from top100.json
  2. reuse a matching ChatGPT-library / inbox image (copy-only), else generate
     locally via `imagai-gen` (ComfyUI :8188) and compose the Siema frame
  3. write D:\\MS26\\IMAGES\\siema\\<YYYY-MM-DD>\\ + manifest.json
  4. rebuild feed.json (served to ABC by feed_server.py)

Sources are opened read-only and never modified. Nothing is published here.

Env: SIEMA_OUT, SIEMA_INDEX_DB, SIEMA_INBOX, SIEMA_FONTS, SIEMA_IMAGAI, SIEMA_COMFY_URL, SIEMA_COUNT,
     IMAGAI_CONFIG (base config when SIEMA_COMFY_URL is set).

Usage: siema_daily.py [--date YYYY-MM-DD] [--count 5] [--force] [--feed-only]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
TOP100 = HERE / "top100.json"
OUT_ROOT = Path(os.environ.get("SIEMA_OUT", "/mnt/d/MS26/IMAGES/siema"))
STATE = OUT_ROOT / "_state"
WORK = OUT_ROOT / "_work"
# Every host-specific path is env-overridable (xps defaults shown) so the job can run on mm4.
INDEX_DB = os.environ.get("SIEMA_INDEX_DB", "/mnt/c/MS26/IMAGES/chatgpt/index/imagai.sqlite")
INBOX = Path(os.environ.get("SIEMA_INBOX", "/mnt/c/MS26/IMAGES/chatgpt-inbox"))
FONTS = Path(os.environ.get("SIEMA_FONTS", "/mnt/c/Windows/Fonts"))  # needs Inkfree.ttf + segoesc.ttf
IMAGAI = os.environ.get("SIEMA_IMAGAI") or shutil.which("imagai-gen") or str(Path.home() / ".local/bin/imagai-gen")
# ComfyUI base URL. When set, imagai-gen is pointed at it through a temp copy of its config
# (IMAGAI_CONFIG, default ~/AI/config/imagai-gen.json) with base_url replaced.
COMFY_URL = os.environ.get("SIEMA_COMFY_URL", "").rstrip("/")


def imagai_env() -> dict:
    env = dict(os.environ)
    if not COMFY_URL:
        return env
    src = Path(os.environ.get("IMAGAI_CONFIG", str(Path.home() / "AI/config/imagai-gen.json")))
    cfg = json.loads(src.read_text())
    cfg["base_url"] = COMFY_URL
    tmp = WORK / "imagai-gen.config.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(cfg, indent=2))
    env["IMAGAI_CONFIG"] = str(tmp)
    return env

CANVAS = (1672, 941)
PAPER = (247, 242, 231)
INK = (28, 26, 24)
RED = (176, 48, 40)

STYLE = ("loose ink and watercolour sketch, expressive pen line work, soft watercolor washes, "
         "cream paper, white unpainted edges, illustrated sketchbook, warm sepia and muted blue")
NEGATIVE = "nude, nudity, naked, topless, bare chest, cleavage, revealing clothes, text, letters, words, signature, watermark, frame, border, photo, 3d render, cgi, blurry, deformed"


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.replace("ł", "l").replace("Ł", "L"))
    s = s.encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load_json(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    tmp.replace(p)


# ---------- sources (read-only) ----------

def library_lookup(name: str) -> Path | None:
    """Find a file in the ChatGPT index by exact name; DB opened read-only/immutable."""
    try:
        con = sqlite3.connect(f"file:{INDEX_DB}?mode=ro&immutable=1", uri=True)
        row = con.execute(
            "select local_path from files where name=? and is_image=1 and opens_ok=1 limit 1", (name,)
        ).fetchone()
        con.close()
    except sqlite3.Error:
        return None
    if row and row[0] and Path(row[0]).is_file():
        return Path(row[0])
    return None


def inbox_lookup(entry: dict) -> Path | None:
    """New ChatGPT drops: match 'siema' + entry title slug in the filename."""
    if not INBOX.is_dir():
        return None
    key = slugify(entry["title"])
    for f in sorted(INBOX.iterdir()):
        n = slugify(f.stem)
        if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and "siema" in n and key in n:
            return f
    return None


# ---------- generation + composition ----------

def comfy_free() -> None:
    """Ask ComfyUI to unload models + free VRAM. On the 8 GB 4060, back-to-back SDXL
    renders (or leftovers from the 03:30 top100 SD1.5 run) fail with
    'VRAM Allocation failed' unless memory is released between prompts."""
    import urllib.request
    try:
        req = urllib.request.Request(f"{COMFY_URL or 'http://127.0.0.1:8188'}/free", method="POST",
                                     data=b'{"unload_models": true, "free_memory": true}',
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=30).read()
    except OSError as e:
        print(f"  (comfy /free failed: {e})", flush=True)
    time.sleep(5)


def generate(entry: dict, workdir: Path, seed: int, attempts: int = 3) -> tuple[Path, str, dict]:
    prompt = f"{entry['prompt']}, {STYLE}" if entry.get("prompt") else f"{STYLE}, {entry['subject']}"
    negative = ", ".join(filter(None, [NEGATIVE, entry.get("negative")]))
    workdir.mkdir(parents=True, exist_ok=True)
    cmd = [IMAGAI, prompt, "--negative", negative, "--profile", "quality", "--aspect", "16:9",
           "--seed", str(seed), "--output", str(workdir), "--filename-prefix", slugify(entry["title"]), "--json"]
    err = ""
    for n in range(1, attempts + 1):
        comfy_free()
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=900, env=imagai_env())
        if res.returncode == 0:
            meta = json.loads(res.stdout[res.stdout.index("{"):])
            return Path(meta["image"]), prompt, meta
        err = (res.stderr[-500:] or res.stdout[-500:]).strip()
        print(f"  attempt {n}/{attempts} failed: {err}", flush=True)
        time.sleep(20 * n)
    raise RuntimeError(f"imagai-gen failed: {err}")


def font(name: str, size: int):
    try:
        return ImageFont.truetype(str(FONTS / name), size)
    except OSError:
        return ImageFont.load_default(size)


def wobbly_rect(draw: ImageDraw.ImageDraw, box, rnd: random.Random, width=3):
    x0, y0, x1, y1 = box
    def seg(a, b):
        pts, n = [], 40
        for i in range(n + 1):
            t = i / n
            pts.append((a[0] + (b[0] - a[0]) * t + rnd.uniform(-1.2, 1.2),
                        a[1] + (b[1] - a[1]) * t + rnd.uniform(-1.2, 1.2)))
        draw.line(pts, fill=INK, width=width, joint="curve")
    for a, b in [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]:
        seg(a, b)


def wrap(text: str, f, max_w: int, draw) -> list[str]:
    lines, cur = [], ""
    for w in text.split():
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=f) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def compose(art_path: Path, entry: dict, out: Path, seed: int) -> None:
    rnd = random.Random(seed)
    W, H = CANVAS
    canvas = Image.new("RGB", CANVAS, PAPER)

    # art: right-hand ~2/3, watercolour-bled edges, multiplied onto paper
    art = Image.open(art_path).convert("RGB")
    aw = 1080
    ah = int(art.height * aw / art.width)
    art = art.resize((aw, ah), Image.LANCZOS)
    ax, ay = W - aw - 50, (H - ah) // 2 + 10
    mask = Image.new("L", (aw, ah), 0)
    md = ImageDraw.Draw(mask)
    inset = 34
    md.rectangle([inset, inset, aw - inset, ah - inset], fill=255)
    for _ in range(260):  # ragged bleed around the edges
        x, y = rnd.randint(0, aw), rnd.choice([rnd.randint(0, inset * 2), rnd.randint(ah - inset * 2, ah)])
        if rnd.random() < 0.5:
            x, y = rnd.choice([rnd.randint(0, inset * 2), rnd.randint(aw - inset * 2, aw)]), rnd.randint(0, ah)
        r = rnd.randint(8, 30)
        md.ellipse([x - r, y - r, x + r, y + r], fill=rnd.choice([0, 255]))
    mask = mask.filter(ImageFilter.GaussianBlur(14))
    layer = Image.new("RGB", (aw, ah), (255, 255, 255))
    layer.paste(art, (0, 0), mask)
    region = canvas.crop((ax, ay, ax + aw, ay + ah))
    canvas.paste(ImageChops.multiply(region, layer), (ax, ay))

    d = ImageDraw.Draw(canvas)
    wobbly_rect(d, (22, 22, W - 22, H - 22), rnd)

    # lettering, left column
    col_x, col_w = 80, ax - 110
    title = entry["title"].upper() if len(entry["title"]) <= 14 else entry["title"]
    tsize = 74
    tf = font("Inkfree.ttf", tsize)
    while d.textlength(title, font=tf) > col_w + 40 and tsize > 40:
        tsize -= 4
        tf = font("Inkfree.ttf", tsize)
    lines = wrap(title, tf, col_w + 40, d)
    y = 70
    for ln in lines:
        d.text((col_x, y), ln, font=tf, fill=INK)
        y += int(tsize * 1.1)
    d.line([(col_x - 4, y + 8), (col_x + min(col_w, d.textlength(lines[0], font=tf)) + 10, y + 4)], fill=RED, width=4)
    y += 30
    if entry.get("subtitle"):
        sf = font("Inkfree.ttf", 40)
        for ln in wrap(entry["subtitle"], sf, col_w, d):
            d.text((col_x + 6, y), ln, font=sf, fill=INK)
            y += 48
    if entry.get("caption"):
        y += 70
        cf = font("Inkfree.ttf", 36)
        for ln in wrap(entry["caption"].upper(), cf, col_w - 10, d):
            d.text((col_x + 6, y), ln, font=cf, fill=INK)
            y += 46

    # signature
    sig = font("segoesc.ttf", 58)
    sx, sy = W - 260, H - 125
    d.text((sx, sy), "Siema", font=sig, fill=INK)
    d.line([(sx - 10, sy + 88), (sx + 90, sy + 80), (sx + 200, sy + 60)], fill=INK, width=3, joint="curve")

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, "PNG", optimize=True)


def review_jpeg(src: Path, dst: Path) -> None:
    """Review copy for the feed: JPEG, <=1440px (same as xps-top100)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGB")
    im.thumbnail((1440, 1440))
    im.save(dst, "JPEG", quality=86)


# ---------- feed index (abc-review-feed, xps-top100 shape) ----------

def load_review(d: Path) -> dict:
    return load_json(d / "review.json", {"set": "pending", "items": {}})


def rebuild_index() -> dict:
    sets = []
    for m in sorted(OUT_ROOT.glob("20??-??-??/manifest.json"), reverse=True):
        d, man = m.parent, load_json(m, None)
        if not man:
            continue
        items = load_review(d).get("items", {})
        sets.append({
            "id": d.name, "date": man["date"], "slug": man["slug"], "title": man["title"],
            "count": len(man["items"]), "sources": man.get("counts", {}),
            "status": load_review(d).get("set", "pending"),
            "approved": sum(1 for v in items.values() if v == "approved"),
            "rejected": sum(1 for v in items.values() if v == "rejected"),
            "manifest": f"sets/{d.name}/manifest.json",
            "cover": f"sets/{d.name}/{man['items'][0]['image']}" if man["items"] else None,
        })
    idx = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "machine": "xps", "agent": "xps-siema", "feed": "siema",
           "progress": {"done": len(load_json(STATE / "progress.json", {}).get("done", [])), "target": 100},
           "sets": sets}
    save_json(OUT_ROOT / "index.json", idx)
    return idx


# ---------- main ----------

def save_set(man_path: Path, date: str, items: list[dict]) -> dict:
    series = sorted({it["series"] for it in items})
    counts = {k: sum(1 for it in items if it["source"] == k) for k in ("chatgpt", "generated")}
    manifest = {"id": date, "date": date, "slug": "siema", "title": f"Top 100 Siema · {' · '.join(series)}",
                "theme": " · ".join(series), "counts": counts,
                "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "items": items}
    save_json(man_path, manifest)
    return manifest


def load_top() -> list[dict]:
    """Top 100 entries, with the tighter prompts from retries.json laid over them."""
    retries = load_json(HERE / "retries.json", {"items": {}})["items"]
    return [e | retries.get(str(e["rank"]), {}) for e in load_json(TOP100, {})["items"]]


def parse_ranks(text: str) -> list[int]:
    """'6,7,28,85-100' -> ranks; 'retries' -> every rank in retries.json."""
    if text == "retries":
        return sorted(int(k) for k in load_json(HERE / "retries.json", {"items": {}})["items"])
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def run(date: str, count: int, force: bool, ranks: list[int] | None = None, until: str = "") -> dict:
    day_dir = OUT_ROOT / date
    man_path = day_dir / "manifest.json"
    kept = load_json(man_path, {"items": []})["items"] if ranks else []  # a named run resumes
    if man_path.exists() and not force and not ranks:
        print(f"set {date} exists — rebuilding feed only")
        return load_json(man_path, {})

    top = load_top()
    progress = load_json(STATE / "progress.json", {"done": []})
    done = set(progress["done"])
    if force and man_path.exists():  # re-running a day frees its ranks
        done -= {it["rank"] for it in load_json(man_path, {"items": []})["items"]}
    if ranks:
        have = set() if force else {it["rank"] for it in kept}
        kept = [it for it in kept if it["rank"] in have]
        todo = [e for e in top if e["rank"] in ranks and e["rank"] not in have]
    else:
        todo = [e for e in top if e["rank"] not in done][:count]
    if not todo:
        print("Nothing to do: every picture asked for is made")
        return {}

    items, manifest = list(kept), {}
    day_dir.mkdir(parents=True, exist_ok=True)
    for i, e in enumerate(todo, 1):
        if until and dt.datetime.now().isoformat(timespec="minutes") >= until:
            print(f"stopped at {until}")
            break
        slug = slugify(e["title"])
        fname = f"{e['rank']:03d}-{slug}.png" if ranks else f"{i:02d}-{slug}.png"
        dst = day_dir / fname
        seed = int(date.replace("-", "")) * 100 + e["rank"]
        src = library_lookup(e["library"]) if e.get("library") else None
        src = src or inbox_lookup(e)
        if src:
            shutil.copy2(src, dst)  # copy-only; source untouched
            source, prompt, gen = "chatgpt", None, None
            detail = "chatgpt-inbox" if INBOX in src.parents else "chatgpt-library"
            print(f"[{e['rank']:>3}] reuse  {src.name}")
        else:
            print(f"[{e['rank']:>3}] gen    {e['title']} …", flush=True)
            try:
                raw, prompt, meta = generate(e, WORK / date, seed)
            except (RuntimeError, subprocess.TimeoutExpired, ValueError) as ex:
                # skip, don't abort the set; rank stays un-done and is retried tomorrow
                print(f"[{e['rank']:>3}] SKIP   {e['title']}: {ex}", flush=True)
                continue
            compose(raw, e, dst, seed)
            source, detail = "generated", "comfyui-sdxl (local)"
            gen = {"model": meta.get("model"), "seed": meta.get("seed"), "steps": meta.get("steps"),
                   "seconds": meta.get("duration_seconds"), "raw": str(raw)}
        jpg = fname.replace(".png", ".jpg")
        review_jpeg(dst, day_dir / "images" / jpg)
        items.append({
            "rank": e["rank"],
            "series": e["series"],
            "title": e["title"],
            "subtitle": e.get("subtitle", ""),
            "caption": e.get("caption", ""),
            "image": f"images/{jpg}",
            "master": fname,
            "source": source,
            "source_detail": detail,
            "source_path": str(src) if src else None,
            "prompt": prompt,
            "gen": gen,
        })

        manifest = save_set(man_path, date, items)  # after each picture, so a stop loses nothing
        progress["done"] = sorted(done | {it["rank"] for it in items})
        save_json(STATE / "progress.json", progress)
    if not items:
        print("no items produced — manifest not written")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--count", type=int, default=int(os.environ.get("SIEMA_COUNT", 5)))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--feed-only", action="store_true")
    ap.add_argument("--ranks", type=parse_ranks, help="make these ranks: '6,7,85-100', or 'retries'")
    ap.add_argument("--until", default="", help="start no new picture after this local time, YYYY-MM-DDTHH:MM")
    ap.add_argument("--list", action="store_true", help="show the prompts and make nothing")
    a = ap.parse_args()
    if a.list:
        for e in load_top():
            if not a.ranks or e["rank"] in a.ranks:
                print(f"{e['rank']:>3}  {e['title']}\n     {e.get('prompt') or e['subject']}\n     check: {e.get('check', '-')}")
        return 0
    if not a.feed_only:
        run(a.date, a.count, a.force, a.ranks, a.until)
    idx = rebuild_index()
    print(f"index: {len(idx['sets'])} set(s), progress {idx['progress']['done']}/100 → {OUT_ROOT/'index.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
