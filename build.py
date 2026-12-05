#!/usr/bin/env python3
"""Build the Porchlight static site: data/stories/*.json + templates/ + static/ -> public/."""
import datetime as dt
import glob
import html
import json
import math
import os
import re
import shutil
import sys
from email.utils import format_datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "public")
BASE = "https://porchlight-stories-qqj1.onrender.com"
PAGE_SIZE = 12
MID_WIDGET, END_WIDGET = "2145883", ""   # end-of-story slot is off while the working widget sits at the top
POPUP_WIDGET = "2145872"   # pop-up / toaster widget, once per story page
HEADER_WIDGET = "2145871"  # top-of-article ad (the widget that currently fills)

esc = html.escape


def ad(widget):
    return ('<aside class="story-ad" aria-label="Advertisement"><div class="ad-label">Advertisement</div>'
            f'<div data-type="_mgwidget" data-widget-id="{widget}"></div>'
            '<script>(function(w,q){w[q]=w[q]||[];w[q].push(["_mgc.load"])})(window,"_mgq");</script></aside>')


def popup(widget):
    return (f'<div data-type="_mgwidget" data-widget-id="{widget}"></div>'
            '<script>(function(w,q){w[q]=w[q]||[];w[q].push(["_mgc.load"])})(window,"_mgq");</script>')


