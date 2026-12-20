#!/usr/bin/env python3
"""Telegram group -> GitHub bridge for the library.

Runs in GitHub Actions and reads the messages the bot receives (Bot API
getUpdates, long polling). Each run listens for about an hour and then starts
the next run, so the bot is always on. Members need no technical knowledge:
commands are tappable /commands (typed Persian hashtags work too).

  /article, then any posts, photos, files and links, then /done
  (several articles in one go: /next, or /article again, between them)
                      -> a pull request with a draft in drafts/<id>/: every
                         message in order with its source (content.md), the
                         links apart from the text (links.md), images/, files/
  /edit[n], then material, then /done -> the same, to edit article n
  /cancel             -> drops the open draft
  /fetch (reply to a message with t.me post links, or /fetch_<message id>)
                      -> reads the posts from their public pages, skips those
                         already in the library, drafts the new ones
  /fix [slug]         with lines "غلط: …" and "درست: …" -> a pull request that
                      corrects that text wherever it is on the site
  /suggest <text>     (or as a reply to a message) -> an issue
  /library /list /a<n> /book /c<n> /topics /search /improve
                      -> answers about the library's current content
  /pin (group admins) -> posts and pins links to the site and every article,
                         and keeps that message current
  /status /id /help

With --announce-merged (run on a merged pull request) it tells the group that
the change is live, or that a draft reached the repository.

Environment:
  TELEGRAM_BOT_TOKEN      bot token from @BotFather (secret)
  TELEGRAM_CHAT_ID        id of the one group allowed to use the bridge
  TELEGRAM_ALLOWED_USERS  optional comma-separated user ids; empty = everyone
                          in that group
  GH_TOKEN                token for the gh CLI (the workflow's GITHUB_TOKEN)
  TELEGRAM_ALWAYS_ON      "false" to listen only while the schedule runs
  DRY_RUN=1, UPDATES_FILE, FILES_DIR   local testing without network or git
"""

from __future__ import annotations

import datetime as dt
import html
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
import channel_posts as cp  # noqa: E402
import library_info as lib  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = ROOT / "docs" / "articles"
REPO = os.environ.get("GITHUB_REPOSITORY", "saeedmfarid/horizons-of-safety")
SITE = "https://saeedmfarid.github.io/horizons-of-safety"

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
ALLOWED = {u.strip() for u in os.environ.get("TELEGRAM_ALLOWED_USERS", "").split(",") if u.strip()}
DRY = os.environ.get("DRY_RUN") == "1"
# GitHub's schedule is too unreliable for a chat bot, so by default each run
# listens for RUN_MINUTES and then starts the next run itself.
ALWAYS_ON = os.environ.get("TELEGRAM_ALWAYS_ON", "true").strip().lower() != "false"
RUN_MINUTES = int(os.environ.get("TELEGRAM_RUN_MINUTES") or 55)
LISTEN = int(os.environ.get("TELEGRAM_LISTEN_MINUTES") or 10) * 60  # without ALWAYS_ON: stay after the last message
MAX_BYTES = 20 * 1024 * 1024  # the Bot API lets bots download files up to 20 MB
API = f"https://api.telegram.org/bot{TOKEN}"

BOT = "ربات کتابخانهٔ اندیشه پنهان"

GREETING = """سلام 👋 من ربات کتابخانهٔ «اندیشه پنهان» هستم.

هر چیزی که اینجا برای کتابخانه بفرستید، به‌صورت «درخواست تغییر» برای مدیر سایت ثبت می‌شود و بعد از تأیید او روی سایت می‌رود. لازم نیست چیزی از گیت‌هاب یا برنامه‌نویسی بدانید.

برای دیدن کارهایی که می‌توانید بکنید، روی این بزنید:
/help"""

HELP = """📚 راهنمای ربات کتابخانه
روی هر دستور آبی بزنید:

✍️ مشارکت
/article  شروع ارسال مقالهٔ تازه
/next  مقالهٔ بعدی در همان ارسال (برای فرستادن چند مقاله یک‌جا)
/edit  شروع ویرایش یک مقالهٔ موجود
/done  پایان ارسال و ثبت
/fetch  آوردن پست‌های کانال از روی لینکشان
/fix  اصلاح سریع یک غلط
/suggest  نظر، نقد یا پیشنهاد
/status  کارهایی که منتظر تأیید مدیرند

📖 مطالب کتابخانه (همیشه به‌روز)
/library  نمای کلی و تازه‌ترین‌ها
/list  فهرست مقاله‌ها
/book  کتاب «افق‌های ایمنی» و فصل‌هایش
/topics  موضوع‌ها
/search  جست‌وجو در متن مقاله‌ها و کتاب
/improve  پیشنهادهای بهبود کتابخانه
/pin  پین کردن پیام کتابخانه (مدیران)

💬 فرستادن مقاله در پیوی ربات هم کار می‌کند (/article، فوروارد پست‌ها، /done)؛ برای وقتی که نمی‌خواهید گروه شلوغ شود.

📘 راهنمای کامل: /guide_article · /guide_edit · /guide_fetch · /guide_fix

🌐 سایت: {site}
هیچ چیزی بدون تأیید مدیر روی سایت نمی‌رود؛ پس نگران خراب شدن چیزی نباشید."""

START_NEW = """📥 ارسال مقالهٔ تازه شروع شد.

حالا هر چه مربوط به این مقاله است بفرستید یا از کانال فوروارد کنید: متن‌ها، عکس‌ها، فایل‌ها، لینک‌ها، منابع. هر تعداد و به هر ترتیب؛ لازم نیست جدا یا مرتبشان کنید.

زیر هر مورد که دریافت شد 👍 می‌گذارم.

📚 چند مقاله دارید؟ همه را در همین ارسال بفرستید: پست‌های مقالهٔ اول را فوروارد کنید، /next بزنید، پست‌های مقالهٔ دوم، /next، و همین‌طور تا آخر.
(یا همه را یک‌جا فوروارد کنید و بعد روی اولین پست هر مقاله Reply بزنید و /next بفرستید.)
🔢 پست‌های فقط‌شماره مثل 🔟 یا 1⃣1⃣ را خودم مرز مقاله‌ها می‌گیرم؛ با آن‌ها /next لازم نیست.

✅ همه تمام شد؟ /done (فقط یک بار، در آخر)
✖️ منصرف شدید؟ /cancel"""

NEXT_ARTICLE = """📄 مقالهٔ {n} شروع شد؛ مقالهٔ قبلی ذخیره شد.
پست‌های این مقاله را فوروارد کنید.

➡️ مقالهٔ بعدی: /next
✅ همه تمام شد: /done"""

START_EDIT = """✏️ ویرایش «{title}» شروع شد.

اصلاح‌ها، بخش‌های تازه، توضیح‌ها، فایل‌ها یا پست‌های کانال را بفرستید یا فوروارد کنید. اگر بخشی باید عوض شود، بنویسید کدام بخش و چه چیزی جایش بیاید؛ لازم نیست دقیق یا مرتب باشد.

زیر هر مورد که دریافت شد 👍 می‌گذارم.

✅ تمام شد؟ /done
✖️ منصرف شدید؟ /cancel"""

FIX_PROMPT = """✏️ اصلاح متن سایت
در پاسخ (Reply) به همین پیام، دو خط بنویسید:

غلط: متنی که الان در سایت هست
درست: متنی که باید جایش بیاید

راهنمای کامل: /guide_fix"""

SUGGEST_PROMPT = """💬 ثبت نظر یا پیشنهاد
نظر، نقد یا پیشنهادتان را در پاسخ (Reply) به همین پیام بنویسید."""

SEARCH_PROMPT = """🔎 جست‌وجو در کتابخانه
کلمه یا عبارتی را که دنبالش هستید در پاسخ (Reply) به همین پیام بنویسید."""

