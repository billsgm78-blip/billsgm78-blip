"""Profil README kartalarini (SVG) yaratadi.

Har kuni GitHub Action ishga tushiradi: GH_TOKEN bo'lsa, loyihalardan haqiqiy raqamlarni oladi
(commitlar, kod qatorlari, oxirgi ishlar), bo'lmasa data.json'dagi oxirgi raqamlar bilan chizadi.
Kartalar o'zi quriladi, turadi, o'chadi va yana quriladi (faqat CSS, JS yo'q — GitHub shuni ruxsat beradi).
"""
import datetime as dt
import json
import os
import random
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).parent
OUT = ROOT / "cards"
DATA = ROOT / "data.json"
USER = "billsgm78-blip"
REPOS = ["AI2", "web-bot", "bilolsai-app"]
CODE_EXT = (".py", ".js", ".html", ".css", ".kt", ".java", ".rs", ".ts", ".toml", ".gradle", ".yml", ".sh")

W = 840
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
THEMES = {
    "dark": dict(bg="#0d1117", card="#161b22", line="#30363d", ink="#e6edf3", mute="#8b949e",
                 cell="#1f1414", lv=["#4a1515", "#7a1c1c", "#b32424", "#e03131", "#ff5c5c"], acc="#ff4d4d"),
    "light": dict(bg="#ffffff", card="#fff6f4", line="#f1d6d0", ink="#1f2328", mute="#6e7781",
                  cell="#f7e4e0", lv=["#8a110c", "#c4231b", "#ec4f43", "#ff948a", "#ffcfc8"], acc="#d42a22"),
}

# ---------------------------------------------------------------- ma'lumot
def api(path, token):
    req = urllib.request.Request(f"https://api.github.com/{path}",
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r), r.headers.get("Link", "")


def repo_stats(repo, token):
    _, link = api(f"repos/{USER}/{repo}/commits?per_page=1", token)
    m = re.search(r'page=(\d+)>; rel="last"', link)
    commits = int(m.group(1)) if m else 1
    meta, _ = api(f"repos/{USER}/{repo}", token)
    rows, _ = api(f"repos/{USER}/{repo}/commits?per_page=4", token)
    log = [{"sha": c["sha"][:7], "date": c["commit"]["author"]["date"][:10],
            "msg": c["commit"]["message"].split("\n")[0], "repo": repo} for c in rows]
    loc = 0
    with tempfile.TemporaryDirectory() as tmp:
        url = f"https://x-access-token:{token}@github.com/{USER}/{repo}.git"
        subprocess.run(["git", "clone", "-q", "--depth", "1", url, tmp], check=True)
        for p in Path(tmp).rglob("*"):
            if p.is_file() and p.suffix in CODE_EXT and ".min." not in p.name and ".git" not in p.parts \
                    and "node_modules" not in p.parts:
                loc += sum(1 for _ in p.open("rb"))
    return {"commits": commits, "loc": loc, "since": meta["created_at"][:10], "log": log}


def fetch(token, old):
    """Har repo alohida: bittasi ochilmasa, uning eski raqami qoladi, qolganlari yangilanadi."""
    per = old.get("per_repo", {})
    for repo in REPOS:
        try:
            per[repo] = repo_stats(repo, token)
            print(f"{repo}: {per[repo]['commits']} commit, {per[repo]['loc']} qator")
        except Exception as e:
            print(f"{repo}: o'qib bo'lmadi ({e}) — eski raqami qoldi")
    if not all(r in per for r in REPOS):  # biror repo hech qachon o'qilmagan — umumiy raqamlarga tegmaymiz
        return {"per_repo": per}
    cur = [per[r] for r in REPOS]
    log = sorted((c for r in cur for c in r["log"]), key=lambda c: c["date"], reverse=True)
    return {"per_repo": {r: per[r] for r in REPOS}, "repos": len(REPOS), "commits": sum(r["commits"] for r in cur),
            "loc": sum(r["loc"] for r in cur), "since": min(r["since"] for r in cur), "log": log}


def load():
    d = json.loads(DATA.read_text())
    tok = os.environ.get("GH_TOKEN")
    if tok:
        d.update(fetch(tok, d))
    d["updated"] = dt.date.today().isoformat()
    DATA.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    return d

# ---------------------------------------------------------------- yordamchilar
FONT = {  # 5x7 piksel shrift
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
}
CYCLE = 12  # soniya: quriladi ~2 s, turadi, o'chadi, yana


