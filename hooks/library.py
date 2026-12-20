"""Build-time helpers for the library site.

* Every folder ``docs/articles/<slug>/index.md`` is an article. Its front matter
  (title, description, date, author, tags, cover, downloads, lang) drives:
    - the card grids, wherever a page contains ``<!-- library:articles -->``
      (all articles) or ``<!-- library:latest N -->`` (the newest N);
    - the byline under the article's first heading (date, author,
      level, reading time, downloads);
    - the small line under each article in the side menu (level and reading
      time), and the grouped list ``<!-- library:sections -->``, whose groups
      are the sections under «مقاله‌ها» in the nav of mkdocs.yml; a group's
      own page (articles/groups/<name>/index.md, first in its section)
      shows its articles with ``<!-- library:group -->``.
  ``level`` is عمومی, متوسط or تخصصی; without it the level is guessed.
* The day an article joined the library is the day git first saw its
  index.md (the site's build checks out the whole history). The last batch of
  additions (within a day of the newest) carries a «تازه» badge for
  ``NEW_DAYS`` days, and the home page's
  ``<!-- library:latest N -->`` shows the newest additions.
* ``<!-- library:browser -->`` (the articles page) is the grouped list with a
  toolbar: tiles, small/medium/large thumbnails, a list or a sortable table,
  grouped or newest first. assets/js/library.js switches between them and
  remembers the reader's choice.
  Adding an article therefore needs no change here: add a folder and a nav line.
"""

from __future__ import annotations

import datetime as _dt
import html
import posixpath
import os
import re
import subprocess

import yaml

_ARTICLE = re.compile(r"^articles/([^/]+)/index\.md$")
_FRONT = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
           "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]

_articles: list[dict] = []
_sections: list[tuple[str, str, list[str]]] = []   # (nav section title, its page, article slugs)

LEVELS = {"عمومی": "🟢", "متوسط": "🟡", "تخصصی": "🔴"}
NEW_DAYS = 30   # the newest batch of articles is «تازه» for this many days
NEW_BADGE = "🆕 تازه"


def _jalali(d: _dt.date) -> tuple[int, int, int]:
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


def fa_date(value) -> str:
    if not value:
        return ""
    if isinstance(value, str):
        value = _dt.date.fromisoformat(value)
    jy, jm, jd = _jalali(value)
    return f"{jd} {_MONTHS[jm - 1]} {jy}".translate(_FA_DIGITS)


def _reading_minutes(markdown: str) -> int:
    text = re.sub(r"\$\$.*?\$\$|<[^>]+>|\(http[^)]*\)", " ", markdown, flags=re.S)
    words = len(re.findall(r"\w+", text))
    return max(1, round(words / 200))


def level(meta: dict, markdown: str) -> str:
    """The level the front matter gives, else a guess from formulas and length."""
    if meta.get("level") in LEVELS:
        return meta["level"]
    formulas = markdown.count("$") // 2
    minutes = _reading_minutes(markdown)
    return "تخصصی" if formulas > 30 else "متوسط" if formulas or minutes > 5 else "عمومی"


def fa(n) -> str:
    return str(n).translate(_FA_DIGITS)


def level_line(meta: dict) -> str:
    """«🟢 عمومی · ۴ دقیقه», shown in the side menu and on the cards."""
    return f"{LEVELS[meta['_level']]} {meta['_level']} · {fa(meta['_minutes'])} دقیقه"


