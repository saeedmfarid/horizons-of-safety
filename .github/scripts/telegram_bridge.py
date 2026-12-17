#!/usr/bin/env python3
"""Telegram group -> GitHub bridge for the library.

Runs on a schedule in GitHub Actions. It reads new messages that the bot
received (Bot API getUpdates), and for each command from the allowed group:

Members need no technical knowledge: every command also has a Persian
hashtag form (#مقاله, #اصلاح, #پیشنهاد, #راهنما, #فهرست, #وضعیت), a bare
/article, /fix or /suggest answers with a prompt that members reply to,
"غلط: … / درست: …" lines alone are a fix, new members are welcomed, and
"سلام" gets an introduction. With --announce-merged (run
on a merged pull request) it tells the group that the change is going live.

  /article            (as a reply to a post, or as the caption of a photo/file)
                      -> a pull request that adds a new article
  /update <slug>      (as a reply to the new text or a .docx)
                      -> a pull request that replaces the text of an article
  /fix [slug]         with lines "غلط: …" and "درست: …" -> a pull request that
                      corrects that text wherever it is on the site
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
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library_info as lib  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = ROOT / "docs" / "articles"
MKDOCS = ROOT / "mkdocs.yml"
NAV_ANCHOR = "      - موضوع‌ها: articles/topics.md"
SITE = "https://saeedmfarid.github.io/horizons-of-safety"

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
ALLOWED = {u.strip() for u in os.environ.get("TELEGRAM_ALLOWED_USERS", "").split(",") if u.strip()}
DRY = os.environ.get("DRY_RUN") == "1"
LISTEN = int(os.environ.get("TELEGRAM_LISTEN_MINUTES") or 10) * 60  # stay after the last message
MAX_RUN = 25 * 60  # never keep one run longer than this
API = f"https://api.telegram.org/bot{TOKEN}"

BOT = "ربات کتابخانهٔ اندیشه پنهان"

GREETING = """سلام 👋 من ربات کتابخانهٔ «اندیشه پنهان» هستم.

هر چیزی که اینجا برای کتابخانه بفرستید، به‌صورت «درخواست تغییر» برای مدیر سایت ثبت می‌شود و بعد از تأیید او روی سایت می‌رود. لازم نیست چیزی از گیت‌هاب یا برنامه‌نویسی بدانید.

برای دیدن کارهایی که می‌توانید بکنید، روی این بزنید:
/help

⏱ اولین جواب من ممکن است چند دقیقه طول بکشد؛ بعد از آن تا ۱۰ دقیقه فوری جواب می‌دهم."""

HELP = """📚 راهنمای ربات کتابخانه
روی هر دستور آبی بزنید:

✍️ مشارکت
/article  افزودن مقالهٔ تازه
/fix  اصلاح یک غلط یا جمله در سایت
/suggest  نظر، نقد یا پیشنهاد
/status  کارهایی که منتظر تأیید مدیرند

📖 مطالب کتابخانه (همیشه به‌روز)
/library  نمای کلی و تازه‌ترین‌ها
/list  فهرست مقاله‌ها
/book  کتاب «افق‌های ایمنی» و فصل‌هایش
/topics  موضوع‌ها
/search  جست‌وجو در متن مقاله‌ها و کتاب
/improve  پیشنهادهای بهبود کتابخانه

📘 راهنمای کامل: /guide_article و /guide_fix

