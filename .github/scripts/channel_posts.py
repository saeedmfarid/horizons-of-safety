"""Read public Telegram channel posts from their links (t.me/<channel>/<id>).

Bots cannot read a channel's history through the Bot API, but every post of
a public channel has a public web view. This reads that page and returns the
post's text (as markdown), photos, file names and date.

Telegram's embedded view does not show posts with photos or other media
("Please open Telegram to view this post"). For those only the page's
preview is available: the first 1024 characters of the text, as plain text,
and the photo. Such a post comes back with partial=True; its full text needs
the post itself to be forwarded.
"""
from __future__ import annotations

import html
import re
import time
import urllib.error
import urllib.request

POST_LINK = re.compile(r"https?://(?:t|telegram)\.me/(?:s/)?([A-Za-z][A-Za-z0-9_]{3,31})/(\d+)(?![\d/])")
NOT_CHANNELS = {"joinchat", "addstickers", "share", "proxy", "c", "iv", "setlanguage", "addtheme"}
AGENT = "Mozilla/5.0 (compatible; library-bot/1.0)"


def post_links(text: str) -> list[tuple[str, int]]:
    """(channel, message id) of every public post link in the text, once each, in order."""
    seen, out = set(), []
    for channel, mid in POST_LINK.findall(text or ""):
        key = (channel.lower(), int(mid))
        if channel.lower() not in NOT_CHANNELS and key not in seen:
            seen.add(key)
            out.append((channel, int(mid)))
    return out


def _html_to_md(fragment: str) -> str:
    s = fragment
    s = re.sub(r'<i class="emoji"[^>]*><b>(.*?)</b></i>', r"\1", s, flags=re.S)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<(b|strong)>(.*?)</\1>", r"**\2**", s, flags=re.S)
    s = re.sub(r"<(i|em)>(.*?)</\1>", r"*\2*", s, flags=re.S)
    s = re.sub(r"<code>(.*?)</code>", r"`\1`", s, flags=re.S)
    s = re.sub(r"<pre[^>]*>(.*?)</pre>", r"\n```\n\1\n```\n", s, flags=re.S)
    s = re.sub(r"<blockquote[^>]*>(.*?)</blockquote>",
               lambda m: "\n> " + m.group(1).strip().replace("\n", "\n> ") + "\n", s, flags=re.S)

    def link(m):
        href, label = html.unescape(m.group(1)), re.sub(r"<[^>]+>", "", m.group(2))
        label_text = html.unescape(label).strip()
        if not label_text or label_text == href or label_text.rstrip("…") in href:
            return href
        if href.startswith("?q="):  # a hashtag
            return label_text
        return f"[{label_text}]({href})"

    s = re.sub(r'<a [^>]*?href="([^"]*)"[^>]*>(.*?)</a>', link, s, flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


def _div(page: str, cls: str) -> str | None:
    m = re.search(rf'<div class="{cls}[^"]*"[^>]*>', page)
    if not m:
        return None
    depth, i = 1, m.end()
    for t in re.finditer(r"<(/?)div\b", page[i:]):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            return page[i:i + t.start()]
    return page[i:]


def _get(url: str, retries: int = 2) -> str:
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError):
            if attempt == retries:
                raise
            time.sleep(2 * (attempt + 1))
    return ""


def _meta(page: str, prop: str) -> str:
    m = re.search(rf'<meta property="og:{prop}" content="([^"]*)"', page)
    return html.unescape(m.group(1)) if m else ""


_avatars: dict[str, str] = {}


def _preview(channel: str, mid: int, page: str) -> dict:
    """A media post from the page's preview: the start of its text and its photo."""
    plain = _get(f"https://t.me/{channel}/{mid}")
    if channel not in _avatars:  # the preview shows the channel's picture when the post has none
        _avatars[channel] = _meta(_get(f"https://t.me/{channel}"), "image")
    image = _meta(plain, "image")
    text = _meta(plain, "description")
    when = re.search(r'<time[^>]*datetime="([^"]+)"', page)
    owner = re.search(r'tgme_widget_message_owner_name[^>]*>(?:<span[^>]*>)?(.*?)</span>', page, re.S)
    return {
        "channel": channel, "id": mid, "url": f"https://t.me/{channel}/{mid}",
        "title": _html_to_md(owner.group(1)).strip() if owner else channel,
        "date": when.group(1)[:10] if when else "",
        "text": text.strip(), "photos": [image] if image and image != _avatars[channel] else [],
        "files": [], "video": False, "partial": True,
    }


def fetch(channel: str, mid: int) -> dict | None:
    """The post, or None when it does not exist or is not public."""
    page = _get(f"https://t.me/{channel}/{mid}?embed=1&mode=tme")
    if "tgme_widget_message_error" in page or "tgme_widget_message_bubble" not in page:
        return None
    if "Please open Telegram to view this post" in page:
        return _preview(channel, mid, page)
    text = _div(page, "tgme_widget_message_text js-message_text")
    photos = re.findall(r"tgme_widget_message_photo_wrap[^>]*?background-image:url\('([^']+)'\)", page)
    files = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip()
             for x in re.findall(r'<div class="tgme_widget_message_document_title[^"]*"[^>]*>(.*?)</div>', page, re.S)]
    when = re.search(r'<time[^>]*datetime="([^"]+)"', page)
    owner = re.search(r'tgme_widget_message_owner_name[^>]*>(?:<span[^>]*>)?(.*?)</span>', page, re.S)
    return {
        "channel": channel, "id": mid, "url": f"https://t.me/{channel}/{mid}",
        "title": _html_to_md(owner.group(1)).strip() if owner else channel,
        "date": when.group(1)[:10] if when else "",
        "text": _html_to_md(text) if text else "",
        "photos": [html.unescape(p) for p in photos],
        "files": [f for f in files if f],
        "video": "tgme_widget_message_video" in page,
        "partial": False,
    }


def download(url: str, dest) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
        f.write(r.read())