def long_date(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def img_attr(url):
    return esc(url, quote=False)


def absurl(url):
    return BASE + url if url.startswith("/") else url


def card(s):
    t, u = esc(s["title"]), "/stories/" + s["slug"]
    return (f'<article class="card" data-index="{s["index"]}"><div class="card-img"><a href="{u}" aria-label="Read {t}">'
            f'<img src="{img_attr(s.get("thumb") or s["image"])}" alt="{esc(s["alt"])}" loading="lazy" decoding="async" width="800" height="450"></a>'
            f'<button class="mark" data-bookmark="{s["index"]}" data-title="{t}" aria-label="Save {t}" aria-pressed="false">♡</button></div>'
            f'<div class="meta">{esc(s["category"])} · {s["minutes"]} min read</div><h3><a href="{u}">{t}</a></h3>'
            f'<p>{esc(s["summary"])}</p><div class="story-date">{long_date(s["date"])} · Original fiction</div>'
            f'<a class="read" href="{u}">Settle into this story →</a></article>')


def grid(stories):
    return '<div class="grid">' + "".join(card(s) for s in stories) + "</div>"


def itemlist(stories):
    items = ",".join(
        '{"@type":"ListItem","position":%d,"url":"%s/stories/%s","name":%s}' % (i, BASE, s["slug"], json.dumps(s["title"], ensure_ascii=False))
        for i, s in enumerate(stories, 1))
    return '"itemListElement":[' + items + "]"


def write(path, text):
    f = os.path.join(OUT, path.strip("/"), "index.html") if not path.endswith((".xml", ".json", ".txt")) else os.path.join(OUT, path.lstrip("/"))
    os.makedirs(os.path.dirname(f), exist_ok=True)
    open(f, "w", encoding="utf-8").write(text)


def split_body(body):
    paras = re.findall(r"<p>.*?</p>", body, flags=re.S)
    if "".join(paras) != body.strip():
        return None, paras
    return True, paras


def story_body(body):
    ok, paras = split_body(body)
    if not ok:
        return body
    n = len(paras)
    pos = max(6, round(n * 0.45))
    if pos >= n:
        return body
    return "".join(paras[:pos]) + ad(MID_WIDGET) + "".join(paras[pos:])


def head(title, desc, path, image, typ, extra_ld, extra_meta=""):
    url = BASE + path
    t = esc(title)
    d = esc(desc)
    im = img_attr(absurl(image))
    return (
        '<!doctype html><html lang="en-US"><head><meta charset="utf-8">'
        '<script src="https://jsc.adskeeper.com/site/1125083.js" async></script>'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{t}</title><meta name="description" content="{d}">'
        '<meta name="robots" content="index,follow,max-image-preview:large">'
        f'<link rel="canonical" href="{url}">'
        '<link rel="stylesheet" href="/assets/style.css?v=20261203-ad-cap">'
        '<link rel="icon" type="image/svg+xml" href="/favicon.svg">'
        '<link rel="alternate" type="application/rss+xml" title="The Porchlight — New stories" href="/feed.xml">'
        f'<meta property="og:site_name" content="The Porchlight"><meta property="og:locale" content="en_US">'
        f'<meta property="og:type" content="{typ}"><meta property="og:title" content="{t}">'
        f'<meta property="og:description" content="{d}"><meta property="og:url" content="{url}">'
        f'<meta property="og:image" content="{im}"><meta name="twitter:card" content="summary_large_image">'
        f'<meta name="twitter:title" content="{t}"><meta name="twitter:description" content="{d}">'
        f'<meta name="twitter:image" content="{im}">{extra_meta}'
        '<script type="application/ld+json">' + extra_ld + "</script></head>"
    )


def ld_base(extra):
    org = '{"@type":"Organization","@id":"%s/#publisher","name":"The Porchlight","url":"%s/"}' % (BASE, BASE)
    web = '{"@type":"WebSite","@id":"%s/#website","name":"The Porchlight","url":"%s/","inLanguage":"en-US"}' % (BASE, BASE)
    return '{"@context":"https://schema.org","@graph":[' + org + "," + web + "," + extra + "]}"


def chrome_top():
    return ('<body><a class="skip" href="#content">Skip to content</a><header><a class="logo" href="/">The Porchlight<span> ✳</span></a>'
            '<nav aria-label="Main navigation"><a href="/stories">The story shelf</a><a href="/about">Our little corner</a>'
            '<a class="save-nav" href="/saved">♡ Saved stories</a></nav></header>'
            '<div class="mobile-nav"><a href="/stories">Stories</a><a href="/about">About</a><a href="/saved">Saved</a></div>\n')


FOOTER = ('<footer><div class="footer-inner"><div><a class="logo" style="font-size:23px" href="/">The Porchlight ✳</a>'
          '<p>Original fiction, thoughtfully made for unhurried reading.<br>AI-assisted stories. Characters and events are imagined.</p></div>'
          '<div class="footer-links"><a href="/about">About</a><a href="/contact">Contact</a><a href="/privacy">Privacy &amp; cookies</a>'
          '<a href="/editorial">Editorial &amp; AI policy</a><a href="/terms">Terms</a><a href="/feed.xml">RSS feed</a></div></div></footer>'
          '<aside id="consent" class="consent" aria-label="Privacy choices" hidden><p>May we use optional analytics? Analytics helps us '
          'understand readership. Reading works without it. <a href="/privacy">Read our privacy notice</a>.</p><div class="consent-actions">'
          '<button data-consent="none">Reject optional</button><button data-consent="analytics">Accept analytics</button></div></aside>'
          '<script type="application/json" id="site-config">{"ga4":"G-1C9RG9V9MK","gtm":"GTM-T8RV9MVK"}</script><script src="/assets/site.js" defer></script></body></html>')


def story_page(s, others, cats):
    url = "/stories/" + s["slug"]
    t = esc(s["title"])
    cat = cats[s["category_slug"]]
    full = BASE + url
    ld = ('{"@type":["Article","ShortStory"],"@id":"%s#story","headline":%s,"name":%s,"description":%s,"url":"%s","mainEntityOfPage":"%s",'
          '"datePublished":"%s","dateModified":"%s","inLanguage":"en-US","genre":%s,"isAccessibleForFree":true,"wordCount":%d,'
          '"author":{"@id":"%s/#publisher"},"publisher":{"@id":"%s/#publisher"},"image":[%s],"creativeWorkStatus":"Fiction"}') % (
        full, *(json.dumps(x, ensure_ascii=False) for x in (s["title"], s["title"], s["summary"])), full, full,
        s["date"], s["date"], json.dumps(s["category"]), s["words"], BASE, BASE, json.dumps(absurl(s["image"])))
    bc = ('{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"Home","item":"%s/"},'
          '{"@type":"ListItem","position":2,"name":%s,"item":"%s/categories/%s"},{"@type":"ListItem","position":3,"name":%s,"item":"%s"}]}') % (
        BASE, json.dumps(cat["h1"], ensure_ascii=False), BASE, cat["slug"], json.dumps(s["title"], ensure_ascii=False), full)
    h = head(f'{s["title"]} | The Porchlight', s["summary"], url, s["image"], "article", ld_base(ld + "," + bc))
    share_url = esc(full)
    import urllib.parse as up
    q = lambda x: up.quote(x, safe="")
    excerpt = f'“{s["title"]}” — {s["summary"]} Read this original story at The Porchlight: {full}'
    body = (
        chrome_top() + '<div id="progress" class="progress" aria-hidden="true"></div>' + f'<main id="content"><div><div class="crumbs"><a href="/">Home</a>  / <a href="/stories">Stories</a> / '
        f'<a href="/categories/{cat["slug"]}">{esc(s["category"])}</a> / {t}</div></div>'
        f'<article class="article-layout" data-story-index="{s["index"]}"><div class="eyebrow">{esc(s["category"])} · Original fiction</div>'
        f'<h1>{t}</h1><p class="intro">{esc(s["summary"])}</p>'
        f'<p class="article-meta">By The Porchlight · AI-assisted fiction<br><time datetime="{s["date"]}">{long_date(s["date"])}</time> · {s["minutes"]}-minute read</p>'
        '<div class="reader-tools" aria-label="Reading controls"><button id="smaller" aria-label="Decrease text size">A−</button>'
        '<button id="larger" aria-label="Increase text size">A+</button><button id="theme" aria-label="Toggle evening reading colors">☾ Evening mode</button>'
        f'<button data-bookmark="{s["index"]}" data-title="{t}" data-full aria-pressed="false">♡ Save story</button><button id="resume" hidden>Resume reading</button></div>'
        '<p class="disclosure">A work of fiction. This story was created with AI assistance. Characters and events are imagined. '
        '<a href="/editorial">Our editorial approach</a>.</p>' +
        (ad(HEADER_WIDGET) if HEADER_WIDGET else "") + f'<img class="article-picture" src="{img_attr(s["image"])}" alt="{esc(s["alt"])}" width="1600" height="900" decoding="async">'
        f'<div class="prose">{story_body(s["body"])}</div>' + (ad(END_WIDGET) if END_WIDGET else "") + popup(POPUP_WIDGET) +
        '<div class="story-end">The end. Thank you for spending a little time with us.</div>'
        '<div class="share" aria-label="Share this story"><button id="native-share">Share story</button>'
        f'<button data-copy="{share_url}">Copy link</button>'
        f'<a href="https://www.facebook.com/sharer/sharer.php?u={q(full)}" target="_blank" rel="noopener noreferrer">Facebook</a>'
        f'<a href="https://www.pinterest.com/pin/create/button/?url={q(full)}&media={q(absurl(s["image"]))}&description={q(s["title"] + " — " + s["summary"])}" target="_blank" rel="noopener noreferrer">Pinterest</a>'
        f'<button data-copy="{esc(excerpt)}">Copy story excerpt</button><span id="share-status" class="share-status" role="status"></span></div>'
        f'<p class="note">Found an issue or want to share a thought? <a href="/contact?story={q(url)}">Contact the publisher</a>.</p></article>'
        '<section class="related"><div class="eyebrow">There’s another story waiting</div><h2>Stay a little longer.</h2>'
        + grid(others) + '</section><section class="follow"><div class="eyebrow">A little light in your day</div><h2>Keep a place on the porch.</h2>'
        '<p>Bookmark The Porchlight or follow the free RSS feed to find new stories.</p><a class="read" href="/feed.xml">Follow new stories with RSS →</a></section></main>'
        + FOOTER)
    return h + body


def pagination(page, pages, base="/stories"):
    if pages <= 1:
        return ""
    link = lambda n: base if n == 1 else f"{base}/page/{n}/"
    parts = [f'<span>Page {page} of {pages}</span>']
    if page > 1:
        parts.append(f'<a rel="prev" href="{link(page - 1)}">← Previous</a>')
    if page < pages:
        parts.append(f'<a rel="next" href="{link(page + 1)}">Next →</a>')
    return '<nav class="pagination" aria-label="Story pages">' + "".join(parts) + "</nav>"


def retarget(tpl, path, title=None):
    """Point canonical/og:url (and optionally title) of a template page at `path`."""
    url = BASE + path
    tpl = re.sub(r'(<link rel="canonical" href=")[^"]*', r"\g<1>" + url, tpl)
    tpl = re.sub(r'(<meta property="og:url" content=")[^"]*', r"\g<1>" + url, tpl)
    if title:
        tpl = re.sub(r"<title>.*?</title>", "<title>" + esc(title) + "</title>", tpl)
        tpl = re.sub(r'(<meta property="og:title" content=")[^"]*', r"\g<1>" + esc(title), tpl)
        tpl = re.sub(r'(<meta name="twitter:title" content=")[^"]*', r"\g<1>" + esc(title), tpl)
    return tpl


def set_images(tpl, image):
    im = img_attr(absurl(image))
    tpl = re.sub(r'(<meta property="og:image" content=")[^"]*', lambda m: m.group(1) + im, tpl)
    tpl = re.sub(r'(<meta name="twitter:image" content=")[^"]*', lambda m: m.group(1) + im, tpl)
    return tpl


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(ROOT, "static"), OUT)
    cats = json.load(open(os.path.join(ROOT, "data", "categories.json"), encoding="utf-8"))
    stories = [json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(ROOT, "data", "stories", "*.json"))]
    stories.sort(key=lambda s: (s["date"], email_ts(s["pubdate"]) if s["pubdate"] else 0, s["index"]), reverse=True)

    # story pages
    for s in stories:
        others = [o for o in stories if o["slug"] != s["slug"]][:3]
        write("/stories/" + s["slug"], story_page(s, others, cats))

    tpl = {n: open(os.path.join(ROOT, "templates", n + ".html"), encoding="utf-8").read() for n in ("home", "stories", "category")}
    pages = max(1, math.ceil(len(stories) / PAGE_SIZE))

    # home (page 1 only)
    home = tpl["home"].replace("{{GRID}}", grid(stories[:PAGE_SIZE])).replace("{{PAGINATION}}", pagination(1, pages))
    home = re.sub(r'(<a class="primary" href=")/stories/[^"]*(">Read our featured story)', r"\g<1>/stories/" + "the-letter-in-the-blue-cookie-tin" + r"\2", home)
    write("/", home)

    # story shelf pages (+ client-side search)
    for p in range(1, pages + 1):
        chunk = stories[(p - 1) * PAGE_SIZE: p * PAGE_SIZE]
        path = "/stories" if p == 1 else f"/stories/page/{p}"
        page = tpl["stories"].replace("{{GRID}}", grid(chunk)).replace("{{PAGINATION}}", pagination(p, pages))
        page = re.sub(r'"itemListElement":\[.*?\]\}', lambda m: itemlist(chunk) + "}", page, count=1, flags=re.S)
        page = page.replace("</body>", '<script src="/assets/search.js" defer></script></body>')
        if p > 1:
            page = retarget(page, path, f"The story shelf — page {p} | The Porchlight")
            page = page.replace('<meta name="robots" content="index,follow,max-image-preview:large">',
                                '<meta name="robots" content="noindex,follow">')
        write(path, page)

    # saved stories page (all cards, filtered client-side by site.js)
    saved = tpl["stories"].replace("{{GRID}}", grid(stories)).replace("{{PAGINATION}}", "")
    saved = saved.replace('<main id="content" >', '<main id="content" data-saved-page>')
    saved = re.sub(r"<h1>The story shelf</h1><p>[^<]*</p>",
                   "<h1>Your saved stories</h1><p>Stories you save are kept privately in this browser.</p>", saved)
    saved = saved.replace('<div class="grid">', '<p id="saved-empty" hidden>You haven’t saved any stories yet. Tap the ♡ on a story to keep it here.</p><div class="grid">', 1)
    saved = retarget(saved, "/saved", "Saved stories | The Porchlight")
    saved = saved.replace('<meta name="robots" content="index,follow,max-image-preview:large">', '<meta name="robots" content="noindex,follow">')
    write("/saved", saved)

    # categories
    for slug, c in cats.items():
        chunk = [s for s in stories if s["category_slug"] == slug]
        page = tpl["category"].replace("{{GRID}}", grid(chunk))
        page = retarget(page, "/categories/" + slug, c["h1"] + " | The Porchlight")
        page = re.sub(r"(<h1>).*?(</h1><p>).*?(</p></section><section id=\"stories\">)",
                      lambda m: m.group(1) + esc(c["h1"]) + m.group(2) + esc(c["intro"]) + m.group(3), page, count=1, flags=re.S)
        page = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + esc(c["intro"]), page)
        page = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda m: m.group(1) + esc(c["intro"]), page)
        page = re.sub(r'(<meta name="twitter:description" content=")[^"]*', lambda m: m.group(1) + esc(c["intro"]), page)
        page = re.sub(r"(<div class=\"crumbs\"><a href=\"/\">Home</a>  / ).*?(</div>)", lambda m: m.group(1) + esc(c["name"]) + m.group(2), page, count=1)
        page = re.sub(r'(class="filter )(active)?(" href="/categories/%s">)' % slug, r"\1active\3", page)
        for other in cats:
            if other != slug:
                page = re.sub(r'class="filter active" href="/categories/%s"' % other, 'class="filter " href="/categories/%s"' % other, page)
        page = re.sub(r'"itemListElement":\[.*?\]\}', lambda m: itemlist(chunk) + "}", page, count=1, flags=re.S)
        if chunk:
            page = set_images(page, chunk[0]["image"])
        write("/categories/" + slug, page)

    # search index
    write("/search.json", json.dumps([{"t": s["title"], "u": "/stories/" + s["slug"], "c": s["category"], "s": s["summary"]} for s in stories],
                                     ensure_ascii=False))

    # feed
    items = ""
    for s in stories:
        pub = s["pubdate"] or format_datetime(dt.datetime.fromisoformat(s["date"] + "T08:00:00+00:00"), usegmt=True)
        items += (f'<item><title>{esc(s["title"])}</title><link>{BASE}/stories/{s["slug"]}</link>'
                  f'<guid isPermaLink="true">{BASE}/stories/{s["slug"]}</guid><description>{esc(s["summary"])} Original AI-assisted fiction.</description>'
                  f'<category>{esc(s["category"])}</category><pubDate>{pub}</pubDate></item>')
    write("/feed.xml", '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
          f'<title>The Porchlight — Original Stories</title><link>{BASE}/</link><description>Heartwarming fiction about family, friendship, and second chances.</description>'
          f'<language>en-US</language><atom:link href="{BASE}/feed.xml" rel="self" type="application/rss+xml"/>{items}</channel></rss>')

    # sitemap
    locs = ["/", "/stories"] + ["/categories/" + c for c in cats] + ["/about", "/contact", "/privacy", "/editorial", "/terms"] + ["/stories/" + s["slug"] for s in stories]
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{BASE}{l}</loc></url>" for l in locs) + "</urlset>")
    # every story page must carry the ad loader (head) and both in-article widgets
    for s in stories:
        pg = open(os.path.join(OUT, "stories", s["slug"], "index.html"), encoding="utf-8").read()
        need = ["jsc.adskeeper.com/site/1125083.js"] + ['data-widget-id="%s"' % w for w in (MID_WIDGET, END_WIDGET, POPUP_WIDGET, HEADER_WIDGET) if w]
        missing = [n for n in need if n not in pg]
        if missing:
            raise SystemExit("ads missing on %s: %s" % (s["slug"], missing))
    print(f"built {len(stories)} stories, {pages} shelf pages -> {OUT}")


def email_ts(s):
    from email.utils import parsedate_to_datetime
    try:
        return parsedate_to_datetime(s).timestamp()
    except Exception:
        return 0


if __name__ == "__main__":
    main()
