"""첫 페이지와 중간 디렉토리 페이지의 지도(_map.qmd)가 그릴 디렉토리 트리를 만든다: docs/mindmap.json.

_quarto.yml의 project.post-render로 렌더가 끝날 때마다 돈다(직접 실행해도 된다).
카드 페이지 목록(listings.json: 카드 페이지 → 그 페이지의 카드)으로 트리를 세우고,
각 페이지의 제목은 렌더된 HTML의 <title>에서, 미리보기(썸네일 · 요약 · 인용 · 읽는 시간)는
카드 페이지에 그려진 카드에서 읽는다. search.json(20 MB 넘음)은 쓰지 않는다.
"""
import html, json, os, posixpath, re, sys
from urllib.parse import unquote, quote

out = os.environ.get("QUARTO_PROJECT_OUTPUT_DIR") or "docs"
if not os.path.isabs(out):
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), out)
SUFFIX = " – shsha0110.github.io"

def title_of(href):
    path = os.path.join(out, unquote(href).lstrip("/"))
    try:
        with open(path, encoding="utf-8") as f:
            head = f.read(20000)
    except OSError:
        return None
    m = re.search(r"<title>(.*?)</title>", head, re.S)
    t = html.unescape(m.group(1)).strip() if m else ""
    if t.endswith(SUFFIX):
        t = t[: -len(SUFFIX)]
    return t.replace("\\.", ".")

def key(href):  # "/posts/Causality/books/index.html" → "posts/Causality/books/"
    return unquote(href).lstrip("/").removesuffix("index.html")

try:
    with open(os.path.join(out, "listings.json"), encoding="utf-8") as f:
        listings = {l["listing"]: l["items"] for l in json.load(f)}
except OSError:
    sys.exit(0)  # 첫 렌더 등으로 아직 없으면 건너뛴다

CARD = re.compile(r'<div class="g-col-1" data-index="\d+"(?P<attrs>[^>]*)>\s*<a href="(?P<href>[^"]+)"(?P<body>.*?)</a>\s*</div>', re.S)
def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
cards = {}
def read_cards(listing):  # 카드 페이지에 그려진 카드: 썸네일 · 요약 · 인용 · 읽는 시간
    page = os.path.join(out, unquote(listing).lstrip("/"))
    try:
        with open(page, encoding="utf-8") as f:
            src = f.read()
    except OSError:
        return
    base = posixpath.dirname(unquote(listing))
    for m in CARD.finditer(src):
        body, info = m.group("body"), {}
        tgt = posixpath.normpath(posixpath.join(base, unquote(m.group("href"))))
        img = re.search(r'<img\b[^>]*?\ssrc="([^"]+)"', body)  # image:를 직접 적은 포스트는 src 앞에 loading="lazy"가 온다
        if img and not img.group(1).startswith(("http:", "https:", "data:")):
            info["i"] = quote(posixpath.normpath(posixpath.join(base, unquote(img.group(1)))))
        d = re.search(r'listing-description[^>]*>(.*?)</div>', body, re.S)
        if d and text(d.group(1)):
            t = text(d.group(1)); info["d"] = t if len(t) <= 180 else t[:179].rstrip() + "…"
        s = re.search(r'listing-subtitle[^>]*>(.*?)</div>', body, re.S)
        if s and text(s.group(1)):
            info["s"] = text(s.group(1))
        mins = re.search(r'data-listing-reading-time-sort="(\d+)"', m.group("attrs"))
        if mins and int(mins.group(1)) > 0:
            info["m"] = int(mins.group(1))
        cards[key(tgt)] = info
for l in listings:
    read_cards(l)

def build(href, seen):
    """디렉토리(카드 페이지)만 담는다. 포스트를 바로 담은 디렉토리는 g(go)=1: 지도에서 누르면 그 카드 페이지로 간다."""
    node = {"k": key(href), "t": title_of(href) or key(href)}
    info = cards.get(node["k"], {})
    if info.get("s"):
        node["s"] = info["s"]
    items = [h for h in listings.get(href, []) if title_of(h) is not None] if href not in seen else []
    dirs = [h for h in items if h in listings]
    node["n"] = sum(1 for h in items if h not in listings)  # 바로 아래 포스트 수
    kids = [build(h, seen | {href}) for h in dirs]
    node["n"] += sum(k["n"] for k in kids) if not node["n"] else 0
    if node["n"] and any(h not in listings for h in items):
        node["g"] = 1  # 포스트를 담은 디렉토리: 하위 디렉토리가 섞여 있어도(Optimization) 카드 페이지로 간다
        # 지도 검색용 포스트 [제목, 주소]: 검색하면 맞는 포스트가 이 디렉토리 아래 노드로 펼쳐진다
        node["p"] = [[title_of(h), key(h)] for h in items if h not in listings] + [t for k in kids for t in k.get("p", [])]
        node["n"] = len(items) - len(dirs) + sum(k["n"] for k in kids)
    elif kids:
        node["c"] = kids
    return node

root = build("/index.html", frozenset())
root["t"] = "shsha0110"
with open(os.path.join(out, "mindmap.json"), "w", encoding="utf-8") as f:
    json.dump(root, f, ensure_ascii=False, separators=(",", ":"))
# 포스트 카드(썸네일 · 요약 · 인용 · 읽는 시간): 검색으로 펼친 포스트에 마우스를 올리면 지도가 이때 처음 받아 온다
posts = {}
def collect(n):
    for t in n.get("p", []):
        posts[t[1]] = cards.get(t[1], {})
    for c in n.get("c", []):
        collect(c)
collect(root)
with open(os.path.join(out, "mindmap-cards.json"), "w", encoding="utf-8") as f:
    json.dump(posts, f, ensure_ascii=False, separators=(",", ":"))
