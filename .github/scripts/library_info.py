"""Read the library's current content for the Telegram bot.

Everything here is read from the checkout the bot runs on (main at the time
of the run), so the answers follow the repository as it changes: articles
and their front matter, the book's chapters from mkdocs.yml, topics, and a
list of improvement suggestions.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
ARTICLES = DOCS / "articles"
BOOK = DOCS / "books" / "horizons-of-safety"
MKDOCS = ROOT / "mkdocs.yml"
SITE = "https://saeedmfarid.github.io/horizons-of-safety"

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
FRONT = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)


def fa(n) -> str:
    return str(n).translate(FA_DIGITS)


def jalali(d: dt.date) -> tuple[int, int, int]:
    # same conversion as hooks/library.py, which builds the site's bylines
    gy, gm, gd = d.year, d.month, d.day
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100
            + (gy2 + 399) // 400 + gd + g_d_m[gm - 1])
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return jy, jm, jd


def fa_date(value: str) -> str:
    try:
        jy, jm, jd = jalali(dt.date.fromisoformat(str(value)))
    except ValueError:
        return ""
    return fa(f"{jd} {MONTHS[jm - 1]} {jy}")


def _unquote(v: str) -> str:
    v = v.strip()
    return v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'" else v


def parse_front(text: str) -> tuple[dict, str]:
    """Front matter (the simple shapes this library uses) and the body."""
    m = FRONT.match(text)
    if not m:
        return {}, text
    meta: dict = {}
    key = None
    for line in m.group(1).split("\n"):
        item = re.match(r"^\s+-\s*(.*)", line)
        if item and key:
            if not isinstance(meta.get(key), list):
                meta[key] = []
            meta[key].append(item.group(1))
            continue
        kv = re.match(r"^([\w-]+):\s*(.*)$", line)
        if not kv:
            continue
        key, value = kv.group(1), kv.group(2).strip()
        if value.startswith("[") and value.endswith("]"):
            meta[key] = [_unquote(x) for x in value[1:-1].split(",") if x.strip()]
        else:
            meta[key] = _unquote(value)
    return meta, text[m.end():]


def words(markdown: str) -> int:
    text = re.sub(r"\$\$.*?\$\$|<[^>]+>|\(http[^)]*\)", " ", markdown, flags=re.S)
    return len(re.findall(r"\w+", text))


def minutes(n_words: int) -> int:
    return max(1, round(n_words / 200))


def headings(markdown: str) -> list[str]:
    out, fence = [], False
    for line in markdown.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else re.match(r"^##\s+(.+?)\s*#*\s*$", line)
        if m:
            out.append(re.sub(r"[*_`]|\{.*?\}", "", m.group(1)).strip())
    return out


def nav() -> list[tuple[str, str]]:
    """(title, path) of each titled page in mkdocs.yml's nav, in order."""
    out = []
    for line in MKDOCS.read_text(encoding="utf-8").split("\n"):
        m = re.match(r'^\s*-\s*"?(.+?)"?:\s*(\S+\.md)\s*$', line)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


LEVELS = {"عمومی": "🟢", "متوسط": "🟡", "تخصصی": "🔴"}  # as in hooks/library.py


def level(meta: dict, body: str) -> str:
    """The front matter's level, else the same guess the site makes."""
    if meta.get("level") in LEVELS:
        return meta["level"]
    formulas = body.count("$") // 2
    return "تخصصی" if formulas > 30 else "متوسط" if formulas or minutes(words(body)) > 5 else "عمومی"


def groups() -> dict[str, str]:
    """Article slug -> the title of its group (its section under «مقاله‌ها» in the nav)."""
    out, current = {}, ""
    for line in MKDOCS.read_text(encoding="utf-8").split("\n"):
        section = re.match(r'^\s*-\s*"?(.+?)"?:\s*$', line)
        if section:
            current = section.group(1)
            continue
        m = re.search(r"articles/([^/\s]+)/index\.md\s*$", line)
        if m and current and current != "مقاله‌ها":
            out[m.group(1)] = current
    return out


def page_url(rel: str) -> str:
    path = re.sub(r"(^|/)index\.md$", r"\1", rel).removesuffix(".md")
    path = path + "/" if path and not path.endswith("/") else path
    return f"{SITE}/{path}"


def articles() -> list[dict]:
    """Every article, oldest first, so their numbers stay put as new ones come."""
    out, group = [], groups()
    for page in ARTICLES.glob("*/index.md"):
        meta, body = parse_front(page.read_text(encoding="utf-8"))
        n = words(body)
        downloads = meta.get("downloads") or []
        out.append({
            "slug": page.parent.name,
            "title": meta.get("title") or page.parent.name,
            "description": meta.get("description") or "",
            "author": meta.get("author") or "",
            "date": str(meta.get("date") or ""),
            "tags": meta.get("tags") or [],
            "cover": meta.get("cover") or "",
            "source": meta.get("source") or "",
            "downloads": len(downloads) if isinstance(downloads, list) else 1,
            "words": n,
            "minutes": minutes(n),
            "level": level(meta, body),
            "group": group.get(page.parent.name, ""),
            "headings": headings(body),
            "body": body,
            "rel": str(page.relative_to(DOCS)),
            "url": page_url(str(page.relative_to(DOCS))),
        })
    out.sort(key=lambda a: (a["date"] or "9999", a["slug"]))
    for i, a in enumerate(out, 1):
        a["n"] = i
    return out