GUIDE_ARTICLE = """➕ راهنمای ارسال مقالهٔ تازه

۱. روی /article بزنید.
۲. هر چه مربوط به مقاله است بفرستید یا از کانال فوروارد کنید: چند پست پشت سر هم، عکس، فایل Word یا PDF، لینک‌ها و منابع.
   • لازم نیست چیزی را جدا یا مرتب کنید؛ ربات متن، لینک‌ها و فایل‌ها را خودش تفکیک می‌کند.
   • وسط کار می‌توانید توضیح هم بنویسید، مثلاً «این عکس جلد باشد».
   • می‌توانید چند پست را در کانال با هم انتخاب کنید و یک‌جا فوروارد کنید.
۳. وقتی تمام شد روی /done بزنید.

📚 چند مقاله با هم (مثلاً ۱۰ مقاله که هرکدام ۳ یا ۴ پست است)، به یکی از این دو روش:

روش ۱، پشت سر هم:
/article ← پست‌های مقالهٔ ۱ ← /next ← پست‌های مقالهٔ ۲ ← /next ← … ← /done

روش ۲، اول همه را فوروارد کنید، بعد علامت بزنید:
۱. همهٔ پست‌ها را یک‌جا فوروارد کنید.
۲. روی اولین پست مقالهٔ ۱ Reply بزنید و /article بفرستید.
۳. روی اولین پست هر مقالهٔ بعدی Reply بزنید و /next بفرستید (زیرش ✍ می‌گذارم).
۴. در آخر /done.

🔢 اگر پیش از هر مقاله یک پست فقط‌شماره هست (مثل 🔟، 1⃣1⃣، ۱۲)، /next هم لازم نیست: آن پست‌ها را هم فوروارد کنید، روی اولین‌شان Reply با /article بزنید و بعد /done. ربات هر پست شماره‌دار را شروع یک مقاله می‌گیرد.

ربات هر مقاله را جدا نگه می‌دارد.

همه با هم یک «پیش‌نویس» می‌شوند و برای مدیر فرستاده می‌شوند. مدیر آن را مرتب می‌کند و بعد از انتشار، خبرش را همین‌جا می‌دهم.

منصرف شدید؟ /cancel"""

GUIDE_FETCH = """🔗 آوردن پست‌های کانال از روی لینک

فهرستی از لینک پست‌های کانال دارید (مثلاً فهرست همهٔ مقاله‌ها)؟
۱. آن را در گروه بفرستید.
۲. ربات می‌پرسد؛ روی /fetch_… که می‌فرستد بزنید (یا روی همان پیام Reply بزنید و /fetch بفرستید).
۳. ربات همهٔ لینک‌ها را می‌خواند و می‌گوید:
   ✅ کدام‌ها از قبل در کتابخانه هستند
   🆕 کدام‌ها تازه‌اند؛ پست‌های فقط‌متنی کامل برای مدیر فرستاده می‌شوند
   📥 کدام‌ها را باید فوروارد کنید

⚠️ تلگرام متن کامل پست‌هایی را که عکس یا فایل دارند بیرون از برنامه نشان نمی‌دهد؛ از روی لینک فقط ابتدای آن‌ها خوانده می‌شود. آن‌ها را با /article فوروارد کنید."""

GUIDE_EDIT = """✏️ راهنمای ویرایش یک مقاله

۱. روی /edit بزنید و از فهرست، مقاله را انتخاب کنید.
۲. هر چه برای ویرایش لازم است بفرستید یا فوروارد کنید: متن اصلاح‌شده، بخش تازه، توضیح («پاراگراف دوم حذف شود»)، عکس، فایل یا پست کانال.
۳. وقتی تمام شد روی /done بزنید.

همه با هم برای مدیر فرستاده می‌شود تا اعمالش کند.

💡 فقط یک غلط کوچک است؟ /fix سریع‌تر است."""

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
    ("article", "شروع ارسال مقالهٔ تازه"),
    ("edit", "شروع ویرایش یک مقاله"),
    ("next", "مقالهٔ بعدی در همان ارسال"),
    ("done", "پایان ارسال و ثبت"),
    ("cancel", "لغو ارسال"),
    ("fetch", "آوردن پست‌های کانال از روی لینکشان"),
    ("fix", "اصلاح سریع یک غلط"),
    ("suggest", "ثبت نظر یا پیشنهاد"),
    ("status", "درخواست‌های منتظر تأیید"),
    ("library", "نمای کلی کتابخانه"),
    ("list", "فهرست مقاله‌ها"),
    ("book", "کتاب افق‌های ایمنی و فصل‌هایش"),
    ("topics", "موضوع‌ها"),
    ("search", "جست‌وجو در مطالب"),
    ("improve", "پیشنهادهای بهبود کتابخانه"),
    ("pin", "پین پیام کتابخانه (مدیران)"),
]

# Persian hashtag keywords -> commands (typed by hand; tapping a hashtag in
# Telegram searches for it, so the bot's own texts show the / commands)
KEYWORDS = {
    "راهنما": "help", "کمک": "help",
    "راهنما_مقاله": "guide_article", "راهنمای_مقاله": "guide_article",
    "راهنما_ویرایش": "guide_edit", "شروع": "article", "بعدی": "next", "مقاله_بعدی": "next", "پایان": "done", "تمام": "done",
    "لغو": "cancel", "پین": "pin", "بیاور": "fetch", "دریافت": "fetch",
    "راهنما_اصلاح": "guide_fix", "راهنمای_اصلاح": "guide_fix",
    "مقاله": "article", "مقاله_جدید": "article", "افزودن_مقاله": "article",
    "اصلاح": "fix", "ویرایش": "edit",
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
            # keep the answer in the run's log, so it can be checked later
            print(f"  -> reply to {msg['message_id']}:\n     " + text.replace("\n", "\n     "), flush=True)
            return
        except TelegramError as e:
            new_id = (e.body.get("parameters") or {}).get("migrate_to_chat_id")
            if new_id and new_id != chat:
                # the group became a supergroup and has a new id
                print(f"chat {chat} migrated to {new_id}", file=sys.stderr)
                chat = new_id
                text += f"\n\n(شناسهٔ جدید این گروه: {new_id})"
                continue
            print(f"could not answer in chat {chat}: {e}\n     unsent: " + text[:300].replace("\n", " | "), file=sys.stderr)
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
        # surrogatepass: an emoji is two UTF-16 units; looking at one half must not fail
        return u[a * 2:b * 2].decode("utf-16-le", "surrogatepass")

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


# ------------------------------------------------------------------ content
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
    sync_main(force=True)
    sh("git", "checkout", "-q", "-B", branch, "origin/main")


_synced = 0.0


def sync_main(force: bool = False):
    """A run lasts up to an hour: follow main so answers and new branches are current."""
    global _synced
    if DRY or (not force and time.monotonic() - _synced < 30):
        return
    before = sh("git", "rev-parse", "HEAD", check=False)
    sh("git", "fetch", "-q", "origin", "main", check=False)
    sh("git", "checkout", "-q", "-f", "-B", "main", "origin/main", check=False)
    sh("git", "clean", "-fdq", "docs", "drafts", check=False)
    _synced = time.monotonic()
    if before != sh("git", "rev-parse", "HEAD", check=False):
        refresh_pin_quietly()  # the library changed


# ------------------------------------------------------------------ commands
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


def grouped(items: list[dict]) -> list[tuple[str, list[dict]]]:
    """Articles by their group, in the order of the site's menu; newest first in each."""
    order = list(dict.fromkeys(lib.groups().values()))
    out = [(g, [a for a in reversed(items) if a["group"] == g]) for g in order]
    rest = [a for a in reversed(items) if a["group"] not in order]
    return [(g, xs) for g, xs in out if xs] + ([("📄 دیگر مقاله‌ها", rest)] if rest else [])


def level_line(a: dict) -> str:
    return f"{lib.LEVELS[a['level']]} {a['level']} · ⏱ {lib.fa(a['minutes'])} دقیقه"


def cmd_list(msg: dict):
    items = lib.articles()
    parts = [f"{g}\n" + "\n".join(f"{lib.fa(a['n'])}. {a['title']}\n    {level_line(a)} · /a{a['n']}" for a in xs)
             for g, xs in grouped(items)]
    reply(msg, f"📋 مقاله‌های کتابخانه ({lib.fa(len(items))})، دسته‌به‌دسته\n"
               "🟢 عمومی · 🟡 متوسط · 🔴 تخصصی؛ زمان‌ها تقریبی است.\n"
               "برای خلاصه و سرفصل‌های هر مقاله روی /a… کنار آن بزنید.\n\n" + "\n\n".join(parts) +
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
                        a["group"] and f"🗂 دسته: {a['group']}",
                        f"{lib.LEVELS[a['level']]} سطح: {a['level']}",
                        f"⏱ حدود {lib.fa(a['minutes'])} دقیقه مطالعه ({lib.fa(a['words'])} کلمه)") if x]
    parts.append("\n".join(meta))
    if a["tags"]:
        parts.append("🏷 موضوع‌ها: " + "، ".join(a["tags"]))
    if a["headings"]:
        parts.append("📑 سرفصل‌ها:\n" + "\n".join(f"• {h}" for h in a["headings"][:25]) +
                     ("\n…" if len(a["headings"]) > 25 else ""))
    if a["downloads"]:
        parts.append(f"⬇️ {lib.fa(a['downloads'])} فایل قابل دانلود در صفحهٔ مقاله")
    parts.append(f"🌐 {a['url']}\nنام کوتاه: {a['slug']}\n"
                 f"✏️ ویرایش این مقاله: /edit{n} · غلط کوچک: /fix" + neighbours("a", n, len(items), "مقالهٔ"))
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
    open_ = [m for m in SESSIONS.values() if m["chat"] == str(msg["chat"]["id"])]
    text = ""
    if open_:
        text += "📥 در حال ارسال (هنوز /done نخورده):\n" + "\n".join(
            f"• {m['user_name']}: {session_label(m)} ({lib.fa(m['count'])} مورد)" for m in open_) + "\n\n"
    if prs:
        text += "⏳ منتظر تأیید مدیر:\n\n" + "\n\n".join(f"• {p['title']}\n{p['url']}" for p in prs)
    reply(msg, text.strip() or "✅ هیچ درخواستی منتظر تأیید نیست.")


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
    changed = sh("git", "diff", "--name-only", "HEAD^1", "HEAD", check=False).split()
    if changed and not any(f.startswith(("docs/", "mkdocs.yml")) for f in changed):
        text = f"📥 به مخزن رسید: {pr['title']}\nمدیر آن را آماده می‌کند؛ بعد از انتشار خبر می‌دهم."
    else:
        text = (f"🎉 تأیید و منتشر شد: {pr['title']}\n"
                f"تا چند دقیقهٔ دیگر روی سایت دیده می‌شود:\n{page.group(1) if page else SITE}")
    if CHAT_ID:
        try:
            tg("sendMessage", chat_id=CHAT_ID, text=text, disable_web_page_preview="true")
        except TelegramError as e:
            print(f"could not announce: {e}", file=sys.stderr)
        refresh_pin_quietly()


