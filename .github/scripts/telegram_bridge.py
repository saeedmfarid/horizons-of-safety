#!/usr/bin/env python3
"""Telegram group -> GitHub bridge for the library.

Runs on a schedule in GitHub Actions. It reads new messages that the bot
received (Bot API getUpdates), and for each command from the allowed group:

  /article            (as a reply to a post, or as the caption of a photo/file)
                      -> a pull request that adds a new article
  /update <slug>      (as a reply to the new text or a .docx)
                      -> a pull request that replaces the text of an article
  /suggest <text>     (or as a reply to a message)
                      -> an issue with the suggestion or criticism
  /id                 -> replies with the chat id (to configure the bridge)
  /help               -> usage

Environment:
  TELEGRAM_BOT_TOKEN      bot token from @BotFather (secret)
  TELEGRAM_CHAT_ID        id of the one group allowed to use the bridge
  TELEGRAM_ALLOWED_USERS  optional comma-separated user ids; empty = everyone
                          in that group
  GH_TOKEN                token for the gh CLI (the workflow's GITHUB_TOKEN)
  DRY_RUN=1, UPDATES_FILE, FILES_DIR   local testing without network or git
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = ROOT / "docs" / "articles"
MKDOCS = ROOT / "mkdocs.yml"
NAV_ANCHOR = "      - موضوع‌ها: articles/topics.md"
SITE = "https://saeedmfarid.github.io/horizons-of-safety"

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
ALLOWED = {u.strip() for u in os.environ.get("TELEGRAM_ALLOWED_USERS", "").split(",") if u.strip()}
DRY = os.environ.get("DRY_RUN") == "1"
API = f"https://api.telegram.org/bot{TOKEN}"

HELP = """راهنمای بات کتابخانه:

/article — این دستور را در «پاسخ» (Reply) به پست مقاله بفرستید، یا زیر عکس/فایل بنویسید. یک Pull Request برای افزودن مقاله ساخته می‌شود.
 • خط اول متن = عنوان مقاله
 • هشتگ‌ها (مثل #فلسفه) = موضوع‌ها
 • عکس = جلد؛ فایل Word = متن کامل؛ فایل PDF = نسخهٔ دانلودی
 • مقالهٔ بلندتر از یک پیام تلگرام را به‌صورت فایل Word بفرستید.

/update نام-مقاله — در پاسخ به متن جدید یا فایل Word؛ متن آن مقاله را جایگزین می‌کند (Pull Request). نام مقاله همان بخش آخر نشانی صفحه است، مثلاً repetition.

/suggest متن — نظر، نقد یا پیشنهاد را به‌صورت Issue ثبت می‌کند (یا در پاسخ به یک پیام).

/id — شناسهٔ این گروه را نشان می‌دهد."""


# --------------------------------------------------------------------- telegram
def tg(method: str, **params):
    if DRY:
        print(f"[dry] telegram {method} {json.dumps(params, ensure_ascii=False)[:300]}")
        return {"ok": True, "result": []}
    data = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None}).encode()
    try:
        with urllib.request.urlopen(f"{API}/{method}", data=data, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        # Telegram explains every refusal in the body; surface it instead of a bare 400
        body = json.loads(e.read().decode() or "{}")
        raise TelegramError(method, body) from None


class TelegramError(Exception):
    def __init__(self, method, body):
        self.body = body
        super().__init__(f"{method}: {body.get('description', body)}")


def reply(msg: dict, text: str):
    """Answer in the chat. Never fatal: a failed answer must not stop the run."""
    chat = msg["chat"]["id"]
    for _ in range(2):
        try:
            tg("sendMessage", chat_id=chat, text=text, disable_web_page_preview="true",
               reply_parameters=json.dumps({"message_id": msg["message_id"],
                                            "allow_sending_without_reply": True}))
            return
        except TelegramError as e:
            new_id = (e.body.get("parameters") or {}).get("migrate_to_chat_id")
            if new_id and new_id != chat:
                # the group became a supergroup and has a new id
                print(f"chat {chat} migrated to {new_id}", file=sys.stderr)
                chat = new_id
                text += f"\n\n(شناسهٔ جدید این گروه: {new_id})"
                continue
            print(f"could not answer in chat {chat}: {e}", file=sys.stderr)
            return


def download(file_id: str, dest: Path) -> Path:
    if DRY:
        shutil.copy(Path(os.environ["FILES_DIR"]) / file_id, dest)
        return dest
    info = tg("getFile", file_id=file_id)["result"]
    url = f"https://api.telegram.org/file/bot{TOKEN}/{info['file_path']}"
    with urllib.request.urlopen(url, timeout=120) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    return dest


# ------------------------------------------------------------------ formatting
def entities_to_md(text: str, entities: list | None) -> str:
    """Telegram text + entities (UTF-16 offsets) -> markdown."""
    if not entities:
        return text
    u = text.encode("utf-16-le")
    n = len(u) // 2

    def piece(a, b):
        return u[a * 2:b * 2].decode("utf-16-le")

    marks = {"bold": ("**", "**"), "italic": ("*", "*"), "code": ("`", "`"),
             "pre": ("\n```\n", "\n```\n")}
    inserts = []  # (pos, order, text)
    for e in entities:
        a, b = e["offset"], e["offset"] + e["length"]
        # keep markers tight around words: **word** not **word **
        while b > a and piece(b - 1, b).isspace():
            b -= 1
        while a < b and piece(a, a + 1).isspace():
            a += 1
        if a >= b:
            continue
        kind = e["type"]
        if kind in marks:
            o, c = marks[kind]
        elif kind == "text_link":
            o, c = "[", f"]({e['url']})"
        else:
            continue
        inserts.append((a, 1, -(b - a), o))
        inserts.append((b, 0, b - a, c))
    inserts.sort()
    out, last = [], 0
    for pos, _, _, s in inserts:
        out.append(piece(last, pos))
        out.append(s)
        last = pos
    out.append(piece(last, n))
    return "".join(out)


FOOTER = re.compile(r'^\s*(📌\s*)?(https?://t\.me/hidden_thought\S*|"?اندیشه پنهان"?|(اثر|مقاله)\s*(از)?\s*:?\s*"?اندیشه پنهان"?|مقاله\s*از\s*:?)\s*$')


def clean_text(md: str) -> tuple[str, list[str]]:
    tags = []

    def tag(m):
        tags.append(m.group(1).replace("_", " "))
        return ""

    md = re.sub(r"(?<!\w)#([\w‌]+)", tag, md)
    md = re.sub(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "", md)
    lines = [ln.rstrip() for ln in md.replace("\r", "").split("\n")]
    while lines and (not lines[-1].strip() or FOOTER.match(lines[-1])):
        lines.pop()
    return "\n".join(lines).strip(), list(dict.fromkeys(tags))


def hard_breaks(md: str) -> str:
    """Telegram line breaks are meaningful; keep them in markdown."""
    out = []
    for block in re.split(r"\n\s*\n", md):
        lines = block.split("\n")
        if any(l.lstrip().startswith(("- ", "* ", "> ", "```", "|")) or re.match(r"\s*\d+[.)] ", l) for l in lines):
            out.append(block)
        else:
            out.append("  \n".join(lines))
    return "\n\n".join(out)


def split_title(md: str) -> tuple[str, str]:
    lines = md.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    title = re.sub(r"[*_`#\[\]]|\(https?://[^)]*\)", "", lines[0] if lines else "").strip(" :«»\"")
    return title or "مقالهٔ بی‌عنوان", "\n".join(lines[1:]).strip()


def describe(body: str) -> str:
    plain = re.sub(r"[*_`#>\[\]]|\(https?://[^)]*\)", "", body)
    plain = " ".join(plain.split())
    if len(plain) <= 160:
        return plain
    cut = plain[:160]
    return cut[: cut.rfind(" ")] + "…"


def docx_to_md(path: Path, media_dir: Path) -> str:
    lua = Path(tempfile.mkstemp(suffix=".lua")[1])
    lua.write_text("function Span(e) return e.content end\nfunction Div(e) return e.content end\n"
                   "function Header(e) e.identifier='' e.classes={} e.attributes={} return e end\n")
    md = subprocess.run(
        ["pandoc", str(path), "--lua-filter", str(lua), f"--extract-media={media_dir}",
         "-t", "markdown-header_attributes-native_spans-bracketed_spans-raw_attribute-link_attributes-smart",
         "--wrap=none"], check=True, capture_output=True, text=True).stdout
    # pandoc writes absolute media paths; make them relative to the article
    md = md.replace(str(media_dir.parent) + "/", "")
    # drop a table of contents made of in-page links
    md = re.sub(r"^#\s*فهرست مطالب\s*\n(\s*\n|\[.*\]\(#.*\)\s*\n)*", "", md, flags=re.M)
    return md.strip()


def docx_title(path: Path) -> str:
    import zipfile
    try:
        xml = zipfile.ZipFile(path).read("docProps/core.xml").decode("utf-8")
    except (KeyError, zipfile.BadZipFile):
        return ""
    m = re.search(r"<dc:title>(.*?)</dc:title>", xml, re.S)
    return re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else ""


def q(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


# ------------------------------------------------------------------ content
def gather(src: dict, workdir: Path) -> dict:
    """Collect text, cover and attachments from one Telegram message."""
    text = src.get("text") or src.get("caption") or ""
    ents = src.get("entities") or src.get("caption_entities")
    md = entities_to_md(text, ents)
    md = re.sub(r"^\s*/(article|update)(@\w+)?(\s+\S+)?\s*", "", md)
    md, tags = clean_text(md)
    got = {"md": md, "tags": tags, "cover": None, "docx": None, "pdf": None}
    if src.get("photo"):
        got["cover"] = download(src["photo"][-1]["file_id"], workdir / "cover.jpg")
    doc = src.get("document")
    if doc:
        name = doc.get("file_name", "file").lower()
        if name.endswith(".docx"):
            got["docx"] = download(doc["file_id"], workdir / "source.docx")
        elif name.endswith(".pdf"):
            got["pdf"] = download(doc["file_id"], workdir / "article.pdf")
        elif doc.get("mime_type", "").startswith("image/"):
            got["cover"] = download(doc["file_id"], workdir / "cover.jpg")
    return got


def sender(msg: dict) -> str:
    u = msg.get("from") or {}
    return " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x) or "عضو گروه"


# ------------------------------------------------------------------ git / gh
def sh(*cmd, check=True):
    if DRY and cmd[0] in ("git", "gh"):
        print("[dry]", " ".join(cmd))
        return ""
    return subprocess.run(cmd, cwd=ROOT, check=check, capture_output=True, text=True).stdout.strip()


def open_pr(branch: str, title: str, body: str, paths: list[str]) -> str:
    existing = sh("gh", "pr", "list", "--head", branch, "--state", "open", "--json", "url", "--jq", ".[0].url")
    if existing:
        return existing
    sh("git", "add", "--", *paths)
    sh("git", "commit", "-m", title)
    sh("git", "push", "--force", "origin", f"HEAD:refs/heads/{branch}")
    return sh("gh", "pr", "create", "--base", "main", "--head", branch, "--title", title, "--body", body) or "(dry run)"


def fresh_branch(branch: str):
    sh("git", "checkout", "-q", "-B", branch, "origin/main")


# ------------------------------------------------------------------ commands
def cmd_article(msg: dict):
    src = msg.get("reply_to_message") or msg
    date = dt.datetime.fromtimestamp(src.get("forward_date") or src["date"], dt.timezone.utc).date()
    slug = f"{date.isoformat()}-{src['message_id']}"
    branch = f"telegram/article-{slug}"
    fresh_branch(branch)
    folder = ARTICLES / slug
    folder.mkdir(parents=True, exist_ok=True)
    got = gather(src, folder)
    title, body = split_title(got["md"])
    if got["docx"]:
        docbody = docx_to_md(got["docx"], folder / "media")
        if not got["md"]:
            meta_title = docx_title(got["docx"])
            first_h = re.match(r"^#\s+(.+)", docbody)
            if meta_title:
                title = meta_title
            elif first_h:
                title = first_h.group(1).strip()
                docbody = docbody[first_h.end():].lstrip()
        body = (hard_breaks(body) + "\n\n" if body else "") + re.sub(r"^# ", "## ", docbody, flags=re.M)
        got["docx"].rename(folder / f"{slug}.docx")
    else:
        body = hard_breaks(body)
    downloads = []
    if got["pdf"]:
        got["pdf"].rename(folder / f"{slug}.pdf")
        downloads.append((f"{slug}.pdf", "دانلود PDF"))
    if (folder / f"{slug}.docx").exists():
        downloads.append((f"{slug}.docx", "دانلود نسخهٔ Word"))
    if not body:
        body = "*(متن مقاله هنوز اضافه نشده است.)*"

    fm = ["---", f"title: {q(title)}", f"description: {q(describe(body))}",
          f"author: {q('اندیشه پنهان')}", f"date: {date.isoformat()}",
          f"tags: [{', '.join(q(t) for t in got['tags'])}]"]
    if got["cover"]:
        fm.append("cover: cover.jpg")
    if downloads:
        fm.append("downloads:")
        fm += [f"  - {{file: {f}, label: {q(l)}}}" for f, l in downloads]
    fm.append("---")
    (folder / "index.md").write_text("\n".join(fm) + f"\n\n# {title}\n\n{body}\n", encoding="utf-8")

    nav = MKDOCS.read_text(encoding="utf-8")
    nav = nav.replace(NAV_ANCHOR, f"      - {q(title)}: articles/{slug}/index.md\n{NAV_ANCHOR}", 1)
    MKDOCS.write_text(nav, encoding="utf-8")

    checks = ["- [ ] عنوان، توضیح کوتاه و برچسب‌ها (موضوع‌ها) را در سرصفحهٔ `index.md` بررسی کنید.",
              "- [ ] در صورت تمایل نام پوشه را به یک نام انگلیسی کوتاه تغییر دهید (و همان را در `mkdocs.yml`)."]
    if not got["cover"]:
        checks.append("- [ ] تصویر جلد ندارد: یک `cover.jpg` به پوشه اضافه کنید و `cover: cover.jpg` را به سرصفحه بیفزایید.")
    if got["pdf"] and not got["docx"]:
        checks.append("- [ ] متن کامل فقط در PDF است؛ متن را در `index.md` اضافه کنید تا در سایت خوانده و جست‌وجو شود.")
    pr_body = (f"مقالهٔ تازه از گروه تلگرام، ارسال‌شده توسط **{sender(msg)}**.\n\n"
               f"پس از merge در این نشانی منتشر می‌شود: {SITE}/articles/{slug}/\n\n"
               "**پیش از merge:**\n" + "\n".join(checks) +
               "\n\n---\n_ساخته‌شده خودکار توسط پل تلگرام کتابخانه_")
    url = open_pr(branch, f"مقالهٔ تازه: {title}", pr_body,
                  [str(folder.relative_to(ROOT)), "mkdocs.yml"])
    reply(msg, f"✅ Pull Request مقالهٔ «{title}» ساخته شد:\n{url}")


def cmd_update(msg: dict, arg: str):
    slug = arg.strip().strip("/").split("/")[-1]
    if not re.fullmatch(r"[\w.-]+", slug or "") or not (ARTICLES / slug / "index.md").exists():
        reply(msg, f"⚠️ مقاله‌ای با نام «{arg}» پیدا نشد. نام مقاله بخش آخر نشانی صفحه است، مثلاً:\n/update repetition")
        return
    src = msg.get("reply_to_message")
    if not src:
        reply(msg, "⚠️ دستور /update را در پاسخ (Reply) به متن جدید یا فایل Word بفرستید.")
        return
    branch = f"telegram/update-{slug}-{msg['message_id']}"
    fresh_branch(branch)
    folder = ARTICLES / slug
    page = folder / "index.md"
    with tempfile.TemporaryDirectory() as tmp:
        got = gather(src, Path(tmp))
        if got["docx"]:
            body = docx_to_md(got["docx"], folder / "media")
            body = re.sub(r"^#\s+.+\n", "", body, count=1)
            body = re.sub(r"^# ", "## ", body, flags=re.M)
        else:
            body = hard_breaks(got["md"])
        old = page.read_text(encoding="utf-8")
        fm = re.match(r"^---\n.*?\n---\n", old, re.S)
        h1 = re.search(r"^# .+$", old, re.M)
        page.write_text((fm.group(0) if fm else "") + "\n" + (h1.group(0) if h1 else "") + "\n\n" + body + "\n",
                        encoding="utf-8")
        if got["cover"]:
            shutil.copy(got["cover"], folder / "cover.jpg")
    pr_body = (f"به‌روزرسانی متن مقالهٔ `{slug}` از گروه تلگرام، ارسال‌شده توسط **{sender(msg)}**.\n\n"
               f"صفحهٔ فعلی: {SITE}/articles/{slug}/\n\n"
               "تغییرات را در تب **Files changed** بررسی کنید؛ سرصفحه و عنوان دست‌نخورده مانده‌اند."
               "\n\n---\n_ساخته‌شده خودکار توسط پل تلگرام کتابخانه_")
    url = open_pr(branch, f"به‌روزرسانی مقاله: {slug}", pr_body, [str(folder.relative_to(ROOT))])
    reply(msg, f"✅ Pull Request به‌روزرسانی «{slug}» ساخته شد:\n{url}")


def cmd_suggest(msg: dict, arg: str):
    src = msg.get("reply_to_message")
    text = arg.strip()
    if src:
        quoted = entities_to_md(src.get("text") or src.get("caption") or "",
                                src.get("entities") or src.get("caption_entities"))
        text = (text + "\n\n" if text else "") + "> " + quoted.replace("\n", "\n> ")
    if not text:
        reply(msg, "⚠️ متن پیشنهاد را بعد از دستور بنویسید، مثلاً:\n/suggest در مقالهٔ تکرار، بخش نیچه منبع ندارد.")
        return
    first = re.sub(r"\s+", " ", arg.strip() or "پیشنهاد از گروه تلگرام")[:70]
    body = f"{text}\n\n---\nارسال از گروه تلگرام توسط **{sender(msg)}**"
    url = sh("gh", "issue", "create", "--title", f"[تلگرام] {first}", "--body", body) or "(dry run)"
    reply(msg, f"✅ ثبت شد:\n{url}")


# ------------------------------------------------------------------ main loop
def handle(msg: dict):
    text = msg.get("text") or msg.get("caption") or ""
    m = re.match(r"^/(\w+)(?:@\w+)?\s*(.*)", text, re.S)
    if not m:
        return
    cmd, arg = m.group(1).lower(), m.group(2)
    if cmd == "id":
        reply(msg, f"شناسهٔ این گفت‌وگو: {msg['chat']['id']}\nشناسهٔ شما: {(msg.get('from') or {}).get('id')}")
        return
    if cmd in ("help", "start"):
        reply(msg, HELP)
        return
    if cmd not in ("article", "update", "suggest"):
        return
    if str(msg["chat"]["id"]) != CHAT_ID:
        print(f"ignored: chat {msg['chat']['id']} is not TELEGRAM_CHAT_ID", file=sys.stderr)
        reply(msg, "⛔ این بات فقط در گروه کتابخانه کار می‌کند.")
        return
    if ALLOWED and str((msg.get("from") or {}).get("id")) not in ALLOWED:
        reply(msg, "⛔ شما اجازهٔ این کار را ندارید. از مدیر گروه بخواهید شناسهٔ شما را اضافه کند.")
        return
    try:
        if cmd == "article":
            cmd_article(msg)
        elif cmd == "update":
            cmd_update(msg, arg)
        else:
            cmd_suggest(msg, arg)
    except Exception as e:  # report and continue with the next message
        print(f"error on message {msg.get('message_id')}: {e!r}", file=sys.stderr)
        reply(msg, f"❌ خطا در پردازش این پیام: {e}")
    finally:
        sh("git", "checkout", "-q", "-f", "main", check=False)
        sh("git", "clean", "-fdq", "docs/articles", check=False)


def main():
    if not TOKEN and not DRY:
        sys.exit("TELEGRAM_BOT_TOKEN is not set")
    if DRY:
        updates = json.loads(Path(os.environ["UPDATES_FILE"]).read_text(encoding="utf-8"))
    else:
        sh("git", "config", "user.name", "telegram-bridge[bot]")
        sh("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
        sh("git", "fetch", "-q", "origin", "main")
        updates = tg("getUpdates", timeout=0, allowed_updates=json.dumps(["message"]))["result"]
    last = None
    for upd in updates:
        last = upd["update_id"]
        msg = upd.get("message")
        if msg:
            print(f"update {upd['update_id']}: chat {msg['chat']['id']} ({msg['chat'].get('type')}), "
                  f"text {(msg.get('text') or msg.get('caption') or '')[:30]!r}")
            if msg.get("migrate_to_chat_id"):
                print(f"group migrated to supergroup: new chat id {msg['migrate_to_chat_id']}")
            try:
                handle(msg)
            except Exception as e:  # one bad message must not block the queue
                print(f"error on update {upd['update_id']}: {e!r}", file=sys.stderr)
    if last is not None and not DRY:
        tg("getUpdates", offset=last + 1, timeout=0, limit=1)  # mark as read
    print(f"processed {len(updates)} update(s)")


if __name__ == "__main__":
    main()