def book() -> dict:
    meta, body = parse_front((BOOK / "index.md").read_text(encoding="utf-8"))
    chapters = []
    for title, rel in nav():
        if rel.startswith("books/horizons-of-safety/chapters/"):
            path = DOCS / rel
            text = path.read_text(encoding="utf-8") if path.exists() else ""
            n = words(text)
            chapters.append({"n": len(chapters) + 1, "title": title, "rel": rel,
                             "url": page_url(rel), "words": n, "minutes": minutes(n),
                             "headings": headings(text), "exists": path.exists()})
    return {"title": meta.get("title") or "افق‌های ایمنی",
            "description": meta.get("description") or "",
            "url": page_url("books/horizons-of-safety/index.md"),
            "chapters": chapters,
            "words": sum(c["words"] for c in chapters)}


def topics(items: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for a in items:
        for t in a["tags"]:
            out.setdefault(t, []).append(a)
    return dict(sorted(out.items(), key=lambda kv: (-len(kv[1]), kv[0])))


def search(term: str) -> list[tuple[str, str, int]]:
    """(title, url, hits) of pages that contain the term, most hits first."""
    from_nav = {rel: title for title, rel in nav()}
    pat = re.compile(re.escape(term.strip()).replace(r"\ ", r"[\s\u200c]+"), re.I)
    out = []
    for page in DOCS.rglob("*.md"):
        rel = str(page.relative_to(DOCS))
        if page.name == "Horizons-of-Safety.md":
            continue
        text = page.read_text(encoding="utf-8")
        hits = len(pat.findall(text))
        if hits:
            meta, _ = parse_front(text)
            title = meta.get("title") or from_nav.get(rel) or rel
            out.append((title, page_url(rel), hits))
    return sorted(out, key=lambda x: -x[2])


def improvements(items: list[dict], bk: dict) -> tuple[list[str], list[str]]:
    """(important, suggested) things that would make the library better."""
    important, suggested = [], []
    in_nav = {rel for _, rel in nav()}

    def name(a):
        return f"«{a['title']}» (/a{a['n']})"

    for a in items:
        if a["rel"] not in in_nav:
            important.append(f"{name(a)} در منوی سایت نیست؛ خطی برایش به nav در mkdocs.yml اضافه شود.")
        if not a["description"]:
            important.append(f"{name(a)} توضیح کوتاه (description) ندارد؛ در کارت‌ها و نتیجهٔ جست‌وجوی گوگل خالی دیده می‌شود.")
        elif len(a["description"]) > 170:
            suggested.append(f"توضیح کوتاه {name(a)} بلند است ({fa(len(a['description']))} حرف)؛ زیر ۱۶۰ حرف بهتر دیده می‌شود.")
        if not a["tags"]:
            important.append(f"{name(a)} موضوع (tag) ندارد و در صفحهٔ موضوع‌ها نمی‌آید.")
        if not a["date"]:
            important.append(f"{name(a)} تاریخ ندارد و ترتیبش در فهرست درست نیست.")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}-\d+", a["slug"]):
            suggested.append(f"نشانی {name(a)} عددی است ({a['slug']})؛ یک نام انگلیسی کوتاه نشانی را خواناتر می‌کند.")
        if not a["cover"]:
            suggested.append(f"{name(a)} تصویر جلد ندارد.")
        if a["words"] > 1200 and len(a["headings"]) < 2:
            suggested.append(f"{name(a)} بلند است ({fa(a['words'])} کلمه) و سرفصل ندارد؛ چند زیرعنوان (##) خواندنش را آسان‌تر می‌کند.")
        if a["words"] < 250:
            suggested.append(f"{name(a)} خیلی کوتاه است ({fa(a['words'])} کلمه).")
        if re.search(r"!\[\s*\]\(", a["body"]):
            suggested.append(f"تصویرهای {name(a)} متن جایگزین (alt) ندارند.")
        if re.search(r"\]\(http://", a["body"]):
            suggested.append(f"{name(a)} پیوند ناامن http:// دارد؛ https بهتر است.")
        if not a["author"]:
            suggested.append(f"نویسندهٔ {name(a)} نوشته نشده است.")
    for c in bk["chapters"]:
        if not c["exists"]:
            important.append(f"فصل «{c['title']}» در منو هست ولی فایلش ({c['rel']}) پیدا نشد.")
    once = [t for t, arts in topics(items).items() if len(arts) == 1]
    if len(once) > 3:
        suggested.append(f"{fa(len(once))} موضوع فقط یک مقاله دارند ({'، '.join(once[:6])}…)؛ "
                         "یکی کردن موضوع‌های نزدیک، صفحهٔ موضوع‌ها را مفیدتر می‌کند.")
    if not items or not any(a["downloads"] for a in items):
        suggested.append("هیچ مقاله‌ای نسخهٔ دانلودی (PDF) ندارد.")
    if re.search(r'repo_id:\s*""', MKDOCS.read_text(encoding="utf-8")):
        suggested.append("بخش گفت‌وگوی زیر صفحه‌ها (giscus) هنوز روشن نشده است؛ راهنمایش در CONTRIBUTING.md هست.")
    return important, suggested