🌐 سایت: {site}
هیچ چیزی بدون تأیید مدیر روی سایت نمی‌رود؛ پس نگران خراب شدن چیزی نباشید."""

# The bot's own prompts: a member answers one by replying to it. Their first
# line identifies them, so keep it unique.
ARTICLE_PROMPT = """➕ ارسال مقالهٔ تازه
مقاله را در پاسخ (Reply) به همین پیام بفرستید:
• متن مقاله: خط اول عنوان، بقیه متن، هشتگ‌ها (مثل #فلسفه) موضوع‌ها
• یا عکس با متن زیرش (عکس جلد مقاله می‌شود)
• یا فایل Word (برای مقالهٔ طولانی) یا PDF

راهنمای کامل: /guide_article"""

FIX_PROMPT = """✏️ اصلاح متن سایت
در پاسخ (Reply) به همین پیام، دو خط بنویسید:

غلط: متنی که الان در سایت هست
درست: متنی که باید جایش بیاید

راهنمای کامل: /guide_fix"""

SUGGEST_PROMPT = """💬 ثبت نظر یا پیشنهاد
نظر، نقد یا پیشنهادتان را در پاسخ (Reply) به همین پیام بنویسید."""

SEARCH_PROMPT = """🔎 جست‌وجو در کتابخانه
کلمه یا عبارتی را که دنبالش هستید در پاسخ (Reply) به همین پیام بنویسید."""

GUIDE_ARTICLE = """➕ راهنمای افزودن مقاله، قدم‌به‌قدم

۱. روی /article بزنید.
۲. ربات پیامی می‌فرستد. روی آن پیام «Reply» بزنید و مقاله را بفرستید:
   • خط اول = عنوان مقاله
   • بقیه = متن مقاله
   • هشتگ‌ها (مثل #فلسفه #عرفان) = موضوع‌های مقاله
   • اگر عکس دارد، متن را زیر عکس بنویسید؛ عکس جلد مقاله می‌شود.
   • اگر مقاله طولانی است، فایل Word آن را بفرستید. فایل PDF هم به‌عنوان نسخهٔ قابل دانلود گذاشته می‌شود.
۳. لینک درخواست را جواب می‌دهم. بعد از تأیید مدیر، خبر انتشار را همین‌جا می‌دهم.

💡 مقاله از قبل در گروه هست؟ روی همان پست «Reply» بزنید، / را تایپ کنید و از منو article را انتخاب کنید.

💡 برای جایگزین کردن کل متن یک مقالهٔ موجود: روی متن یا فایل Word جدید Reply بزنید و بنویسید:
/update نام-کوتاه-مقاله
(نام کوتاه را با /list ببینید)"""

GUIDE_FIX = """✏️ راهنمای اصلاح، قدم‌به‌قدم

۱. در سایت، جمله یا کلمهٔ اشتباه را پیدا کنید و کپی کنید.
۲. در گروه یک پیام با این شکل بفرستید (یا روی /fix بزنید و به پیام ربات Reply کنید):

غلط: سلام دنیا
درست: سلام، دنیا

• لازم نیست بگویید در کدام مقاله است؛ خودم پیدا می‌کنم.
• چند کلمه از قبل و بعد اشتباه را هم بیاورید تا جای آن دقیق معلوم شود.
• اگر آن متن در چند مقاله آمده باشد، نام کوتاه مقاله را در خط اول بنویسید، مثلاً:
repetition
غلط: …
درست: …
(نام کوتاه مقاله‌ها را با /list ببینید)

۳. لینک درخواست را جواب می‌دهم؛ بعد از تأیید مدیر روی سایت می‌رود."""

WELCOME = """{name} عزیز، به گروه کتابخانهٔ «اندیشه پنهان» خوش آمدید 🌱

اینجا می‌توانید مقالهٔ تازه بفرستید، غلط‌های سایت را اصلاح کنید یا پیشنهاد بدهید؛ بدون نیاز به دانش فنی.
برای شروع روی این بزنید: /help"""

COMMANDS = [  # shown in Telegram's "/" menu
    ("help", "راهنمای ربات"),
    ("article", "افزودن مقاله (در پاسخ به پست مقاله)"),
    ("fix", "اصلاح یک غلط (غلط: … / درست: …)"),
    ("suggest", "ثبت نظر یا پیشنهاد"),
    ("list", "فهرست مقاله‌ها"),
    ("status", "درخواست‌های منتظر تأیید"),
    ("library", "نمای کلی کتابخانه و تازه‌ترین‌ها"),
    ("book", "کتاب افق‌های ایمنی و فصل‌هایش"),
    ("topics", "موضوع‌ها"),
    ("search", "جست‌وجو در مطالب"),
    ("improve", "پیشنهادهای بهبود کتابخانه"),
    ("guide_article", "راهنمای کامل افزودن مقاله"),
    ("guide_fix", "راهنمای کامل اصلاح متن"),
]

# Persian hashtag keywords -> commands (typed by hand; tapping a hashtag in
# Telegram searches for it, so the bot's own texts show the / commands)
KEYWORDS = {
    "راهنما": "help", "کمک": "help",
    "راهنما_مقاله": "guide_article", "راهنمای_مقاله": "guide_article",
    "راهنما_اصلاح": "guide_fix", "راهنمای_اصلاح": "guide_fix",
    "مقاله": "article", "مقاله_جدید": "article", "افزودن_مقاله": "article",
    "اصلاح": "fix", "ویرایش": "fix",
    "جایگزینی": "update",
    "پیشنهاد": "suggest", "نظر": "suggest", "نقد": "suggest",
    "فهرست": "list", "وضعیت": "status", "کتابخانه": "library", "کتاب": "book",
    "موضوع‌ها": "topics", "موضوعها": "topics", "جستجو": "search", "جست‌وجو": "search",
    "بهبود": "improve", "بهینه_سازی": "improve", "بهینه‌سازی": "improve",
}


# --------------------------------------------------------------------- telegram
def tg(method: str, **params):
    if DRY:
        print(f"[dry] telegram {method} {json.dumps(params, ensure_ascii=False)[:300]}")
        return {"ok": True, "result": []}
    data = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None}).encode()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{API}/{method}", data=data, timeout=90) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            # Telegram explains every refusal in the body; surface it instead of a bare 400
            body = json.loads(e.read().decode() or "{}")
            wait = (body.get("parameters") or {}).get("retry_after")
            if e.code == 429 and wait and attempt < 3:  # flood control: wait as told
                time.sleep(min(int(wait), 30))
                continue
            raise TelegramError(method, body) from None
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            # the network between GitHub and Telegram drops now and then: try again
            if attempt == 3:
                raise
            print(f"{method}: {e!r}, retrying", file=sys.stderr)
            time.sleep(3 * (attempt + 1))


class TelegramError(Exception):
    def __init__(self, method, body):
        self.body = body
        super().__init__(f"{method}: {body.get('description', body)}")


def chunks(text: str, size: int = 3900) -> list[str]:
    """Telegram takes at most 4096 characters a message: split at blank lines."""
    out, cur = [], ""
    for part in text.split("\n\n"):
        while len(part) > size:
            out.append(part[:size])
            part = part[size:]
        if cur and len(cur) + 2 + len(part) > size:
            out.append(cur)
            cur = part
        else:
            cur = f"{cur}\n\n{part}" if cur else part
    return out + ([cur] if cur else [])


def reply(msg: dict, text: str):
    for part in chunks(text):
        reply_one(msg, part)


def reply_one(msg: dict, text: str):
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
    # drop the command itself (and the article name after /update or #جایگزینی)
    md = re.sub(r"^\s*(?:/update(?:@\w+)?|#جایگزینی)(?:[ \t]+\S+)?[ \t]*\n?", "", md)
    md = re.sub(r"^\s*(?:/article(?:@\w+)?|#(?:مقاله|مقاله_جدید|افزودن_مقاله))[ \t]*\n?", "", md)
    md, tags = clean_text(md)
    tags = [t for t in tags if t.replace(" ", "_") not in KEYWORDS]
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
               f"\n\n<!-- page: {SITE}/articles/{slug}/ -->\n---\n_ساخته‌شده خودکار توسط {BOT}_")
    url = open_pr(branch, f"مقالهٔ تازه: {title}", pr_body,
                  [str(folder.relative_to(ROOT)), "mkdocs.yml"])
    reply(msg, f"✅ مقالهٔ «{title}» ثبت شد و منتظر تأیید مدیر است:\n{url}\n\nبعد از تأیید، خبر انتشار را همین‌جا می‌دهم.")


def articles_list() -> list[tuple[str, str]]:
    out = []
    for page in sorted(ARTICLES.glob("*/index.md")):
        m = re.search(r'^title:\s*"?(.*?)"?\s*$', page.read_text(encoding="utf-8"), re.M)
        out.append((page.parent.name, m.group(1) if m else page.parent.name))
    return out


def find_article(arg: str, msg: dict) -> str | None:
    """Article slug from a slug, a page address or part of a title."""
    key = arg.strip().strip("/").split("/")[-1].strip()
    if not key:
        reply(msg, "⚠️ نام کوتاه مقاله را هم بنویسید. نام‌ها را با /list ببینید.")
        return None
    if (ARTICLES / key / "index.md").exists():
        return key
    hits = [(s_, t) for s_, t in articles_list() if norm(key) in norm(t)]
    if len(hits) == 1:
        return hits[0][0]
    if hits:
        reply(msg, "⚠️ چند مقاله با این نام هست؛ نام دقیق را بنویسید:\n" +
              "\n".join(f"• {t}\n   {s_}" for s_, t in hits[:10]))
    else:
        reply(msg, f"⚠️ مقاله‌ای با نام «{key}» پیدا نشد. فهرست مقاله‌ها را با /list ببینید.")
    return None


def cmd_update(msg: dict, arg: str):
    slug = find_article(arg.split("\n")[0], msg)
    if not slug:
        return
    src = msg.get("reply_to_message")
    if not src:
        reply(msg, "⚠️ /update را در پاسخ (Reply) به متن جدید یا فایل Word بفرستید.\nراهنما: /guide_article")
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
               f"\n\n<!-- page: {SITE}/articles/{slug}/ -->\n---\n_ساخته‌شده خودکار توسط {BOT}_")
    url = open_pr(branch, f"به‌روزرسانی مقاله: {slug}", pr_body, [str(folder.relative_to(ROOT))])
    reply(msg, f"✅ متن جدید «{slug}» ثبت شد و منتظر تأیید مدیر است:\n{url}")


def cmd_suggest(msg: dict, arg: str):
    src = msg.get("reply_to_message")
    text = arg.strip()
    if src:
        quoted = entities_to_md(src.get("text") or src.get("caption") or "",
                                src.get("entities") or src.get("caption_entities"))
        text = (text + "\n\n" if text else "") + "> " + quoted.replace("\n", "\n> ")
    if not text:
        reply(msg, SUGGEST_PROMPT)
        return
    first = re.sub(r"\s+", " ", arg.strip() or "پیشنهاد از گروه تلگرام")[:70]
    body = f"{text}\n\n---\nارسال از گروه تلگرام توسط **{sender(msg)}**"
    url = sh("gh", "issue", "create", "--title", f"[تلگرام] {first}", "--body", body) or "(dry run)"
    reply(msg, f"✅ پیشنهاد شما ثبت شد؛ ممنون 🙏\n{url}")


def norm(t: str) -> str:
    """Compare Persian text loosely: Arabic/Persian letters, half-spaces, spacing."""
    t = t.replace("ي", "ی").replace("ك", "ک").replace("ة", "ه").replace("\u200c", "")
    return re.sub(r"\s+", "", t)


def loose_pattern(text: str) -> re.Pattern:
    parts = []
    for ch in text.strip():
        if ch.isspace():
            parts.append(r"[\s\u200c]+")
        elif ch == "\u200c":
            parts.append(r"[\s\u200c]?")
        elif ch in "یي":
            parts.append("[یي]")
        elif ch in "کك":
            parts.append("[کك]")
        else:
            parts.append(re.escape(ch) + "\u200c?")
    return re.compile("".join(parts))


def parse_fix(text: str) -> tuple[str, str] | None:
    m = re.search(r"(?:غلط|اشتباه|فعلی)\s*[:：]\s*(.+?)\n\s*(?:درست|صحیح|جدید)\s*[:：]\s*(.+)", text, re.S)
    return (m.group(1).strip(), m.group(2).strip()) if m else None


def cmd_fix(msg: dict, arg: str):
    first, _, rest = arg.partition("\n")
    pair = parse_fix(arg)
    if not pair:
        reply(msg, FIX_PROMPT)
        return
    old, new = pair
    if len(norm(old)) < 4:
        reply(msg, "⚠️ متن «غلط» خیلی کوتاه است. چند کلمه از قبل و بعد آن را هم بیاورید.")
        return
    name = "" if re.match(r"\s*(غلط|اشتباه|فعلی)\s*[:：]", first) else first.strip()
    if name:
        slug = find_article(name, msg)
        if not slug:
            return
        pages = [ARTICLES / slug / "index.md"]
    else:
        pages = [p for p in (ROOT / "docs").rglob("*.md") if p.name != "Horizons-of-Safety.md"]
    pat = loose_pattern(old)
    hits = [(p, len(pat.findall(p.read_text(encoding="utf-8")))) for p in pages]
    hits = [(p, n) for p, n in hits if n]
    if not hits:
        reply(msg, "⚠️ این متن را در سایت پیدا نکردم. لطفاً آن را دقیقاً از صفحهٔ سایت کپی کنید "
                   "(فقط از یک بند، بدون عنوان).")
        return
    if len(hits) > 1 or hits[0][1] > 1:
        where = "\n".join(f"• {p.relative_to(ROOT / 'docs')} ({n} بار)" for p, n in hits[:8])
        reply(msg, "⚠️ این متن در بیش از یک جا آمده:\n" + where +
              "\n\nچند کلمه از قبل و بعد آن را هم بیاورید، یا نام کوتاه مقاله را در خط اول بنویسید (با /list ببینید).")
        return
    page = hits[0][0]
    rel = page.relative_to(ROOT)
    branch = f"telegram/fix-{msg['chat']['id']}-{msg['message_id']}".replace("-100", "g")
    fresh_branch(branch)
    changed = [str(rel)]
    page.write_text(pat.sub(lambda _: new, page.read_text(encoding="utf-8"), count=1), encoding="utf-8")
    book = ROOT / "docs/books/horizons-of-safety/Horizons-of-Safety.md"
    if "books/horizons-of-safety/chapters" in str(rel) and book.exists():
        text = book.read_text(encoding="utf-8")
        if len(pat.findall(text)) == 1:  # keep the one-file manuscript in step
            book.write_text(pat.sub(lambda _: new, text, count=1), encoding="utf-8")
            changed.append(str(book.relative_to(ROOT)))
    url_path = str(rel.relative_to("docs").with_suffix("")).removesuffix("/index").removesuffix("index")
    page_url = f"{SITE}/{url_path}/".replace("//", "/").replace(":/", "://")
    body = (f"اصلاح متن از گروه تلگرام، ارسال‌شده توسط **{sender(msg)}**.\n\n"
            f"صفحه: {page_url}\n\n**متن فعلی:**\n> {old}\n\n**متن پیشنهادی:**\n> {new}\n\n"
            f"<!-- page: {page_url} -->\n---\n_ساخته‌شده خودکار توسط {BOT}_")
    url = open_pr(branch, f"اصلاح متن: {page.parent.name if page.name == 'index.md' else page.stem}", body, changed)
    reply(msg, f"✅ درخواست اصلاح ثبت شد و منتظر تأیید مدیر است:\n{url}")


def cmd_list(msg: dict):
    items = lib.articles()
    lines = [f"{lib.fa(a['n'])}. {a['title']}\n    {lib.fa_date(a['date'])} · {lib.fa(a['minutes'])} دقیقه · /a{a['n']}"
             for a in reversed(items)]
    reply(msg, f"📋 مقاله‌های کتابخانه ({lib.fa(len(items))}، تازه‌ترین بالا)\n"
               "برای خلاصه و سرفصل‌های هر مقاله روی /a… کنار آن بزنید.\n\n" + "\n\n".join(lines) +
          f"\n\n📘 کتاب: /book\n🌐 {SITE}/articles/")


def neighbours(prefix: str, n: int, total: int, word: str) -> str:
    links = ([f"{word} قبلی /{prefix}{n - 1}"] if n > 1 else []) + ([f"{word} بعدی /{prefix}{n + 1}"] if n < total else [])
    return ("\n" + " · ".join(links)) if links else ""


def duration(minutes: int) -> str:
    if minutes < 90:
        return f"{lib.fa(minutes)} دقیقه"
    return f"{lib.fa(round(minutes / 60))} ساعت"


def cmd_article_info(msg: dict, n: int):
    items = lib.articles()
    a = next((x for x in items if x["n"] == n), None)
    if not a:
        reply(msg, f"⚠️ مقالهٔ شمارهٔ {lib.fa(n)} نیست. فهرست: /list")
        return
    parts = [f"📄 {a['title']}"]
    if a["description"]:
        parts.append(a["description"])
    meta = [x for x in (a["author"] and f"✍️ {a['author']}", a["date"] and f"📅 {lib.fa_date(a['date'])}",
                        f"⏱ {lib.fa(a['minutes'])} دقیقه مطالعه ({lib.fa(a['words'])} کلمه)") if x]
    parts.append("\n".join(meta))
    if a["tags"]:
        parts.append("🏷 موضوع‌ها: " + "، ".join(a["tags"]))
    if a["headings"]:
        parts.append("📑 سرفصل‌ها:\n" + "\n".join(f"• {h}" for h in a["headings"][:25]) +
                     ("\n…" if len(a["headings"]) > 25 else ""))
    if a["downloads"]:
        parts.append(f"⬇️ {lib.fa(a['downloads'])} فایل قابل دانلود در صفحهٔ مقاله")
    parts.append(f"🌐 {a['url']}\nنام کوتاه: {a['slug']}\n"
                 f"غلطی دیدید؟ /fix" + neighbours("a", n, len(items), "مقالهٔ"))
    reply(msg, "\n\n".join(parts))


def cmd_book(msg: dict):
    bk = lib.book()
    lines = [f"{lib.fa(c['n'])}. {c['title']}  /c{c['n']}" for c in bk["chapters"]]
    reply(msg, f"📘 {bk['title']}\n{bk['description']}\n\n"
               f"{lib.fa(len(bk['chapters']))} بخش · حدود {duration(lib.minutes(bk['words']))} مطالعه\n"
               "برای سرفصل‌های هر فصل روی /c… کنار آن بزنید.\n\n" + "\n".join(lines) + f"\n\n🌐 {bk['url']}")


def cmd_chapter_info(msg: dict, n: int):
    bk = lib.book()
    c = next((x for x in bk["chapters"] if x["n"] == n), None)
    if not c:
        reply(msg, f"⚠️ فصل شمارهٔ {lib.fa(n)} نیست. فهرست: /book")
        return
    parts = [f"📘 {bk['title']}\n{c['title']}",
             f"⏱ {lib.fa(c['minutes'])} دقیقه مطالعه ({lib.fa(c['words'])} کلمه)"]
    if c["headings"]:
        parts.append("📑 سرفصل‌ها:\n" + "\n".join(f"• {h}" for h in c["headings"][:30]) +
                     ("\n…" if len(c["headings"]) > 30 else ""))
    parts.append(f"🌐 {c['url']}\nهمهٔ فصل‌ها: /book" + neighbours("c", n, len(bk["chapters"]), "بخش"))
    reply(msg, "\n\n".join(parts))


def cmd_topics(msg: dict):
    tp = lib.topics(lib.articles())
    lines = [f"🏷 {t} ({lib.fa(len(arts))}): " + " ".join(f"/a{a['n']}" for a in arts) for t, arts in tp.items()]
    reply(msg, f"🏷 موضوع‌های کتابخانه ({lib.fa(len(tp))})\n\n" + "\n".join(lines) +
          f"\n\n🌐 {SITE}/articles/topics/")


def cmd_search(msg: dict, term: str):
    term = term.strip()
    if not term:
        reply(msg, SEARCH_PROMPT)
        return
    if len(term) < 2:
        reply(msg, "⚠️ دست‌کم دو حرف بنویسید.")
        return
    hits = lib.search(term)
    if not hits:
        reply(msg, f"🔎 «{term}» در مطالب کتابخانه پیدا نشد.")
        return
    lines = [f"• {t} ({lib.fa(n)} بار)\n  {u}" for t, u, n in hits[:15]]
    more = f"\n\n… و {lib.fa(len(hits) - 15)} صفحهٔ دیگر" if len(hits) > 15 else ""
    reply(msg, f"🔎 «{term}» در {lib.fa(len(hits))} صفحه:\n\n" + "\n".join(lines) + more)


def cmd_library(msg: dict):
    items, bk = lib.articles(), lib.book()
    tp = lib.topics(items)
    total = sum(a["words"] for a in items) + bk["words"]
    latest = "\n".join(f"• {a['title']} ({lib.fa_date(a['date'])})  /a{a['n']}" for a in items[::-1][:3])
    try:
        prs = [p for p in json.loads(sh("gh", "pr", "list", "--state", "open", "--json", "number", check=False) or "[]")]
        issues = json.loads(sh("gh", "issue", "list", "--state", "open", "--json", "number", check=False) or "[]")
        repo = f"\n\n⏳ منتظر تأیید: {lib.fa(len(prs))} درخواست · 💬 نظرهای باز: {lib.fa(len(issues))}"
    except (json.JSONDecodeError, OSError):
        repo = ""
    reply(msg, f"📚 کتابخانهٔ اندیشه پنهان\n\n"
               f"📄 {lib.fa(len(items))} مقاله  /list\n"
               f"📘 ۱ کتاب با {lib.fa(len(bk['chapters']))} بخش  /book\n"
               f"🏷 {lib.fa(len(tp))} موضوع  /topics\n"
               f"⏱ حدود {duration(lib.minutes(total))} متن برای خواندن"
               f"{repo}\n\n🆕 تازه‌ترین مقاله‌ها:\n{latest}\n\n"
               f"💡 پیشنهادهای بهبود: /improve\n🌐 {SITE}")


def cmd_improve(msg: dict):
    items, bk = lib.articles(), lib.book()
    important, suggested = lib.improvements(items, bk)
    try:
        prs = json.loads(sh("gh", "pr", "list", "--state", "open", "--json", "title,url,createdAt", check=False) or "[]")
        now = dt.datetime.now(dt.timezone.utc)
        for p in prs:
            age = (now - dt.datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00"))).days
            if age >= 3:
                important.append(f"درخواست «{p['title']}» {lib.fa(age)} روز است منتظر تأیید مانده:\n{p['url']}")
        issues = json.loads(sh("gh", "issue", "list", "--state", "open", "--json", "number", check=False) or "[]")
        if len(issues) >= 5:
            suggested.append(f"{lib.fa(len(issues))} نظر و پیشنهاد باز در گیت‌هاب جواب نگرفته‌اند.")
    except (json.JSONDecodeError, OSError, ValueError):
        pass
    if not important and not suggested:
        reply(msg, "✅ پیشنهادی برای بهبود پیدا نکردم؛ همه چیز مرتب است.")
        return
    parts = ["💡 پیشنهادهای بهبود کتابخانه\n(از روی محتوای فعلی سایت)"]
    if important:
        parts.append("🔴 مهم:\n" + "\n".join(f"• {x}" for x in important))
    if suggested:
        parts.append("🟡 پیشنهادی:\n" + "\n".join(f"• {x}" for x in suggested))
    parts.append("برای انجام هرکدام، به مدیر بگویید یا با /suggest ثبتش کنید.")
    reply(msg, "\n\n".join(parts))


def cmd_status(msg: dict):
    raw = sh("gh", "pr", "list", "--state", "open", "--json", "title,url,headRefName", check=False)
    prs = [p for p in json.loads(raw or "[]") if p["headRefName"].startswith("telegram/")]
    if not prs:
        reply(msg, "✅ هیچ درخواستی منتظر تأیید نیست.")
        return
    reply(msg, "⏳ منتظر تأیید مدیر:\n\n" + "\n\n".join(f"• {p['title']}\n{p['url']}" for p in prs))


def greet_new_members(msg: dict):
    for u in msg.get("new_chat_members", []):
        if u.get("is_bot"):
            continue
        reply(msg, WELCOME.format(name=u.get("first_name") or "دوست"))


def announce_merged():
    """Run on a merged pull request: tell the group the change is going live."""
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    pr = event["pull_request"]
    page = re.search(r"<!-- page: (\S+) -->", pr.get("body") or "")
    text = (f"🎉 تأیید و منتشر شد: {pr['title']}\n"
            f"تا چند دقیقهٔ دیگر روی سایت دیده می‌شود:\n{page.group(1) if page else SITE}")
    if CHAT_ID:
        try:
            tg("sendMessage", chat_id=CHAT_ID, text=text, disable_web_page_preview="true")
        except TelegramError as e:
            print(f"could not announce: {e}", file=sys.stderr)


# ------------------------------------------------------------------ main loop
def parse_command(text: str) -> tuple[str, str] | None:
    t = text.strip()
    m = re.match(r"^/(\w+)(?:@\w+)?[ \t]*(.*)", t, re.S)
    if m:
        return m.group(1).lower(), m.group(2)
    m = re.match(r"^#([\w\u200c]+)[ \t]*(.*)", t, re.S)
    if m and m.group(1) in KEYWORDS:
        return KEYWORDS[m.group(1)], m.group(2)
    if re.fullmatch(r"(سلام|درود|سلام علیکم|سلام ربات)[\s!.؟?]*", t):
        return "hello", ""
    return None


def first_line(text: str) -> str:
    return (text or "").split("\n", 1)[0].strip()


def prompt_answer(msg: dict, text: str) -> tuple[str, str] | None:
    """A reply to one of the bot's prompts, or bare "غلط: … / درست: …" lines."""
    src = msg.get("reply_to_message") or {}
    if (src.get("from") or {}).get("is_bot"):
        head = first_line(src.get("text"))
        if head == first_line(ARTICLE_PROMPT):
            return "article_here", ""
        if head == first_line(FIX_PROMPT):
            return "fix", text
        if head == first_line(SUGGEST_PROMPT):
            return "suggest_here", text
        if head == first_line(SEARCH_PROMPT):
            return "search", text
    if parse_fix(text) and re.match(r"\s*([^\n]*\n\s*)?(غلط|اشتباه)\s*[:：]", text):
        return "fix", text
    return None


def without_reply(msg: dict) -> dict:
    return {k: v for k, v in msg.items() if k != "reply_to_message"}


def cmd_article_or_prompt(msg: dict, arg: str):
    if msg.get("reply_to_message") or arg.strip() or msg.get("photo") or msg.get("document"):
        cmd_article(msg)
    else:  # a bare /article: ask for the article
        reply(msg, ARTICLE_PROMPT)


def handle(msg: dict):
    if msg.get("new_chat_members"):
        if str(msg["chat"]["id"]) == CHAT_ID:
            greet_new_members(msg)
        return
    text = msg.get("text") or msg.get("caption") or ""
    parsed = parse_command(text) or prompt_answer(msg, text)
    if not parsed:
        return
    cmd, arg = parsed
    if cmd == "id":
        reply(msg, f"شناسهٔ این گفت‌وگو: {msg['chat']['id']}\nشناسهٔ شما: {(msg.get('from') or {}).get('id')}")
        return
    simple = {"hello": GREETING, "start": GREETING, "help": HELP.format(site=SITE),
              "guide_article": GUIDE_ARTICLE, "guide_fix": GUIDE_FIX}
    if cmd in simple:
        reply(msg, simple[cmd])
        return
    # read-only answers about the library's current content
    read = {"library": lambda: cmd_library(msg), "list": lambda: cmd_list(msg),
            "book": lambda: cmd_book(msg), "topics": lambda: cmd_topics(msg),
            "search": lambda: cmd_search(msg, arg), "improve": lambda: cmd_improve(msg)}
    numbered = re.fullmatch(r"([ac])(\d{1,3})", cmd)
    if numbered:
        n = int(numbered.group(2))
        read[cmd] = (lambda: cmd_article_info(msg, n)) if numbered.group(1) == "a" else (lambda: cmd_chapter_info(msg, n))
    if cmd in read:
        try:
            read[cmd]()
        except Exception as e:
            print(f"error on message {msg.get('message_id')}: {e!r}", file=sys.stderr)
            reply(msg, "❌ متأسفانه در آماده کردن این جواب خطایی پیش آمد. مدیر سایت در جریان قرار گرفت.")
        return
    actions = {"article": lambda: cmd_article_or_prompt(msg, arg),
               "article_here": lambda: cmd_article(without_reply(msg)),
               "suggest_here": lambda: cmd_suggest(without_reply(msg), arg),
               "update": lambda: cmd_update(msg, arg),
               "fix": lambda: cmd_fix(msg, arg), "suggest": lambda: cmd_suggest(msg, arg),
               "status": lambda: cmd_status(msg)}
    if cmd not in actions:
        return
    if str(msg["chat"]["id"]) != CHAT_ID:
        print(f"ignored: chat {msg['chat']['id']} is not TELEGRAM_CHAT_ID", file=sys.stderr)
        reply(msg, "⛔ این ربات فقط در گروه کتابخانه کار می‌کند.")
        return
    if ALLOWED and str((msg.get("from") or {}).get("id")) not in ALLOWED:
        reply(msg, "⛔ شما اجازهٔ این کار را ندارید. از مدیر گروه بخواهید شناسهٔ شما را اضافه کند.")
        return
    try:
        actions[cmd]()
    except Exception as e:  # report and continue with the next message
        print(f"error on message {msg.get('message_id')}: {e!r}", file=sys.stderr)
        reply(msg, "❌ متأسفانه در ثبت این پیام خطایی پیش آمد. مدیر سایت در جریان قرار گرفت؛ "
                   "اگر عجله دارید، کمی بعد دوباره امتحان کنید.")
    finally:
        sh("git", "checkout", "-q", "-f", "main", check=False)
        sh("git", "clean", "-fdq", "docs", check=False)


def main():
    if not TOKEN and not DRY:
        sys.exit("TELEGRAM_BOT_TOKEN is not set")
    if "--announce-merged" in sys.argv:
        announce_merged()
        return
    if not DRY:
        sh("git", "config", "user.name", "telegram-bridge[bot]")
        sh("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
        sh("git", "fetch", "-q", "origin", "main")
        try:
            tg("setMyCommands", commands=json.dumps(
                [{"command": c, "description": d} for c, d in COMMANDS], ensure_ascii=False))
        except (TelegramError, OSError) as e:
            print(f"could not set the command menu: {e}", file=sys.stderr)
    # Answer what came in since the last run. If someone is talking to the bot,
    # stay and keep listening (long polling) so the conversation flows without
    # waiting for the next scheduled run; leave after LISTEN quiet seconds.
    start, active, offset, total = time.monotonic(), None, None, 0
    while True:
        if DRY:
            updates = json.loads(Path(os.environ["UPDATES_FILE"]).read_text(encoding="utf-8"))
        else:
            wait = 0 if active is None else max(1, int(min(50, LISTEN - (time.monotonic() - active))))
            try:
                updates = tg("getUpdates", offset=offset, timeout=wait,
                             allowed_updates=json.dumps(["message"]))["result"]
            except (TelegramError, OSError) as e:
                print(f"getUpdates failed: {e!r}", file=sys.stderr)
                break
        for upd in updates:
            offset = upd["update_id"] + 1
            msg = upd.get("message")
            if not msg:
                continue
            print(f"update {upd['update_id']}: chat {msg['chat']['id']} ({msg['chat'].get('type')}), "
                  f"text {(msg.get('text') or msg.get('caption') or '')[:30]!r}", flush=True)
            if msg.get("migrate_to_chat_id"):
                print(f"group migrated to supergroup: new chat id {msg['migrate_to_chat_id']}")
            try:
                handle(msg)
            except Exception as e:  # one bad message must not block the queue
                print(f"error on update {upd['update_id']}: {e!r}", file=sys.stderr)
        total += len(updates)
        if updates:
            active = time.monotonic()
        if DRY or active is None:
            break
        now = time.monotonic()
        if now - active >= LISTEN or now - start >= MAX_RUN:
            break
    if offset is not None and not DRY:
        try:
            tg("getUpdates", offset=offset, timeout=0, limit=1)  # mark as read
        except (TelegramError, OSError) as e:
            print(f"could not mark updates as read: {e!r}", file=sys.stderr)
    print(f"processed {total} update(s)")


if __name__ == "__main__":
    main()