def style(extra=""):
    # har bir katak o'z kechikishi bilan bir xil siklni o'ynaydi: paydo bo'ladi → turadi → yo'qoladi
    return f"""<style>
.c{{opacity:0;animation:b {CYCLE}s cubic-bezier(.2,.7,.3,1) infinite both}}
@keyframes b{{0%{{opacity:0;transform:scale(.3)}}6%{{opacity:1;transform:scale(1)}}78%{{opacity:1;transform:scale(1)}}86%,100%{{opacity:0;transform:scale(.3)}}}}
.t{{opacity:0;animation:tx {CYCLE}s ease infinite both}}
@keyframes tx{{0%{{opacity:0;transform:translateX(-6px)}}5%{{opacity:1;transform:none}}80%{{opacity:1}}88%,100%{{opacity:0}}}}
rect.c{{transform-box:fill-box;transform-origin:center}}
{extra}
@media (prefers-reduced-motion:reduce){{.c,.t{{animation:none;opacity:1}}}}
</style>"""


def svg(w, h, body, th, extra=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="{MONO}">{style(extra)}'
            f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="12" fill="{th["card"]}" stroke="{th["line"]}"/>'
            f"{body}</svg>\n")


def grid_bg(x, y, cols, rows, cs, th, pid):
    return (f'<pattern id="{pid}" x="{x}" y="{y}" width="{cs}" height="{cs}" patternUnits="userSpaceOnUse">'
            f'<rect width="{cs-1.5}" height="{cs-1.5}" rx="1.5" fill="{th["cell"]}"/></pattern>'
            f'<rect x="{x}" y="{y}" width="{cols*cs}" height="{rows*cs}" fill="url(#{pid})"/>')


def head(x, y, label, cmd, th):
    return (f'<rect x="{x}" y="{y-8}" width="7" height="7" fill="{th["acc"]}"/>'
            f'<text x="{x+14}" y="{y}" font-size="12" font-weight="700" fill="{th["ink"]}">{label}'
            f'<tspan fill="{th["mute"]}" font-weight="400" font-size="11">  {escape(cmd)}</tspan></text>')