# ------------------------------------------------------------------ pinned message
# /pin (group admins) posts and pins a message with links to the site, every
# article, the book and the topics. The bot keeps that message current: it
# edits it when the library changes (at the start of each run, when main
# moves during a run, and after a merge).
PIN_HEAD = "📚 کتابخانهٔ اندیشه پنهان"


def pin_text() -> str:
    def a(url: str, label: str) -> str:
        return f'<a href="{html.escape(url)}">{html.escape(label)}</a>'

    items, bk = lib.articles(), lib.book()
    head = (f"<b>{PIN_HEAD}</b>\n"
            f"همهٔ مقاله‌ها و کتاب‌ها، رایگان و یک‌جا:\n🌐 {a(SITE + '/', 'ورود به کتابخانه')}\n\n"
            f"📘 کتاب: {a(bk['url'], bk['title'])} ({lib.fa(len(bk['chapters']))} بخش)\n\n"
            f"📄 مقاله‌ها ({lib.fa(len(items))})، دسته‌به‌دسته · 🟢 عمومی 🟡 متوسط 🔴 تخصصی:\n")
    tail = (f"\n\n🏷 {a(SITE + '/articles/topics/', 'مرور موضوعی')} · "
            f"💬 {a(SITE + '/contribute/', 'نظر و مشارکت')}\n"
            "🤖 راهنمای ربات: /help")
    lines = []
    for g, xs in grouped(items):
        lines += [f"\n<b>{html.escape(g)}</b>"] + [
            f"{lib.LEVELS[x['level']]} {a(x['url'], x['title'])} · {lib.fa(x['minutes'])} دقیقه" for x in xs]
    while lines and len(head + "\n".join(lines) + tail) > 3900:  # a message holds 4096 characters
        lines = lines[:-1]
    more = len(items) - sum(1 for x in lines if "<a " in x)
    if more:
        lines.append(f"… و {lib.fa(more)} مقالهٔ دیگر: {a(SITE + '/articles/', 'فهرست کامل')}")
    return head + "\n".join(lines) + tail