def _added_dates(docs_dir: str) -> dict[str, _dt.date]:
    """slug -> the day its index.md first appeared in git; {} without full history."""
    root = os.path.dirname(os.path.abspath(docs_dir))
    rel = os.path.relpath(os.path.join(docs_dir, "articles"), root).replace(os.sep, "/")
    try:
        shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=root,
                                 capture_output=True, text=True, check=True).stdout.strip()
        if shallow == "true":
            return {}
        log = subprocess.run(["git", "log", "--diff-filter=A", "--format=@%cs", "--name-only", "--", rel],
                             cwd=root, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    out, day = {}, None
    for line in log.splitlines():
        if line.startswith("@"):
            day = _dt.date.fromisoformat(line[1:])
        elif day and (m := re.match(rf"^{re.escape(rel)}/([^/]+)/index\.md$", line)):
            out.setdefault(m.group(1), day)  # the log is newest first
    return out


def _as_date(value) -> _dt.date | None:
    if isinstance(value, _dt.date):
        return value
    try:
        return _dt.date.fromisoformat(str(value))
    except ValueError:
        return None


def on_files(files, config):
    _articles.clear()
    added = _added_dates(config["docs_dir"])
    today = _dt.date.today()
    for f in files:
        m = _ARTICLE.match(f.src_uri)
        if not m:
            continue
        with open(f.abs_src_path, encoding="utf-8") as fh:
            text = fh.read()
        fm = _FRONT.match(text)
        meta = yaml.safe_load(fm.group(1)) if fm else {}
        meta = meta or {}
        body = text[fm.end():] if fm else text
        meta["_minutes"] = _reading_minutes(body)
        meta["_level"] = level(meta, body)
        meta["slug"] = m.group(1)
        meta.setdefault("title", m.group(1))
        # not yet in git (a preview of new work) counts as added today
        meta["_added"] = added.get(meta["slug"]) or (today if added else _as_date(meta.get("date")))
        _articles.append(meta)
    # «تازه»: the last batch of additions (within a day of the newest), while it is recent
    days = [a["_added"] for a in _articles if a["_added"]]
    newest = max(days) if days and added else None
    for a in _articles:
        a["_new"] = bool(newest and a["_added"] and (newest - a["_added"]).days <= 1
                         and (today - a["_added"]).days <= NEW_DAYS)
    _articles.sort(key=lambda a: str(a.get("date", "")), reverse=True)
    return files


def _newest_first(items):
    return sorted(items, key=lambda a: (str(a.get("_added") or ""), str(a.get("date") or "")), reverse=True)


def _cards(page, items) -> str:
    here = posixpath.dirname(page.file.dest_uri)
    out = ['<div class="lib-grid">']
    for a in items:
        base = posixpath.relpath(f"articles/{a['slug']}", here or ".")
        img = ""
        if a.get("cover"):
            img = (f'<img src="{base}/{a["cover"]}" alt="" loading="lazy">')
        tags = " · ".join(a.get("tags", [])[:3])
        lang = ' <span class="lib-lang">EN</span>' if a.get("lang") == "en" else ""
        new = f'<span class="lib-new">{NEW_BADGE}</span>' if a.get("_new") else ""
        out.append(
            f'<a class="lib-card{" is-new" if a.get("_new") else ""}" href="{base}/">{new}{img}'
            f'<span class="lib-card-body">'
            f'<span class="lib-card-title">{html.escape(a["title"])}{lang}</span>'
            f'<span class="lib-card-desc">{html.escape(a.get("description", ""))}</span>'
            f'<span class="lib-card-level">{level_line(a)}</span>'
            f'<span class="lib-card-meta">{fa_date(a.get("date"))}'
            f'{" · " + html.escape(tags) if tags else ""}</span>'
            f"</span></a>"
        )
    out.append("</div>")
    return "\n".join(out)


def on_nav(nav, config, files):
    """Remember how the nav groups the articles, for <!-- library:sections -->."""
    _sections.clear()
    top = next((item for item in nav.items if item.title == "مقاله‌ها" and item.children), None)
    for item in (top.children if top else []):
        if item.is_section:
            pages = [c for c in item.children if c.is_page]
            slugs = [m.group(1) for c in pages for m in [_ARTICLE.match(c.file.src_uri)] if m]
            index = next((c.file.src_uri for c in pages if not _ARTICLE.match(c.file.src_uri)), "")
            _sections.append((item.title, index, slugs))
    return nav


def _sections_md(page) -> str:
    by_slug = {a["slug"]: a for a in _articles}
    out, seen = [], set()
    here = posixpath.dirname(page.file.src_uri)
    for title, index, slugs in _sections:
        items = [by_slug[s] for s in slugs if s in by_slug]
        seen.update(slugs)
        if items:
            head = f"[{title}]({posixpath.relpath(index, here or '.')})" if index else title
            out.append(f"## {head}\n\n{_cards(page, items)}\n")
    rest = [a for a in _articles if a["slug"] not in seen]
    if rest:
        out.append(f"## {'دیگر مقاله‌ها' if out else 'همهٔ مقاله‌ها'}\n\n{_cards(page, rest)}\n")
    return "\n".join(out)


def _table(page, items) -> str:
    """Every article in one sortable table (the «جدول» view of the articles page)."""
    here = posixpath.dirname(page.file.dest_uri)
    group = {slug: title for title, _, slugs in _sections for slug in slugs}
    order = {"عمومی": 1, "متوسط": 2, "تخصصی": 3}
    heads = ["مقاله", "گروه", "سطح", "مطالعه", "انتشار در کانال", "افزوده به کتابخانه"]
    out = ['<div class="lib-table-wrap"><table class="lib-table"><thead><tr>']
    out += [f'<th><button type="button" data-sort="{i}">{h}</button></th>' for i, h in enumerate(heads)]
    out.append("</tr></thead><tbody>")
    for a in items:
        base = posixpath.relpath(f"articles/{a['slug']}", here or ".")
        new = f' <span class="lib-new">{NEW_BADGE}</span>' if a.get("_new") else ""
        lvl = a["_level"]
        cells = [
            (a["title"], f'<a href="{base}/">{html.escape(a["title"])}</a>{new}'),
            (group.get(a["slug"], ""), html.escape(group.get(a["slug"], ""))),
            (order[lvl], f"{LEVELS[lvl]} {lvl}"),
            (a["_minutes"], f"{fa(a['_minutes'])} دقیقه"),
            (str(a.get("date") or ""), fa_date(a.get("date"))),
            (str(a.get("_added") or ""), fa_date(a.get("_added"))),
        ]
        out.append("<tr>" + "".join(f'<td data-key="{html.escape(str(k))}">{v}</td>' for k, v in cells) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


_VIEWS = [("tiles", "▦ کاشی"), ("thumb-s", "▪ تصویر کوچک"), ("thumb-m", "◼ تصویر متوسط"),
          ("thumb-l", "⬛ تصویر بزرگ"), ("list", "☰ فهرست"), ("table", "▤ جدول")]
_ORDERS = [("groups", "📂 دسته‌به‌دسته"), ("new", "🆕 تازه‌ترین‌ها اول")]


def _browser(page) -> str:
    """The articles page: one toolbar, the same articles in several layouts."""
    newest = _newest_first(_articles)
    fresh = [a for a in newest if a.get("_new")]
    rest = [a for a in newest if not a.get("_new")]
    flat = []
    if fresh:
        flat.append(f"## {NEW_BADGE}: {fa(len(fresh))} مقالهٔ تازه‌افزوده‌شده\n\n{_cards(page, fresh)}\n")
    if rest:
        flat.append(f"## {'مقاله‌های پیشین' if fresh else 'همهٔ مقاله‌ها'}\n\n{_cards(page, rest)}\n")
    buttons = lambda attr, opts: "".join(f'<button type="button" data-{attr}="{k}">{t}</button>' for k, t in opts)
    return (
        '<div class="lib-view" data-view="tiles" data-order="groups" markdown>\n\n'
        '<div class="lib-toolbar">'
        f'<span class="lib-toolbar-group"><span>نمایش:</span>{buttons("set-view", _VIEWS)}</span>'
        f'<span class="lib-toolbar-group lib-toolbar-order"><span>ترتیب:</span>{buttons("set-order", _ORDERS)}</span>'
        "</div>\n\n"
        f'<div class="lib-by-groups" markdown>\n\n{_sections_md(page)}\n</div>\n\n'
        f'<div class="lib-by-new" markdown>\n\n{"".join(flat)}\n</div>\n\n'
        f"{_table(page, newest)}\n\n"
        "</div>\n"
    )


def _byline(page) -> str:
    meta = page.meta
    parts = []
    if meta.get("author"):
        parts.append(f':material-feather: {meta["author"]}')
    if meta.get("date"):
        parts.append(f":material-calendar: {fa_date(meta['date'])}")
    parts.append(f"{LEVELS[meta['_level']]} سطح {meta['_level']}")
    parts.append(f":material-clock-outline: حدود {fa(meta['_minutes'])} دقیقه مطالعه")
    line = '<div class="lib-byline" markdown>\n' + " · ".join(parts) + "\n</div>\n"
    downloads = meta.get("downloads") or []
    if downloads:
        links = " ".join(
            f'[:material-download: {d["label"]}]({d["file"]}){{ .md-button download }}'
            for d in downloads
        )
        line += f'\n<div class="lib-downloads" markdown>\n{links}\n</div>\n'
    if meta.get("cover") and not meta.get("hide_cover"):
        line += f'\n![]({meta["cover"]}){{ .lib-cover loading=lazy }}\n'
    return line


def on_page_markdown(markdown, page, config, files):
    def latest(m):
        n = int(m.group(1)) if m.group(1) else len(_articles)
        return _cards(page, _newest_first(_articles)[:n])

    markdown = re.sub(r"<!-- library:latest (\d+) -->", latest, markdown)
    markdown = markdown.replace("<!-- library:articles -->", _cards(page, _articles))
    if "<!-- library:group -->" in markdown:  # a group's page: the cards of its articles
        by_slug = {a["slug"]: a for a in _articles}
        slugs = next((sl for _, index, sl in _sections if index == page.file.src_uri), [])
        markdown = markdown.replace("<!-- library:group -->", _cards(page, [by_slug[s] for s in slugs if s in by_slug]))
    if "<!-- library:browser -->" in markdown:
        markdown = markdown.replace("<!-- library:browser -->", _browser(page))
    if "<!-- library:sections -->" in markdown:
        markdown = markdown.replace("<!-- library:sections -->", _sections_md(page))

    if _ARTICLE.match(page.file.src_uri):
        page.meta["_minutes"] = _reading_minutes(markdown)
        page.meta["_level"] = level(page.meta, markdown)
        fresh = next((a.get("_new") for a in _articles if a["slug"] == _ARTICLE.match(page.file.src_uri).group(1)), False)
        page.meta["_new"] = fresh
        page.meta["subtitle"] = level_line(page.meta) + (f" · {NEW_BADGE}" if fresh else "")  # the side menu shows it
        markdown = re.sub(r"^(# .+\n)", lambda m: m.group(1) + "\n" + _byline(page) + "\n",
                          markdown, count=1, flags=re.M)
    return markdown


# --- Fresh assets after every change ---------------------------------------
# GitHub Pages lets browsers keep CSS and JS for a while, so a visitor could
# see new pages with the old look. Each link to our own CSS or JS file gets
# "?v=<hash of its content>", which changes only when the file changes.

import hashlib

_ASSET_RE = re.compile(r'((?:href|src)="[^"]*?assets/(?:css|js)/[\w.-]+\.(?:css|js))"')


def _asset_hash(docs_dir, url):
    rel = url.split("assets/", 1)[1]
    path = os.path.join(docs_dir, "assets", rel)
    try:
        with open(path, "rb") as fh:
            return hashlib.sha1(fh.read()).hexdigest()[:8]
    except OSError:
        return None


def on_post_page(output, page, config):
    docs_dir = config["docs_dir"]

    def stamp(m):
        h = _asset_hash(docs_dir, m.group(1))
        return f'{m.group(1)}?v={h}"' if h else m.group(0)

    return _ASSET_RE.sub(stamp, output)
