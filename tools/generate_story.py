#!/usr/bin/env python3
"""Write one new Porchlight story with the Anthropic API and save it to data/stories/.

Usage:  ANTHROPIC_API_KEY=... python tools/generate_story.py [--dry-run]
--dry-run writes a stub story (no API call) so the pipeline can be tested.
"""
import datetime as dt
import glob
import html
import json
import os
import re
import sys
from email.utils import format_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "stories")
MODEL = os.environ.get("STORY_MODEL", "claude-sonnet-5-5")
CATEGORY_IMAGES = {  # same cover photos the site has always used, per category
    "Family": ("https://images.unsplash.com/photo-1455390582262-044cdead277a?auto=format&fit=crop&w=800&q=85",
               "Handwritten pages and a pen on a wooden table"),
    "Friendship": ("https://images.unsplash.com/photo-1442512595331-e89e73853f31?auto=format&fit=crop&w=800&q=85",
                   "A warm cup of coffee on a café table"),
    "Second chances": ("https://images.unsplash.com/photo-1416879595882-3373a0480b5b?auto=format&fit=crop&w=800&q=85",
                       "Green plants and gardening tools ready for spring"),
}

PROMPT = """You are the fiction writer for "The Porchlight", a website of warm, original short stories for women over 55 in the United States.

Write ONE new story of 1,450 to 1,650 words.
Category: {category}.
Style: gentle, emotionally true, small-town or everyday American settings, a quiet emotional turn, a hopeful ending that leaves "a little light on". Mostly dialogue and concrete detail, no sermonizing, nothing violent, sexual, political or medical-advice. Use curly quotation marks for dialogue. Names, places and events must be invented.
Avoid the titles, characters and plots of these existing stories:
{existing}

Return ONLY a JSON object, no markdown fences, with exactly these keys:
"title": 3-8 words, no colon,
"summary": one or two sentences (max 230 characters) that tease the story without spoiling the ending,
"paragraphs": a list of 40-60 strings, each one paragraph of the story (no headings, no title repeated inside)."""


def load_stories():
    return [json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(DATA, "*.json"))]


def slugify(t):
    s = re.sub(r"[^a-z0-9]+", "-", t.lower().replace("’", "").replace("'", "")).strip("-")
    return s


def pick_category(stories):
    counts = {c: 0 for c in CATEGORY_IMAGES}
    for s in sorted(stories, key=lambda x: x["index"])[-9:]:
        counts[s["category"]] = counts.get(s["category"], 0) + 1
    return min(counts, key=lambda c: counts[c])


def validate(obj, stories):
    problems = []
    title = obj.get("title", "").strip()
    summary = obj.get("summary", "").strip()
    paras = [p.strip() for p in obj.get("paragraphs", []) if isinstance(p, str) and p.strip()]
    words = sum(len(p.split()) for p in paras)
    if not 3 <= len(title.split()) <= 9 or ":" in title:
        problems.append("bad title")
    if slugify(title) in {s["slug"] for s in stories} or title.lower() in {s["title"].lower() for s in stories}:
        problems.append("duplicate title")
    if not 40 <= len(summary) <= 260:
        problems.append("bad summary length")
    if not 1300 <= words <= 1900:
        problems.append(f"word count {words}")
    if len(paras) < 25:
        problems.append("too few paragraphs")
    text = " ".join(paras).lower()
    if any(x in text for x in ("as an ai", "here is the story", "```", "word count")):
        problems.append("meta text in story")
    return problems, title, summary, paras, words


def call_model(category, stories):
    import anthropic
    client = anthropic.Anthropic()
    existing = "\n".join(f'- {s["title"]}: {s["summary"]}' for s in sorted(stories, key=lambda x: x["index"])[-40:])
    last = None
    for attempt in range(1, 4):
        msg = client.messages.create(
            model=MODEL, max_tokens=8000,
            messages=[{"role": "user", "content": PROMPT.format(category=category, existing=existing)}])
        raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
        raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as e:
            last = f"invalid JSON: {e}"
            print(f"attempt {attempt}: {last}", file=sys.stderr)
            continue
        problems, *rest = validate(obj, stories)
        if not problems:
            return rest
        last = ", ".join(problems)
        print(f"attempt {attempt}: {last}", file=sys.stderr)
    raise SystemExit(f"story rejected after 3 attempts: {last}")


def main():
    stories = load_stories()
    category = pick_category(stories)
    if "--dry-run" in sys.argv:
        title, summary = "The Dry Run Lantern", "A test story used to check that publishing works end to end."
        paras = ["This is paragraph %d of a stub story." % i for i in range(1, 31)]
        words = sum(len(p.split()) for p in paras)
    else:
        title, summary, paras, words = call_model(category, stories)
    now = dt.datetime.now(dt.timezone.utc)
    local = now + dt.timedelta(hours=7)  # Cambodia time
    image, alt = CATEGORY_IMAGES[category]
    story = dict(
        index=max(s["index"] for s in stories) + 1, slug=slugify(title), title=title,
        category=category, category_slug=category.lower().replace(" ", "-"), summary=summary,
        date=local.date().isoformat(), minutes=max(1, round(words / 175)), image=image, alt=alt,
        words=words, body="".join("<p>" + html.escape(p, quote=False) + "</p>" for p in paras),
        pubdate=format_datetime(now, usegmt=True))
    out = os.path.join(DATA, story["slug"] + ".json")
    json.dump(story, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f'wrote {story["slug"]} ({category}, {words} words)')


if __name__ == "__main__":
    main()
