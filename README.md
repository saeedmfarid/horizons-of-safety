<div dir="rtl">

# کتابخانهٔ اندیشه پنهان

### 📚 برای خواندن به سایت بروید: **[saeedmfarid.github.io/horizons-of-safety](https://saeedmfarid.github.io/horizons-of-safety/)**

همهٔ مقاله‌ها و کتاب‌های «اندیشه پنهان» در آن سایت، رایگان، قابل جست‌وجو و مناسب موبایل منتشر می‌شوند.
**این مخزن فقط برای نظر، نقد، پیشنهاد و مشارکت است.**

| می‌خواهید… | از اینجا |
|---|---|
| 💬 نظر، نقد یا پیشنهاد بدهید | [ثبت نظر](../../issues/new?template=feedback.yml) |
| ✍️ غلط یا اشکالی گزارش کنید | [گزارش اشکال](../../issues/new?template=correction.yml) |
| 📝 مقاله یا موضوعی پیشنهاد کنید | [پیشنهاد مقاله](../../issues/new?template=article-proposal.yml) |
| 🛠️ متن را مستقیم اصلاح کنید | دکمهٔ «ویرایش مستقیم» پایین هر صفحهٔ سایت → Pull Request ([راهنما](CONTRIBUTING.md)) |
| 👀 نظرهای دیگران را ببینید | [Issues](../../issues) |

## محتوای کتابخانه

- **کتاب:** [افق‌های ایمنی — Horizons of Safety](https://saeedmfarid.github.io/horizons-of-safety/books/horizons-of-safety/)
- **مقاله‌ها:** [فهرست همهٔ مقاله‌ها](https://saeedmfarid.github.io/horizons-of-safety/articles/) · [مرور موضوعی](https://saeedmfarid.github.io/horizons-of-safety/articles/topics/)

## ساختار مخزن

```
docs/                         ← متن سایت (هر فایل = یک صفحه)
  index.md                    ← صفحهٔ اصلی کتابخانه
  articles/<نام-مقاله>/       ← هر مقاله یک پوشه
      index.md                ← متن مقاله + مشخصات (عنوان، تاریخ، برچسب‌ها، …)
      cover.jpg               ← تصویر جلد
      *.pdf / *.docx          ← نسخهٔ قابل دانلود (اختیاری)
  books/horizons-of-safety/   ← کتاب افق‌های ایمنی
      index.md                ← فهرست فصل‌ها
      chapters/*.md           ← فصل‌ها
      Horizons-of-Safety.md   ← دست‌نوشتهٔ یک‌فایلی (فقط برای ساخت Word/PDF؛ روی سایت نمی‌آید)
  assets/                     ← فونت وزیرمتن، CSS و اسکریپت‌ها
hooks/library.py              ← ساخت خودکار کارت مقاله‌ها و تاریخ شمسی
overrides/                    ← باکس نظر زیر هر صفحه
mkdocs.yml                    ← تنظیمات و فهرست (nav) سایت
```

هر تغییری که در شاخهٔ `main` ادغام شود، چند دقیقه بعد خودکار روی سایت منتشر می‌شود.
نسخه‌های Word و PDF کتاب، خروجی ساخت‌اند و در [Releases](../../releases) منتشر می‌شوند، نه در خود مخزن.

---

آثار متعلق به «اندیشه پنهان» است · [t.me/hidden_thought](https://t.me/hidden_thought)

</div>