# ---------------------------------------------------------------- kartalar
def face_cells():
    from PIL import Image, ImageFilter, ImageOps
    im = ImageOps.exif_transpose(Image.open(ROOT / "face.jpg")).convert("RGB")
    n = 44
    sm = im.resize((n, n), Image.LANCZOS)
    hsv = sm.convert("HSV")
    gray = ImageOps.equalize(ImageOps.autocontrast(im.convert("L"), cutoff=2)).resize((n, n), Image.LANCZOS)
    keep = []
    for yy in range(n):
        for xx in range(n):
            r, g, b = sm.getpixel((xx, yy))
            _, s, v = hsv.getpixel((xx, yy))
            sky = v > 140 and s < 70 and b >= r - 10      # och, rangsiz, ko'kish — osmon va shoxlar
            nx, ny = (xx - n * .5) / (n * .36), (yy - n * .5) / (n * .46)
            head = nx * nx + ny * ny <= 1 or yy > n * .72  # bosh ovali + yelka
            if not sky and head:
                keep.append((xx, yy))
    vals = sorted(gray.getpixel(c) for c in keep)
    lo, hi = vals[len(vals) // 20], vals[-len(vals) // 20]
    cells = []
    for xx, yy in keep:
        t = (gray.getpixel((xx, yy)) - lo) / max(1, hi - lo)
        t = max(0, min(1, t)) ** .8
        cells.append((xx, yy, min(4, int(t * 5))))
    return n, cells


def hero(th, d):
    h = 250
    cs = 5
    n, cells = face_cells()
    fx, fy = 24, 16
    parts = [grid_bg(fx, fy, n, n, cs, th, "fg")]
    rnd = random.Random(7)
    for xx, yy, lv in cells:  # pastdan yuqoriga, ozgina tasodif bilan quriladi
        delay = (n - yy) / n * 1.6 + rnd.random() * .25
        parts.append(f'<rect class="c" x="{fx+xx*cs}" y="{fy+yy*cs}" width="{cs-1.5}" height="{cs-1.5}" rx="1" '
                     f'fill="{th["lv"][lv]}" style="animation-delay:{delay:.2f}s"/>')
    # ism — katta piksel harflar
    word, ls = "BILOL", 11
    nx, ny = 278, 34
    cols = len(word) * 6 - 1
    parts.append(grid_bg(nx - ls, ny - ls, cols + 2, 9, ls, th, "ng"))
    for i, ch in enumerate(word):
        for ry, row in enumerate(FONT[ch]):
            for rx, bit in enumerate(row):
                if bit == "1":
                    cx = i * 6 + rx
                    delay = .3 + cx * .045 + ry * .02
                    parts.append(f'<rect class="c" x="{nx+cx*ls}" y="{ny+ry*ls}" width="{ls-2}" height="{ls-2}" rx="1.5" '
                                 f'fill="{th["acc"]}" style="animation-delay:{delay:.2f}s"/>')
    ty = ny + 9 * ls + 22
    parts.append(f'<text class="t" x="{nx-ls}" y="{ty}" font-size="14" font-weight="700" fill="{th["ink"]}" '
                 f'style="animation-delay:1.6s">Full-stack dasturchi · Bilols AI yaratuvchisi</text>')
    parts.append(f'<g class="t" style="animation-delay:1.9s"><rect x="{nx-ls}" y="{ty+12}" width="6" height="6" fill="{th["acc"]}"/>'
                 f'<text x="{nx-ls+12}" y="{ty+18}" font-size="11" fill="{th["mute"]}">O\'zbekiston · o\'zbek tilidagi sun\'iy intellekt: sayt, Android ilova, Telegram bot</text></g>')
    return svg(W, h, "".join(parts), th)


def about(th, d):
    log = d["log"][:7]
    h = 50 + len(log) * 26 + 12
    p = [head(24, 30, "about", "git log --graph", th)]
    x = 34
    p.append(f'<line x1="{x}" y1="52" x2="{x}" y2="{h-26}" stroke="{th["acc"]}" stroke-width="2" opacity=".6"/>')
    for i, c in enumerate(log):
        y = 58 + i * 26
        dl = .4 + i * .22
        msg = c["msg"] if len(c["msg"]) <= 70 else c["msg"][:68] + "…"
        headtag = f'<tspan fill="{th["acc"]}" font-weight="700">(HEAD → main) </tspan>' if i == 0 else ""
        p.append(f'<g class="t" style="animation-delay:{dl:.2f}s">'
                 f'<circle cx="{x}" cy="{y-4}" r="4.5" fill="{th["card"]}" stroke="{th["acc"]}" stroke-width="2"/>'
                 f'<text x="{x+16}" y="{y}" font-size="11.5" fill="{th["ink"]}">'
                 f'<tspan fill="{th["acc"]}">{c["sha"]}</tspan>  {headtag}{escape(msg)}</text>'
                 f'<text x="{W-24}" y="{y}" font-size="10.5" fill="{th["mute"]}" text-anchor="end">{c["repo"]} · {c["date"][5:]}</text></g>')
    return svg(W, h, "".join(p), th)


STACK = [("Py", "Python"), ("JS", "JavaScript"), ("</>", "HTML/CSS"), ("Jv", "Java"),
         ("Rs", "Rust·Tauri"), ("SQL", "SQLite"), ("TG", "Telegram"), ("▲", "Vercel"), ("R", "Render")]


def stack(th, d):
    h = 150
    p = [head(24, 30, "stack", f"ls ~/stack | wc -l  {len(STACK)}", th)]
    tw, gap = 80, 8
    x0 = (W - (len(STACK) * tw + (len(STACK) - 1) * gap)) / 2
    for i, (g, name) in enumerate(STACK):
        x = x0 + i * (tw + gap)
        p.append(f'<g class="t" style="animation-delay:{.3 + i * .12:.2f}s">'
                 f'<rect x="{x}" y="48" width="{tw}" height="84" rx="8" fill="{th["bg"]}" stroke="{th["line"]}"/>'
                 f'<rect x="{x+tw/2-17}" y="60" width="34" height="34" rx="6" fill="{th["acc"]}"/>'
                 f'<text x="{x+tw/2}" y="82" font-size="13" font-weight="700" fill="#fff" text-anchor="middle">{escape(g)}</text>'
                 f'<text x="{x+tw/2}" y="118" font-size="10.5" fill="{th["ink"]}" text-anchor="middle">{escape(name)}</text></g>')
    return svg(W, h, "".join(p), th)


def stats(th, d):
    days = (dt.date.fromisoformat(d["updated"]) - dt.date.fromisoformat(d["since"])).days
    items = [(f'{d["loc"]:,}'.replace(",", " "), "qator kod"), (f'{d["commits"]:,}'.replace(",", " "), "commit"),
             (str(d["repos"]), "loyiha"), (str(days), "kun kod yozildi")]
    h = 150
    p = [head(24, 30, "stats", "cloc ~/bilolsai", th)]
    cw = (W - 48 - 3 * 12) / 4
    for i, (num, lab) in enumerate(items):
        x = 24 + i * (cw + 12)
        p.append(f'<g class="t" style="animation-delay:{.3 + i * .2:.2f}s">'
                 f'<rect x="{x}" y="48" width="{cw}" height="84" rx="8" fill="{th["bg"]}" stroke="{th["line"]}"/>'
                 f'<text x="{x+16}" y="92" font-size="28" font-weight="800" fill="{th["acc"]}">{num}</text>'
                 f'<text x="{x+16}" y="116" font-size="11" fill="{th["mute"]}">{lab}</text></g>')
    p.append(f'<text x="{W-24}" y="30" font-size="10" fill="{th["mute"]}" text-anchor="end">yangilandi: {d["updated"]}</text>')
    return svg(W, h, "".join(p), th)


def main():
    d = load()
    OUT.mkdir(exist_ok=True)
    for name, fn in [("hero", hero), ("about", about), ("stack", stack), ("stats", stats)]:
        for t, th in THEMES.items():
            (OUT / f"{name}-{t}.svg").write_text(fn(th, d))
    print("tayyor:", d["loc"], "qator,", d["commits"], "commit")


if __name__ == "__main__":
    main()