def plain(markup: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", markup)).strip()


_bot_id = None


def bot_id() -> int | None:
    global _bot_id
    if _bot_id is None:
        _bot_id = tg("getMe")["result"]["id"]
    return _bot_id


def refresh_pin(create: bool = False) -> str:
    """Bring the pinned library message up to date. Returns what was done."""
    if not CHAT_ID:
        return ""
    text = pin_text()
    pinned = tg("getChat", chat_id=CHAT_ID)["result"].get("pinned_message") or {}
    ours = (pinned.get("from") or {}).get("id") == bot_id() and (pinned.get("text") or "").startswith(PIN_HEAD)
    if ours:
        if (pinned.get("text") or "").strip() == plain(text):
            return "unchanged"
        tg("editMessageText", chat_id=CHAT_ID, message_id=pinned["message_id"], text=text,
           parse_mode="HTML", disable_web_page_preview="true")
        print(f"pinned message {pinned['message_id']} updated")
        return "updated"
    if not create:
        return ""
    sent = tg("sendMessage", chat_id=CHAT_ID, text=text, parse_mode="HTML",
              disable_web_page_preview="true")["result"]
    tg("pinChatMessage", chat_id=CHAT_ID, message_id=sent["message_id"])
    print(f"pinned message {sent['message_id']}")
    return "pinned"


def refresh_pin_quietly():
    try:
        refresh_pin()
    except (TelegramError, OSError) as e:
        print(f"could not update the pinned message: {e}", file=sys.stderr)


def cmd_pin(msg: dict):
    user = (msg.get("from") or {}).get("id")
    status = tg("getChatMember", chat_id=msg["chat"]["id"], user_id=user)["result"].get("status")
    if status not in ("creator", "administrator"):
        reply(msg, "⛔ پین کردن فقط کار مدیران گروه است.")
        return
    sync_main(force=True)
    try:
        done = refresh_pin(create=True)
    except TelegramError as e:
        reply(msg, f"❌ نتوانستم پیام را پین کنم. ربات باید در گروه اجازهٔ «Pin messages» داشته باشد.\n({e})")
        return
    reply(msg, {"pinned": "📌 پیام کتابخانه پین شد. با هر مقالهٔ تازه خودم به‌روزش می‌کنم.",
                "updated": "📌 پیام پین‌شده به‌روز شد.",
                "unchanged": "📌 پیام پین‌شده همین حالا به‌روز است."}.get(done, "📌 انجام شد."))


# ------------------------------------------------------------------ drafts
# /article and /edit open a "draft": everything the member then sends or
# forwards is collected, sorted into text, links and files, and committed to
# a branch telegram/draft-<id> under drafts/<id>/. /done opens one pull
# request with it for the admin to turn into an article. The branch holds the
# state, so a draft survives from one run to the next.
SESSIONS: dict[tuple[str, str], dict] = {}   # (chat id, user id) -> session.json
PENDING: dict[tuple[str, str], list[dict]] = {}
# posts sent outside a draft (forwarded, with media, or number posts), per
# chat: /article as a reply to one of them takes it and what its sender and
# the one who replied sent after it. Kept from run to run in the file
# TELEGRAM_INBOX (the workflow keeps it in the Actions cache, not the repo).
RECENT: dict[str, list[dict]] = {}
INBOX = os.environ.get("TELEGRAM_INBOX", "")
KEEP_HOURS = 48
MSG_KEYS = ("message_id", "date", "text", "caption", "entities", "caption_entities", "photo", "document",
            "video", "audio", "voice", "animation", "forward_origin", "forward_date", "forward_from_chat",
            "forward_from_message_id", "media_group_id")


def remember(msg: dict):
    """Keep a post sent outside a draft, for a later /article reply."""
    text = msg.get("text") or msg.get("caption") or ""
    media = any(msg.get(k) for k in ("photo", "document", "video", "audio", "voice", "animation"))
    if not (msg.get("forward_origin") or msg.get("forward_date") or media or is_number_post(text)):
        return  # ordinary chat is not kept
    slim = {k: msg[k] for k in MSG_KEYS if k in msg}
    u = msg.get("from") or {}
    slim["from"] = {k: u[k] for k in ("id", "first_name", "last_name") if k in u}
    slim["chat"] = {"id": msg["chat"]["id"]}
    kept = RECENT.setdefault(str(msg["chat"]["id"]), [])
    kept.append(slim)
    del kept[:-500]


def take_after(msg: dict, src: dict) -> list[dict]:
    """The posts after src from src's sender or from msg's sender, taken out of RECENT."""
    users = {str((src.get("from") or {}).get("id")), str((msg.get("from") or {}).get("id"))}
    kept = RECENT.get(str(msg["chat"]["id"]), [])
    later = [m for m in kept if m["message_id"] > src["message_id"] and str((m.get("from") or {}).get("id")) in users]
    RECENT[str(msg["chat"]["id"])] = [m for m in kept if m not in later and m["message_id"] != src["message_id"]]
    return later


MAX_READ_BACK = 600  # messages


def worth_keeping(msg: dict) -> bool:
    """A forwarded channel post, a post with media, or a number post; not chat or the bot's own words."""
    text = msg.get("text") or msg.get("caption") or ""
    o = msg.get("forward_origin") or {}
    if text.startswith("/") or (o.get("sender_user") or {}).get("is_bot") or (msg.get("from") or {}).get("is_bot"):
        return False
    media = any(msg.get(k) for k in ("photo", "document", "video", "audio", "voice", "animation"))
    return o.get("type") in ("channel", "chat") or bool(msg.get("forward_from_chat")) or media or is_number_post(text)


def read_back(msg: dict, src: dict) -> tuple[list[dict], str]:
    """The posts in the group between src and msg, read by forwarding each one to the
    member's private chat with the bot (and deleting it there at once): a bot cannot
    read a group's history, but a forwarded copy carries the whole post. Returns the
    posts and, if the member's private chat is closed to the bot, a hint."""
    chat, me = msg["chat"]["id"], (msg.get("from") or {}).get("id")
    first, last = src["message_id"] + 1, msg["message_id"] - 1
    out, errors = [], {}
    for mid in range(first, min(last, first + MAX_READ_BACK - 1) + 1):
        try:
            copy = tg("forwardMessage", chat_id=me, from_chat_id=chat, message_id=mid,
                      disable_notification="true")["result"]
        except TelegramError as e:
            text = str(e).lower()
            print(f"read back {mid}: {e}", file=sys.stderr)
            if "can't initiate" in text or "chat not found" in text or "blocked" in text or "forbidden" in text:
                return out, ("🔒 برای خواندن پست‌هایی که پیش‌تر فرستاده شده‌اند، یک بار ربات را در پیوی باز کنید و Start بزنید"
                             + (f": https://t.me/{bot_username()}" if bot_username() else "")
                             + "\nبعد دوباره روی همان پست Reply با /article بزنید.\n\n" + DM_HINT)
            if "protected" in text:
                return out, ("🔒 در تنظیمات این گروه «Restrict saving content» روشن است؛ تلگرام فوروارد پیام‌های گروه را "
                             "حتی برای ربات اجازه نمی‌دهد، پس پست‌های قبلی را نمی‌توانم بخوانم.\n\n" + DM_HINT)
            reason = e.body.get("description", str(e)) if isinstance(e.body, dict) else str(e)
            errors[reason] = errors.get(reason, 0) + 1
            continue  # a deleted message or a service message
        try:
            tg("deleteMessage", chat_id=me, message_id=copy["message_id"])
        except (TelegramError, OSError):
            pass
        copy["message_id"], copy["chat"] = mid, {"id": chat}
        if worth_keeping(copy):
            out.append(copy)
        time.sleep(0.05)
    if not out and errors:  # nothing could be read: say why
        why = max(errors, key=errors.get)
        return out, f"⚠️ پست‌های قبلی خوانده نشدند. پاسخ تلگرام: {why}\n\n" + DM_HINT
    return out, ""


DM_HINT = ("💡 راه دیگر: پست‌ها را مستقیم از کانال در پیوی ربات فوروارد کنید. در پیوی هم /article، فوروارد پست‌ها "
           "(همراه پست‌های شماره) و در آخر /done کار می‌کند و نتیجه مثل گروه برای مدیر فرستاده می‌شود.")


def bot_username() -> str:
    try:
        return tg("getMe")["result"].get("username") or ""
    except (TelegramError, OSError):
        return ""


_members: dict[str, bool] = {}


def is_member(user_id) -> bool:
    """Whether a user is in the library group (who may use the bot in a private chat)."""
    key = str(user_id)
    if key not in _members:
        try:
            status = tg("getChatMember", chat_id=CHAT_ID, user_id=key)["result"]["status"]
        except (TelegramError, OSError):
            status = ""
        _members[key] = status in ("creator", "administrator", "member", "restricted")
    return _members[key]


def load_inbox():
    if not INBOX or not Path(INBOX).exists():
        return
    try:
        data = json.loads(Path(INBOX).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"could not read the inbox: {e!r}", file=sys.stderr)
        return
    oldest = time.time() - KEEP_HOURS * 3600
    for chat, msgs in data.items():
        RECENT[chat] = [m for m in msgs if m.get("date", 0) >= oldest]
    print(f"inbox: {sum(len(v) for v in RECENT.values())} posts from earlier runs")


def save_inbox():
    if not INBOX:
        return
    try:
        Path(INBOX).write_text(json.dumps({c: m for c, m in RECENT.items() if m}, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        print(f"could not save the inbox: {e!r}", file=sys.stderr)
URL = re.compile(r"https?://[^\s<>()\[\]«»\"']+[^\s<>()\[\]«»\"'.,;:!?،؛]")


def session_key(msg: dict) -> tuple[str, str]:
    return str(msg["chat"]["id"]), str((msg.get("from") or {}).get("id"))


def session_label(meta: dict) -> str:
    if meta["kind"] == "edit":
        return f"ویرایش «{meta['target_title']}»"
    return "دریافت پست‌ها" if meta["kind"] == "import" else "مقالهٔ تازه"


def load_sessions():
    """Find drafts that were started but not finished, in earlier runs too."""
    out = sh("git", "ls-remote", "--heads", "origin", "refs/heads/telegram/draft-*", check=False)
    for line in out.splitlines():
        branch = line.split()[-1].removeprefix("refs/heads/")
        sh("git", "fetch", "-q", "origin", f"+{branch}:refs/remotes/origin/{branch}", check=False)
        draft_id = branch.removeprefix("telegram/draft-")
        raw = sh("git", "show", f"origin/{branch}:drafts/{draft_id}/session.json", check=False)
        try:
            meta = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if meta.get("status") == "open":
            SESSIONS[(meta["chat"], meta["user"])] = meta
    if SESSIONS:
        print(f"open drafts: {', '.join(m['id'] for m in SESSIONS.values())}")


def checkout_draft(meta: dict):
    if DRY:
        return
    sh("git", "fetch", "-q", "origin", f"+{meta['branch']}:refs/remotes/origin/{meta['branch']}")
    sh("git", "checkout", "-q", "-f", "-B", meta["branch"], f"origin/{meta['branch']}")


def save_draft(meta: dict, message: str):
    folder = ROOT / meta["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "session.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sh("git", "add", "--", meta["folder"])
    sh("git", "commit", "-q", "-m", message)
    sh("git", "push", "-q", "--force", "origin", f"HEAD:refs/heads/{meta['branch']}")  # the bot owns this branch


def start_draft(msg: dict, kind: str, slug: str | None = None, quiet: bool = False) -> dict | None:
    key = session_key(msg)
    if key in SESSIONS and kind == "new" and SESSIONS[key]["kind"] in ("new", "import"):
        next_article(msg)  # /article again: the next of several articles
        return None
    if key in SESSIONS:
        reply(msg, f"⚠️ شما یک ارسال باز دارید ({session_label(SESSIONS[key])}، "
                   f"{lib.fa(SESSIONS[key]['count'])} مورد).\nاول آن را تمام کنید: /done\nیا لغوش کنید: /cancel")
        return None
    title = ""
    if kind == "edit":
        title = next((a["title"] for a in lib.articles() if a["slug"] == slug), slug)
    draft_id = f"{dt.date.today().isoformat()}-{msg['message_id']}"
    meta = {"id": draft_id, "kind": kind, "target": slug, "target_title": title,
            "chat": key[0], "user": key[1], "user_name": sender(msg),
            "branch": f"telegram/draft-{draft_id}", "folder": f"drafts/{draft_id}",
            "started": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "status": "open", "count": 0, "files": 0, "links": [],
            "items": {}, "starts": []}
    fresh_branch(meta["branch"])
    folder = ROOT / meta["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "content.md").write_text(
        f"# {'ویرایش: ' + title if kind == 'edit' else 'پست‌های دریافت‌شده از کانال' if kind == 'import' else 'پیش‌نویس مقالهٔ تازه'}\n\n"
        f"فرستنده: {meta['user_name']} · گروه تلگرام کتابخانه\n", encoding="utf-8")
    save_draft(meta, f"پیش‌نویس {draft_id}: شروع")
    SESSIONS[key] = meta
    if quiet:
        return meta
    src = msg.get("reply_to_message")
    taken, hint = [], ""
    if src and not (src.get("from") or {}).get("is_bot"):
        # /article as a reply: that post, and what was forwarded after it
        taken = [src] + take_after(msg, src)
        hint = ""
        if len(taken) == 1 and msg["message_id"] - src["message_id"] > 1:
            # sent before the bot kept such posts: read them back from the group
            reply(msg, "⏳ پست‌های بعد از این پیام را می‌خوانم؛ چند دقیقه طول می‌کشد…")
            more, hint = read_back(msg, src)
            if hint:  # the member's private chat is closed to the bot: start over later
                SESSIONS.pop(key, None)
                sh("git", "push", "-q", "origin", "--delete", meta["branch"], check=False)
                reply(msg, hint)
                return None
            taken += more
        PENDING.setdefault(key, []).extend(taken)
    text = START_EDIT.format(title=title) if kind == "edit" else START_NEW
    numbers = sum(1 for m in taken if is_number_post(m.get("text") or m.get("caption")))
    if len(taken) > 1:
        how = (f"🔢 {lib.fa(numbers)} پست شماره‌دار دیدم؛ هرکدام را شروع یک مقالهٔ تازه می‌گیرم. لازم نیست /next بزنید.\n"
               if numbers and kind == "new" else
               "📚 چند مقاله است؟ روی اولین پست هر مقالهٔ بعدی Reply بزنید و /next بفرستید.\n")
        text = (f"📥 ارسال شروع شد و {lib.fa(len(taken))} پیامی را که از این پست به بعد فرستاده بودید برداشتم.\n\n" + how +
                "پست دیگری هم مانده؟ همین حالا فوروارد کنید.\n\n✅ همه تمام شد؟ /done\n✖️ منصرف شدید؟ /cancel")
    reply(msg, text)
    return meta


def next_article(msg: dict):
    """A new article starts here: at the post /next replies to, else at what comes next."""
    key = session_key(msg)
    meta = SESSIONS.get(key)
    src = msg.get("reply_to_message")
    if src and (src.get("from") or {}).get("is_bot"):
        src = None
    if not meta:
        if src:  # forwarded first, marked after: /next on the first post starts the draft too
            start_draft(msg, "new")
            return
        reply(msg, "⚠️ ارسال بازی ندارید. برای شروع: /article")
        return
    if meta["kind"] == "edit":
        reply(msg, f"⚠️ /next فقط در ارسال مقالهٔ تازه است؛ الان {session_label(meta)} باز است.\n"
                   "تمامش کنید: /done · لغو: /cancel")
        return
    starts = set(meta.setdefault("starts", []))
    if src:
        n = meta.setdefault("items", {}).get(str(src["message_id"]))
        if not n:
            reply(msg, "⚠️ این پیام در ارسال شما نیست. روی اولین پستِ همان مقاله که در این ارسال فرستاده‌اید Reply بزنید.")
            return
    else:
        n = meta["count"] + 1
        if n in starts or meta["count"] == 0:
            reply(msg, "⚠️ برای این مقاله هنوز چیزی نفرستاده‌اید؛ پست‌هایش را فوروارد کنید.")
            return
    if n == 1 or n in starts:
        reply(msg, "✔️ از این پست، از قبل یک مقالهٔ جدا شروع می‌شود.")
        return
    starts.add(n)
    meta["starts"] = sorted(starts)
    checkout_draft(meta)
    save_draft(meta, f"پیش‌نویس {meta['id']}: مرز مقاله در مورد {n}")
    k = 1 + sum(1 for x in meta["starts"] if x <= n)
    if src:
        react(src, "✍")
        reply(msg, f"📄 از این پست، مقالهٔ {lib.fa(k)} شروع می‌شود. "
                   f"تا حالا {lib.fa(1 + len(meta['starts']))} مقاله.\n\n✅ همه تمام شد؟ /done")
    else:
        reply(msg, NEXT_ARTICLE.format(n=lib.fa(k)))


NUMBER_POST = re.compile(r"[\s\d۰-۹٠-٩\u20e3\ufe0f🔟#.\-–_*()]{1,24}")


def is_number_post(text: str) -> bool:
    """A post that is only a number, like «🔟», «1⃣1⃣» or «۱۲»: the channel's mark between articles."""
    t = (text or "").strip()
    return bool(t) and bool(NUMBER_POST.fullmatch(t)) and bool(re.search(r"[\d۰-۹٠-٩🔟]", t))


def mark_articles(meta: dict) -> int:
    """Put a heading «📄 مقالهٔ k» before the first item of each article. Returns how many articles.
    An article starts at each /next and at each number post (see is_number_post)."""
    marks = set(meta.get("starts") or []) | set(meta.get("numbers") or [])
    starts = sorted({1} | {x for x in marks if x <= meta["count"]})
    if len(starts) < 2:
        return 1
    path = ROOT / meta["folder"] / "content.md"
    text = path.read_text(encoding="utf-8")
    for k, n in reversed(list(enumerate(starts, 1))):
        head = f"\n## مورد {lib.fa(n)}\n"
        text = text.replace(head, f"\n\n---\n\n# 📄 مقالهٔ {lib.fa(k)}\n{head}", 1)
    path.write_text(text, encoding="utf-8")
    return len(starts)


def forward_source(msg: dict) -> str:
    o = msg.get("forward_origin") or {}
    chat = o.get("chat") or o.get("sender_chat") or msg.get("forward_from_chat") or {}
    when = o.get("date") or msg.get("forward_date") or msg.get("date")
    day = lib.fa_date(dt.datetime.fromtimestamp(when, dt.timezone.utc).date().isoformat()) if when else ""
    if chat:
        mid = o.get("message_id") or msg.get("forward_from_message_id")
        link = f" · https://t.me/{chat['username']}/{mid}" if chat.get("username") and mid else ""
        return f"فوروارد از «{chat.get('title') or chat.get('username')}»، {day}{link}"
    user = o.get("sender_user") or msg.get("forward_from")
    if user or o.get("sender_user_name"):
        name = (user or {}).get("first_name") or o.get("sender_user_name")
        return f"فوروارد از {name}، {day}"
    return f"نوشتهٔ {sender(msg)}، {day}"


def safe_name(name: str) -> str:
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    stem = re.sub(r"[^\w\-\u200c]+", "-", stem).strip("-")[:70] or "file"
    ext = re.sub(r"[^\w]+", "", ext)[:8]
    return f"{stem}.{ext}" if ext else stem


def add_to_draft(meta: dict, msg: dict) -> list[str]:
    """Append one message to the draft. Returns notes for the member, if any."""
    folder = ROOT / meta["folder"]
    meta["count"] += 1
    n = meta["count"]
    meta.setdefault("items", {})[str(msg["message_id"])] = n
    if meta["kind"] == "new" and is_number_post(msg.get("text") or msg.get("caption")):
        meta.setdefault("numbers", []).append(n)  # a new article starts here
    notes, lines = [], [f"\n## مورد {lib.fa(n)}\n", f"*{forward_source(msg)}*\n"]
    text = msg.get("text") or msg.get("caption") or ""
    ents = msg.get("entities") or msg.get("caption_entities") or []
    if text:
        lines.append(entities_to_md(text, ents).strip() + "\n")
    for url in msg_links(msg):
        if url not in meta["links"]:
            meta["links"].append(url)

    def fetch(file_id: str, size: int | None, rel: str, what: str):
        if size and size > MAX_BYTES:
            lines.append(f"> ⚠️ {what} بزرگ‌تر از ۲۰ مگابایت است و ربات نمی‌تواند آن را بگیرد؛ دستی اضافه شود.\n")
            notes.append(f"⚠️ {what} مورد {lib.fa(n)} بزرگ‌تر از ۲۰ مگابایت است؛ آن را جدا برای مدیر بفرستید.")
            return None
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        download(file_id, folder / rel)
        meta["files"] += 1
        return folder / rel

    if msg.get("photo"):
        best = msg["photo"][-1]
        rel = f"images/{n:03d}.jpg"
        if fetch(best["file_id"], best.get("file_size"), rel, "عکس"):
            lines.append(f"![عکس {lib.fa(n)}]({rel})\n")
    doc = msg.get("document")
    if doc:
        name = safe_name(doc.get("file_name") or "file")
        rel = f"files/{n:03d}-{name}"
        got = fetch(doc["file_id"], doc.get("file_size"), rel, "فایل")
        if got:
            lines.append(f"📎 فایل: [{doc.get('file_name') or name}]({rel})\n")
            if name.lower().endswith(".docx") and shutil.which("pandoc"):
                try:  # the text of a Word file, ready to edit
                    md_rel = f"{rel[:-5]}.md"
                    (folder / md_rel).write_text(docx_to_md(got, folder / "files" / "media"), encoding="utf-8")
                    lines.append(f"   متن فایل: [{md_rel}]({md_rel})\n")
                except (subprocess.CalledProcessError, OSError) as e:
                    print(f"pandoc failed on {name}: {e!r}", file=sys.stderr)
    for kind, what in (("video", "ویدیو"), ("audio", "صدا"), ("voice", "پیام صوتی"), ("animation", "انیمیشن")):
        media = msg.get(kind)
        if media:
            ext = {"video": "mp4", "audio": "mp3", "voice": "ogg", "animation": "mp4"}[kind]
            rel = f"files/{n:03d}-{kind}.{ext}"
            if fetch(media["file_id"], media.get("file_size"), rel, what):
                lines.append(f"🎞 {what}: [{rel}]({rel})\n")
    if len(lines) == 2:
        lines.append("*(محتوایی که ربات بشناسد نداشت)*\n")
    with open(folder / "content.md", "a", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return notes


def msg_links(msg: dict) -> list[str]:
    text = msg.get("text") or msg.get("caption") or ""
    ents = msg.get("entities") or msg.get("caption_entities") or []
    return list(dict.fromkeys([e["url"] for e in ents if e.get("type") == "text_link"] + URL.findall(text)))


def title_key(text: str) -> str:
    text = re.sub(r"[*_`#>\[\]()!؟?:«»\"'.,،؛\-–—]|https?://\S+", "", text)
    text = text.replace("ۀ", "ه").replace("هٔ", "ه").replace("ه\u200cی ", "ه ").replace("أ", "ا").replace("ٔ", "")
    return norm(text)[:40]


def forwarded_url(msg: dict) -> str:
    o = msg.get("forward_origin") or {}
    chat = o.get("chat") or msg.get("forward_from_chat") or {}
    mid = o.get("message_id") or msg.get("forward_from_message_id")
    return f"https://t.me/{chat['username']}/{mid}" if chat.get("username") and mid else ""


def already_in_library(msg: dict) -> dict | None:
    """The library article a forwarded post already is: by its link, else by its title."""
    url = forwarded_url(msg)
    if url:
        for a in lib.articles():
            if a.get("source") == url:
                return a
    text = msg.get("text") or msg.get("caption") or ""
    return library_match(text) if text else None


def library_match(text: str) -> dict | None:
    """The library article a channel post already is, judged by its title."""
    head = title_key(first_line(text))
    if len(head) < 6:
        return None
    for a in lib.articles():
        t = title_key(a["title"])
        if t and (head.startswith(t[:20]) or t.startswith(head[:20])):
            return a
    return None


def add_post(meta: dict, post: dict, separate: bool) -> str:
    """Add a channel post read from its link. Returns its title line."""
    folder = ROOT / meta["folder"]
    meta["count"] += 1
    n = meta["count"]
    title = post_title(post)
    lines = [f"*از «{post['title']}»، {lib.fa_date(post['date'])} · {post['url']}*\n"]
    if post["text"]:
        lines.append(post["text"] + "\n")
    if post.get("partial"):
        lines.append("> ⚠️ فقط ابتدای متن از روی لینک خوانده شد (پست عکس یا فایل دارد). "
                     "برای متن کامل، خود پست باید فوروارد شود.\n")
    for k, url in enumerate(post["photos"], 1):
        rel = f"images/{n:03d}-{k}.jpg"
        try:
            (folder / "images").mkdir(parents=True, exist_ok=True)
            if not DRY:
                cp.download(url, folder / rel)
            meta["files"] += 1
            lines.append(f"![عکس {lib.fa(k)}]({'../' if separate else ''}{rel})\n")
        except OSError as e:
            lines.append(f"> ⚠️ عکس {lib.fa(k)} دریافت نشد: {url}\n")
            print(f"photo {url}: {e!r}", file=sys.stderr)
    for name in post["files"]:
        lines.append(f"> 📎 فایل «{name}» در این پست هست ولی از راه لینک گرفته نمی‌شود؛ اگر لازم است خود پست را فوروارد کنید.\n")
    if post["video"]:
        lines.append("> 🎞 این پست ویدیو دارد؛ اگر لازم است خود پست را فوروارد کنید.\n")
    for url in URL.findall(post["text"]):
        if url not in meta["links"]:
            meta["links"].append(url)
    if separate:
        rel = f"posts/{n:03d}-{post['channel']}-{post['id']}.md"
        (folder / "posts").mkdir(parents=True, exist_ok=True)
        (folder / rel).write_text(f"# {title}\n\n" + "\n".join(lines), encoding="utf-8")
        with open(folder / "content.md", "a", encoding="utf-8") as f:
            f.write(f"\n{lib.fa(n)}. [{title}]({rel}) · {post['url']}\n")
    else:
        with open(folder / "content.md", "a", encoding="utf-8") as f:
            f.write(f"\n## مورد {lib.fa(n)} (پست کانال، از روی لینک)\n\n" + "\n".join(lines))
    return title


def read_posts(links: list[tuple[str, int]]) -> tuple[list[dict], list[str]]:
    """Posts read from their links, and the links that could not be read."""
    posts, failed = [], []
    for channel, mid in links[:60]:
        try:
            post = cp.fetch(channel, mid)
        except OSError as e:
            print(f"could not read {channel}/{mid}: {e!r}", file=sys.stderr)
            post = None
        if post:
            posts.append(post)
        else:
            failed.append(f"https://t.me/{channel}/{mid}")
        time.sleep(0.3)
    return posts, failed + [f"https://t.me/{c}/{m}" for c, m in links[60:]]


PARTIAL_HELP = ("تلگرام متن کامل پست‌هایی را که عکس یا فایل دارند بیرون از برنامه نشان نمی‌دهد؛ "
                "از روی لینک فقط ابتدای متنشان خوانده می‌شود. برای آوردن متن کامل: /article بزنید، "
                "همین پست‌ها را از کانال فوروارد کنید (چند پست را می‌شود با هم انتخاب و یک‌جا فوروارد کرد) و در آخر /done.")


def post_title(post: dict) -> str:
    return re.sub(r"[*_`#>]", "", first_line(post["text"])).strip()[:80] or post["url"]


def write_links(meta: dict):
    tg_links = [u for u in meta["links"] if re.match(r"https?://(t\.me|telegram\.me)/", u)]
    other = [u for u in meta["links"] if u not in tg_links]
    parts = ["# لینک‌ها و منابع\n", "همهٔ لینک‌هایی که در پیام‌ها بود، جدا از متن.\n"]
    if other:
        parts.append("## منابع و لینک‌های بیرونی\n\n" + "\n".join(f"- <{u}>" for u in other) + "\n")
    if tg_links:
        parts.append("## لینک‌های تلگرام\n\n" + "\n".join(f"- <{u}>" for u in tg_links) + "\n")
    (ROOT / meta["folder"] / "links.md").write_text("\n".join(parts), encoding="utf-8")


def react(msg: dict, emoji: str = "👍"):
    try:
        tg("setMessageReaction", chat_id=msg["chat"]["id"], message_id=msg["message_id"],
           reaction=json.dumps([{"type": "emoji", "emoji": emoji}]))
    except (TelegramError, OSError) as e:
        print(f"could not react: {e}", file=sys.stderr)


def flush(key: tuple[str, str]):
    """Commit the messages collected for one draft since the last flush."""
    msgs = PENDING.pop(key, [])
    meta = SESSIONS.get(key)
    if not msgs or not meta:
        return
    saved = snapshot(meta)
    try:
        checkout_draft(meta)
        notes = []
        for m in msgs:
            before = snapshot(meta)
            try:
                notes += add_to_draft(meta, m)
            except Exception as e:  # one odd post must not cost the others
                print(f"could not add message {m.get('message_id')}: {e!r}", file=sys.stderr)
                restore(meta, before)
                notes.append(f"⚠️ یکی از پست‌ها ذخیره نشد ({first_line(m.get('text') or m.get('caption') or '')[:40]}…). "
                             "لطفاً همان را دوباره فوروارد کنید.")
                continue
            known = already_in_library(m) if meta["kind"] == "new" else None
            if known:
                notes.append(f"ℹ️ این پست همان مقالهٔ «{known['title']}» است که در کتابخانه هست (/a{known['n']}).\n"
                             "اشکالی ندارد؛ مدیر هنگام آماده‌سازی کنارش می‌گذارد. "
                             f"برای ویرایش خود آن مقاله، بعد از /done بزنید: /edit{known['n']}")
            links = [] if (m.get("forward_origin") or m.get("forward_date")) else cp.post_links(" ".join(msg_links(m)))
            if links:  # the member pasted post links: read those posts too
                posts, failed = read_posts(links)
                for post in posts:
                    add_post(meta, post, separate=False)
                full = [x for x in posts if not x.get("partial")]
                part = [x for x in posts if x.get("partial")]
                if full:
                    notes += [f"🔗 {lib.fa(len(full))} پست از روی لینک‌ها کامل خوانده و اضافه شد."]
                if part:
                    notes += ["📥 از این پست‌ها فقط ابتدای متن خوانده شد؛ برای متن کامل، خودشان را همین حالا فوروارد کنید:\n" +
                              "\n".join(f"• {post_title(x)}\n  {x['url']}" for x in part)]
                if failed:
                    notes += ["⚠️ این پست‌ها خوانده نشدند (شاید خصوصی یا پاک‌شده‌اند):\n" + "\n".join(failed)]
        write_links(meta)
        save_draft(meta, f"پیش‌نویس {meta['id']}: {len(msgs)} مورد تازه")
        for m in msgs:
            react(m)
        if notes:
            reply(msgs[-1], "\n".join(notes))
    except Exception as e:
        print(f"could not save to draft {meta['id']}: {e!r}", file=sys.stderr)
        restore(meta, saved)  # the commit did not happen
        reply(msgs[-1], "❌ این موردها ذخیره نشدند. لطفاً چند دقیقه بعد دوباره بفرستید یا فوروارد کنید.")
    finally:
        sync_main(force=True)


KEPT = ("count", "files", "links", "items", "numbers", "starts")  # what adding posts changes in a draft


def snapshot(meta: dict) -> dict:
    return json.loads(json.dumps({k: meta[k] for k in KEPT if k in meta}))


def restore(meta: dict, snap: dict):
    for k in KEPT:
        meta.pop(k, None)
    meta.update(snap)


def flush_all():
    for key in list(PENDING):
        flush(key)


def finish_draft(msg: dict, extra: str = ""):
    key = session_key(msg)
    meta = SESSIONS.get(key)
    if not meta:
        reply(msg, "⚠️ ارسال بازی ندارید. برای شروع: /article یا /edit")
        return
    if meta["count"] == 0:
        reply(msg, "⚠️ هنوز چیزی نفرستاده‌اید. مطالب را بفرستید یا فوروارد کنید و بعد /done بزنید.\nمنصرف شدید؟ /cancel")
        return
    checkout_draft(meta)
    many = mark_articles(meta) if meta["kind"] == "new" else 1
    meta["status"] = "done"
    meta["finished"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    write_links(meta)
    folder = ROOT / meta["folder"]
    first = ""
    content = (folder / "content.md").read_text(encoding="utf-8") if folder.exists() else ""
    for line in content.split("\n")[3:]:
        line = re.sub(r"[*_#>`\[\]]", "", line).strip()
        if line and not is_number_post(line) and not line.startswith(("مورد", "فوروارد", "نوشتهٔ", "!", "📎", "عکس", "📄 مقالهٔ", "---")):
            first = line[:60]
            break
    if meta["kind"] == "import":
        title = f"دریافت {lib.fa(meta['count'])} پست از کانال"
        page = SITE
        task = ("هر پست در پوشهٔ `posts/` یک مقالهٔ جداست (فهرستش در `content.md`). از هرکدام یک مقاله در "
                "`docs/articles/<نام-انگلیسی-کوتاه>/index.md` بسازید (راهنما: CONTRIBUTING.md).")
    elif meta["kind"] == "edit":
        title = f"ویرایش «{meta['target_title']}» از تلگرام"
        page = f"{SITE}/articles/{meta['target']}/"
        task = (f"مطالب زیر را روی مقالهٔ `docs/articles/{meta['target']}/index.md` اعمال کنید "
                f"({page}).")
    elif many > 1:
        title = f"پیش‌نویس {lib.fa(many)} مقالهٔ تازه: {first or meta['id']}…"
        page = SITE
        task = (f"`content.md` {lib.fa(many)} بخش «📄 مقالهٔ N» دارد؛ هر بخش یک مقالهٔ جداست. از هرکدام یک مقاله در "
                "`docs/articles/<نام-انگلیسی-کوتاه>/index.md` بسازید (راهنما: CONTRIBUTING.md).")
    else:
        title = f"پیش‌نویس مقالهٔ تازه: {first or meta['id']}"
        page = SITE
        task = "از مطالب زیر یک مقاله در `docs/articles/<نام-انگلیسی-کوتاه>/index.md` بسازید (راهنما: CONTRIBUTING.md)."
    readme = (f"# {title}\n\n"
              f"- فرستنده: {meta['user_name']}\n- شروع: {meta['started']}\n- پایان: {meta['finished']}\n"
              f"- {lib.fa(meta['count'])} مورد، {lib.fa(meta['files'])} فایل، {lib.fa(len(meta['links']))} لینک\n\n"
              f"## کار باقی‌مانده\n\n{task}\n\n"
              "## فایل‌های این پوشه\n\n"
              "- `content.md`: همهٔ پیام‌ها به ترتیب، با منبع هرکدام (کانال، تاریخ، لینک پست)\n"
              "- `posts/`: (اگر هست) هر پستی که از روی لینکش خوانده شد، جدا\n"
              "- `links.md`: همهٔ لینک‌ها و منابع، جدا از متن\n"
              "- `images/`: عکس‌ها · `files/`: فایل‌ها (متن فایل‌های Word کنارشان با پسوند .md)\n\n"
              "وقتی مقاله آماده شد، این پوشه را پاک کنید.\n")
    (folder / "README.md").write_text(readme, encoding="utf-8")
    save_draft(meta, f"پیش‌نویس {meta['id']}: پایان")
    body = (f"از گروه تلگرام، ارسال‌شده توسط **{meta['user_name']}**: "
            f"{lib.fa(meta['count'])} مورد، {lib.fa(meta['files'])} فایل، {lib.fa(len(meta['links']))} لینک.\n\n"
            f"**کار باقی‌مانده:** {task}\n\n"
            f"همه چیز در پوشهٔ `{meta['folder']}/` است: `content.md` (متن‌ها به ترتیب)، `links.md` (لینک‌ها)، "
            "`images/` و `files/`.\n\n"
            "**پیش از merge:**\n- [ ] مقاله ساخته یا ویرایش شد و در سایت درست دیده می‌شود.\n"
            f"- [ ] پوشهٔ `{meta['folder']}/` پاک شد.\n\n"
            f"<!-- page: {page} -->\n---\n_ساخته‌شده خودکار توسط {BOT}_")
    url = sh("gh", "pr", "create", "--base", "main", "--head", meta["branch"], "--title", title, "--body", body) \
        or "(dry run)"
    del SESSIONS[key]
    if many > 1:
        extra = f"\n📚 {lib.fa(many)} مقاله، هرکدام جدا." + extra
    reply(msg, f"✅ ثبت شد: {lib.fa(meta['count'])} مورد، {lib.fa(meta['files'])} فایل، "
               f"{lib.fa(len(meta['links']))} لینک.{extra}\nمنتظر تأیید و آماده‌سازی مدیر است:\n{url}\n\n"
               "بعد از انتشار، خبرش را همین‌جا می‌دهم.")


def cancel_draft(msg: dict):
    key = session_key(msg)
    meta = SESSIONS.pop(key, None)
    PENDING.pop(key, None)
    if not meta:
        reply(msg, "ارسال بازی ندارید.")
        return
    sh("git", "push", "-q", "origin", "--delete", meta["branch"], check=False)
    reply(msg, f"✖️ {session_label(meta)} لغو شد و {lib.fa(meta['count'])} موردِ فرستاده‌شده کنار گذاشته شد.")


LINK_MESSAGES: dict[str, dict] = {}  # message id -> a member's message full of post links


def cmd_fetch(msg: dict, arg: str):
    """Read the channel posts a message links to; bring the new ones in one pull request."""
    src = LINK_MESSAGES.get(arg.strip()) if arg.strip().isdigit() else None
    src = src or msg.get("reply_to_message") or {}
    links = cp.post_links(" ".join(msg_links(src) + [arg]))
    if not links:
        reply(msg, "⚠️ لینک پستی پیدا نکردم. روی پیامی که لینک پست‌های کانال را دارد Reply بزنید و /fetch بفرستید.")
        return
    reply(msg, f"⏳ {lib.fa(len(links))} پست را می‌خوانم؛ چند دقیقه طول می‌کشد…")
    posts, failed = read_posts(links)
    sources = {a["source"]: a for a in lib.articles() if a.get("source")}
    known, full, part = [], [], []
    for post in posts:
        a = sources.get(post["url"]) or library_match(post["text"])
        if a:
            known.append((post, a))
        else:
            (part if post.get("partial") else full).append(post)
    summary = f"📚 {lib.fa(len(posts))} پست خوانده شد."
    if known:
        summary += f"\n\n✅ از قبل در کتابخانه هستند ({lib.fa(len(known))}):\n" + "\n".join(
            f"• {a['title']}  /a{a['n']}" for _, a in known)
    if part:
        summary += (f"\n\n📥 تازه‌اند ولی فقط ابتدایشان خوانده شد ({lib.fa(len(part))}):\n" +
                    "\n".join(f"• {post_title(x)}\n  {x['url']}" for x in part) + "\n\n" + PARTIAL_HELP)
    if failed:
        summary += "\n\n⚠️ خوانده نشدند (شاید خصوصی یا پاک‌شده‌اند):\n" + "\n".join(failed)
    if not full:
        reply(msg, summary)
        return
    meta = start_draft(msg, "import", quiet=True)
    if not meta:
        return
    checkout_draft(meta)
    for post in full:
        add_post(meta, post, separate=True)
    write_links(meta)
    save_draft(meta, f"پیش‌نویس {meta['id']}: {len(full)} پست از کانال")
    reply(msg, summary)
    finish_draft(msg, extra=f"\n🆕 {lib.fa(len(full))} پست تازه با متن کامل برای مدیر فرستاده شد.")


def maybe_offer_fetch(msg: dict):
    """A member posted several post links outside a draft: offer to bring them."""
    links = cp.post_links(" ".join(msg_links(msg)))
    if len(links) < 2 or msg.get("forward_origin") or msg.get("forward_date"):
        return
    LINK_MESSAGES[str(msg["message_id"])] = msg
    reply(msg, f"🔗 {lib.fa(len(links))} لینک پست کانال دیدم.\n"
               "بخوانمشان، ببینم کدام‌ها در کتابخانه هست و تازه‌ها را برای مدیر بفرستم؟ روی این بزنید:\n"
               f"/fetch_{msg['message_id']}")


def cmd_edit(msg: dict, arg: str):
    items = lib.articles()
    key = arg.strip()
    if not key:
        lines = [f"{lib.fa(a['n'])}. {a['title']}\n    /edit{a['n']}" for a in reversed(items)]
        reply(msg, "✏️ کدام مقاله را می‌خواهید ویرایش کنید؟ روی /edit… کنارش بزنید:\n\n" + "\n\n".join(lines))
        return
    a = next((x for x in items if str(x["n"]) == key.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))), None)
    slug = a["slug"] if a else find_article(key, msg)
    if slug:
        start_draft(msg, "edit", slug)


# ------------------------------------------------------------------ main loop
def parse_command(text: str) -> tuple[str, str] | None:
    t = text.strip()
    m = re.match(r"^/(\w+)(?:@\w+)?[ \t]*(.*)", t, re.S)
    if m:
        cmd, arg = m.group(1).lower(), m.group(2)
        numbered = re.fullmatch(r"(edit|fetch)_?(\d{1,12})", cmd)
        return (numbered.group(1), numbered.group(2)) if numbered else (cmd, arg)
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


def handle(msg: dict):
    if msg.get("new_chat_members"):
        if str(msg["chat"]["id"]) == CHAT_ID:
            greet_new_members(msg)
        return
    text = msg.get("text") or msg.get("caption") or ""
    key = session_key(msg)
    parsed = parse_command(text)
    if key in SESSIONS and not (parsed and parsed[0] in ("done", "cancel", "end", "status", "help", "id")):
        # inside a draft everything the member sends is material, even a /command
        # forwarded from the channel
        answers_prompt = bool(prompt_answer(msg, text)) and (msg.get("reply_to_message") or {}).get("from", {}).get("is_bot")
        if msg.get("forward_origin") or msg.get("forward_date") or not (parsed or answers_prompt):
            PENDING.setdefault(key, []).append(msg)
            return
    if key in PENDING:  # /done etc. come after what was sent before them
        flush(key)
    parsed = parsed or prompt_answer(msg, text)
    if not parsed:
        remember(msg)
        if str(msg["chat"]["id"]) == CHAT_ID:
            maybe_offer_fetch(msg)
        return
    cmd, arg = parsed
    if cmd == "id":
        reply(msg, f"شناسهٔ این گفت‌وگو: {msg['chat']['id']}\nشناسهٔ شما: {(msg.get('from') or {}).get('id')}")
        return
    simple = {"hello": GREETING, "start": GREETING, "help": HELP.format(site=SITE),
              "guide_article": GUIDE_ARTICLE, "guide_edit": GUIDE_EDIT, "guide_fetch": GUIDE_FETCH, "guide_fix": GUIDE_FIX}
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
            sync_main()
            read[cmd]()
        except Exception as e:
            print(f"error on message {msg.get('message_id')}: {e!r}", file=sys.stderr)
            reply(msg, "❌ متأسفانه در آماده کردن این جواب خطایی پیش آمد. مدیر سایت در جریان قرار گرفت.")
        return
    actions = {"article": lambda: start_draft(msg, "new"), "new": lambda: start_draft(msg, "new"),
               "edit": lambda: cmd_edit(msg, arg),
               "next": lambda: next_article(msg),
               "done": lambda: finish_draft(msg), "end": lambda: finish_draft(msg),
               "cancel": lambda: cancel_draft(msg),
               "fetch": lambda: cmd_fetch(msg, arg),
               "pin": lambda: cmd_pin(msg),
               "suggest_here": lambda: cmd_suggest(without_reply(msg), arg),
               "fix": lambda: cmd_fix(msg, arg), "suggest": lambda: cmd_suggest(msg, arg),
               "status": lambda: cmd_status(msg)}
    if cmd not in actions:
        return
    private = msg["chat"].get("type") == "private"
    if str(msg["chat"]["id"]) != CHAT_ID and not (private and CHAT_ID and cmd in PRIVATE_OK
                                                  and is_member((msg.get("from") or {}).get("id"))):
        print(f"ignored: chat {msg['chat']['id']} is not TELEGRAM_CHAT_ID", file=sys.stderr)
        reply(msg, "⛔ این ربات فقط در گروه کتابخانه و در پیوی اعضای آن کار می‌کند.")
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
        sync_main(force=True)


# what members of the group may also do in a private chat with the bot
PRIVATE_OK = {"article", "new", "next", "done", "end", "cancel", "edit", "fix", "suggest", "suggest_here", "status"}


def start_next_run():
    """Keep the bot on: the next run starts when this one ends."""
    if DRY or not ALWAYS_ON or "GITHUB_ACTIONS" not in os.environ:
        return
    out = subprocess.run(["gh", "api", "-X", "POST", f"repos/{REPO}/actions/workflows/telegram.yml/dispatches",
                          "-f", "ref=main"], cwd=ROOT, capture_output=True, text=True)
    print("next run requested" if out.returncode == 0 else f"could not start the next run: {out.stderr}")


def main():
    if not TOKEN and not DRY:
        sys.exit("TELEGRAM_BOT_TOKEN is not set")
    if "--announce-merged" in sys.argv:
        announce_merged()
        return
    if not DRY:
        sh("git", "config", "user.name", "telegram-bridge[bot]")
        sh("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
        sync_main(force=True)
        load_sessions()
        load_inbox()
        try:
            tg("setMyCommands", commands=json.dumps(
                [{"command": c, "description": d} for c, d in COMMANDS], ensure_ascii=False))
        except (TelegramError, OSError) as e:
            print(f"could not set the command menu: {e}", file=sys.stderr)
        refresh_pin_quietly()
    try:
        listen()
    finally:
        save_inbox()
        start_next_run()


def listen():
    """Answer what came in since the last run, then keep listening (long polling)."""
    start, active, offset, total = time.monotonic(), None, None, 0
    end = start + RUN_MINUTES * 60
    while True:
        if DRY:
            updates = json.loads(Path(os.environ["UPDATES_FILE"]).read_text(encoding="utf-8"))
        else:
            if ALWAYS_ON:
                wait = int(min(50, end - time.monotonic()))
            else:
                wait = 0 if active is None else int(min(50, LISTEN - (time.monotonic() - active)))
            try:
                updates = tg("getUpdates", offset=offset, timeout=max(wait, 1),
                             allowed_updates=json.dumps(["message"]))["result"]
            except (TelegramError, OSError) as e:
                print(f"getUpdates failed: {e!r}", file=sys.stderr)
                if ALWAYS_ON and time.monotonic() < end - 60:
                    time.sleep(10)
                    continue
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
        flush_all()  # one commit per draft for the whole batch
        if not DRY and time.monotonic() - _synced > 600:
            sync_main()  # notice merges even when nobody writes
        total += len(updates)
        if updates:
            active = time.monotonic()
        if DRY:
            break
        now = time.monotonic()
        if ALWAYS_ON:
            if now >= end - 5:
                break
        elif active is None or now - active >= LISTEN or now - start >= 25 * 60:
            break
    if offset is not None and not DRY:
        try:
            tg("getUpdates", offset=offset, timeout=0, limit=1)  # mark as read
        except (TelegramError, OSError) as e:
            print(f"could not mark updates as read: {e!r}", file=sys.stderr)
    print(f"processed {total} update(s)")


if __name__ == "__main__":
    main()
