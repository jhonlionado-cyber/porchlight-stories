"""One-off: turn the mirrored ChatGPT pages in public/ into data/stories/*.json
and move the static pages/assets into static/."""
import glob, html, json, os, re, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, "public")
DATA = os.path.join(ROOT, "data", "stories")
STATIC = os.path.join(ROOT, "static")
os.makedirs(DATA, exist_ok=True)

stories = []
for f in sorted(glob.glob(os.path.join(PUB, "stories", "*", "index.html"))):
    slug = f.split(os.sep)[-2]
    h = open(f, encoding="utf-8").read()
    g = lambda pat, flags=0: re.search(pat, h, flags)
    cat_name, _ = re.search(r'class="eyebrow">([^<]*?) · Original fiction<', h).group(1), None
    title = html.unescape(re.search(r"<h1>(.*?)</h1>", h).group(1))
    summary = html.unescape(re.search(r'<p class="intro">(.*?)</p>', h).group(1))
    date = re.search(r'<time datetime="([\d-]+)">', h).group(1)
    minutes = int(re.search(r"(\d+)-minute read", h).group(1))
    img = html.unescape(re.search(r'class="article-picture" src="([^"]+)"', h).group(1))
    alt = html.unescape(re.search(r'class="article-picture" src="[^"]+" alt="([^"]*)"', h).group(1))
    idx = int(re.search(r'data-story-index="(\d+)"', h).group(1))
    prose = re.search(r'<div class="prose">(.*?)</div><aside class="story-ad"', h, re.S)
    body = prose.group(1)
    body = re.sub(r'<aside class="story-ad".*?</aside>', "", body, flags=re.S)
    words = int(re.search(r'"wordCount":(\d+)', h).group(1))
    stories.append(dict(index=idx, slug=slug, title=title, category=cat_name,
                        category_slug=cat_name.lower().replace(" ", "-"),
                        summary=summary, date=date, minutes=minutes, image=img, alt=alt,
                        words=words, body=body))
for s in stories:
    json.dump(s, open(os.path.join(DATA, s["slug"] + ".json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

# category metadata
cats = {}
for f in glob.glob(os.path.join(PUB, "categories", "*", "index.html")):
    slug = f.split(os.sep)[-2]
    h = open(f, encoding="utf-8").read()
    cats[slug] = dict(
        slug=slug,
        name=re.search(r'class="filter active" href="/categories/[^"]+">([^<]+)<', h).group(1),
        h1=html.unescape(re.search(r"<h1>(.*?)</h1>", h).group(1)),
        intro=html.unescape(re.search(r'</h1><p>([^<]*)</p></section><section id="stories"', h).group(1)),
    )
json.dump(cats, open(os.path.join(ROOT, "data", "categories.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# static pages + assets -> static/
for rel in ["assets", "favicon.svg", "robots.txt", "about", "contact", "privacy", "editorial", "terms"]:
    src = os.path.join(PUB, rel)
    dst = os.path.join(STATIC, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.isdir(src):
        shutil.copytree(src, dst, dirs_exist_ok=True)
    elif os.path.exists(src):
        shutil.copy(src, dst)
print(len(stories), "stories;", cats.keys())
