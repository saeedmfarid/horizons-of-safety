---
title: "بررسی تطبیقی مبانی ریاضی ارتعاش آزاد سازه‌ها و نوسانات خلأ در نظریهٔ میدان‌های کوانتومی"
description: مرزبندی مفهومی میان دینامیک سازه، انرژی نقطهٔ صفر و مادهٔ تاریک؛ با معادلات، مثال عددی و منابع APA (فارسی و انگلیسی).
date: 2026-12-07
tags: [فیزیک, مهندسی سازه, نظریهٔ میدان کوانتومی, کیهان‌شناسی]
level: تخصصی
cover: cover.jpg
downloads:
  - {file: structural-vibration-quantum-vacuum.docx, label: "دانلود نسخهٔ Word"}
---

# بررسی تطبیقی مبانی ریاضی ارتعاش آزاد سازه‌ها و نوسانات خلأ در نظریهٔ میدان‌های کوانتومی

**مرزبندی مفهومی میان دینامیک سازه، انرژی نقطهٔ صفر و مادهٔ تاریک**

!!! info "دو زبان"
    متن فارسی در ادامه آمده است؛ [نسخهٔ انگلیسی (English version)](#english-version) در پایین همین صفحه است.

## ۱ پیش‌درآمد: واگویهٔ نمادین و تأمل فلسفی در ماهیت سکون و ارتعاش

سکوت کارگاه در غبار نیمه‌شب فرو رفته و ستون‌های بتنی در گرگ‌ومیش، استوار ایستاده‌اند؛ آنجا که بارها فروکش کرده‌اند و همه گمان می‌برند سازه به خوابی ابدی فرورفته است. اما در جانِ گره‌های پیوندخورده با فولاد، رقصی پنهان از حافظهٔ تنش‌ها بیدار است؛ انگار هر تاری از ماده، تپشِ تازیانه‌ای را می‌شمارد که زمانی بر پیکرش فرود آمده بود. من در هندسهٔ تیرها نگریستم و دیدم که سکون، تنها نقابی فریبنده بر چهرهٔ رنجِ کشش‌هاست؛ همچنان‌که در ژرفای کیهان، آنچه «هیچ» می‌نامندش، آکنده از جوششِ ناپیدای ذرات است. مگر نه آنکه جهان نیز سازه‌ای بی‌پایان است، سرگردان میان باری رهاشده و ارتعاشی ماندگار؟ ما در برزخ میان ریاضیاتِ سرد و احساسِ تپنده‌مان، سختی و جرم را به مرثیه کشیده‌ایم؛ تا بگوییم نبودنِ بارِ پیدا، هرگز به‌معنای خاموشیِ ارتعاشِ نهانِ این پیکره نیست؛ و این‌گونه در مرز میان خاک و اختران، سازه هنوز در سکوت خویش زمزمه می‌کند و می‌لرزد.

## ۲ چکیده و مقدمه: تبیین مسئله و تفکیک مرزهای مفهومی

**چکیده**

درک رفتار سامانه‌های فیزیکی در حالت عدم حضور تحریک خارجی، یکی از پرسش‌های اساسی در مهندسی سازه و فیزیک نظری است. در مهندسی عمران و دینامیک سازه، حذف بارهای دینامیکی لزوماً به سکون فوری نمی‌انجامد، بلکه سامانه وارد فاز ارتعاش آزاد گذرا یا نامیرا می‌شود. در سطحی دیگر از طبیعت، نظریهٔ میدان‌های کوانتومی اثبات می‌کند که خلأ حالتی تهی از رویداد فیزیکی نیست، بلکه پیکربندی کمینهٔ انرژی با نوسانات نقطهٔ صفر پایدار است. بااین‌حال، خلط مفاهیم میان ارتعاشات ماکروسکوپیک مکانیکی، انرژی خلأ کوانتومی و مادهٔ تاریک، نقصی روش‌شناختی در ادبیات عمومی و بین‌رشته‌ای ایجاد کرده است. این پژوهش با تکیه بر فرمول‌بندی‌های تحلیلی معادلات دیفرانسیل مرتبهٔ دوم، عملگرهای میدان کوانتومی و معادلات میدان نسبیت عام، مرزهای قطعی میان این سه قلمرو را با فرمت استاندارد ژورنالی مشخص می‌سازد.

**واژه‌های کلیدی:** دینامیک سازه، ارتعاش آزاد، خلأ کوانتومی، نوسانات نقطهٔ صفر، مادهٔ تاریک، اثر کازیمیر.

**مقدمه**

مطالعهٔ سیستم‌های مکانیکی پیوسته و گسسته نشان می‌دهد که پاسخ دینامیکی سازه پس از قطع اثرات بارگذاری اولیه، مستقیماً ناشی از ذخیرهٔ انرژی پتانسیل کشسانی و انرژی جنبشی در تودهٔ جرمی سازه است ([Chopra, 2020](https://www.pearson.com/en-us/subject-catalog/p/dynamics-of-structures/P200000003264)). در فیزیک ذرات و نظریهٔ میدان‌های کوانتومی (QFT)، مفهوم خلأ ($|0\rangle$) بازتعریف شده و به‌عنوان حالتی پویا با چشم‌داشت ناصفر مجذور میدان شناخته می‌شود ([Peskin & Schroeder, 1995](https://doi.org/10.1201/9780429503559)). تبیین دقیق ریاضی مانع از تسری غیرعلمی روابط دینامیک سازه به پدیده‌های بنیادین کیهانی نظیر مادهٔ تاریک می‌گردد.

## ۳ مبانی تحلیلی دینامیک سازه و پاسخ ارتعاش آزاد سامانه‌ها

در تحلیل دینامیکی سازه‌های ساختمانی و پل‌ها در مهندسی عمران، معادلهٔ دیفرانسیل عمومی حاکم بر پاسخ ارتعاشی سامانهٔ چنددرجه‌آزادی (MDOF) تحت اثر تحریک خارجی به‌صورت زیر بیان می‌شود ([Chopra, 2020](https://www.pearson.com/en-us/subject-catalog/p/dynamics-of-structures/P200000003264)):

$$\mathbf{M}\ddot{\mathbf{u}}(t) + \mathbf{C}\dot{\mathbf{u}}(t) + \mathbf{K}\mathbf{u}(t) = \mathbf{F}(t)$$

که در آن $\mathbf{M}$ ماتریس جرم متقارن و معین مثبت، $\mathbf{C}$ ماتریس میرایی ویسکوز، $\mathbf{K}$ ماتریس سختی خطی الاستیک و $\mathbf{u}(t)$ بردار تغییرمکان تعمیم‌یافتهٔ گره‌ها نسبت به زمان است. زمانی که بار دینامیکی حذف شود ($\mathbf{F}(t) = \mathbf{0}$)، سازه به دلیل انرژی ذخیره‌شده ناشی از شرایط اولیه شامل تغییرمکان اولیه $\mathbf{u}(0) = \mathbf{u}_{0}$ و سرعت اولیه $\dot{\mathbf{u}}(0) = {\dot{\mathbf{u}}}_{0}$ وارد فاز ارتعاش آزاد می‌شود:

$$\mathbf{M}\ddot{\mathbf{u}}(t) + \mathbf{C}\dot{\mathbf{u}}(t) + \mathbf{K}\mathbf{u}(t) = \mathbf{0}$$

برای یک سیستم تک‌درجه‌آزادی (SDOF) خطی بدون میرایی ($c = 0$)، معادلهٔ دیفرانسیل به شکل تقلیل‌یافته درمی‌آید:

$$m\ddot{u}(t) + ku(t) = 0 \Longrightarrow \ddot{u}(t) + \omega_{n}^{2}u(t) = 0$$

که در آن بسامد زاویه‌ای طبیعی ارتعاش سازه ($\omega_{n}$) و زمان تناوب طبیعی ($T_{n}$) بر مبنای توزیع جرم و سختی به‌صورت زیر محاسبه می‌شوند:

$$\omega_{n} = \sqrt{\frac{k}{m}},\quad\quad T_{n} = \frac{2\pi}{\omega_{n}} = 2\pi\sqrt{\frac{m}{k}}$$

پاسخ تحلیلی ارتعاش آزاد این سامانه تابعی هارمونیک از شرایط اولیه است:

$$u(t) = u(0)\cos\left( \omega_{n}t \right) + \frac{\dot{u}(0)}{\omega_{n}}\sin\left( \omega_{n}t \right)$$

در سازه‌های واقعی، نسبت میرایی بحرانی ($\zeta = c/\left( 2\sqrt{km} \right)$) سبب استهلاک تدریجی دامنهٔ نوسان طبق پوش نمایی $e^{- \zeta\omega_{n}t}$ می‌گردد. پاسخ ارتعاش آزاد میرا با فرکانس زاویه‌ای میرای نوسان $\omega_{d} = \omega_{n}\sqrt{1 - \zeta^{2}}$ به فرم تحلیلی زیر حاصل می‌شود:

$$u(t) = e^{- \zeta\omega_{n}t}\left\lbrack u(0)\cos\left( \omega_{d}t \right) + \frac{\dot{u}(0) + \zeta\omega_{n}u(0)}{\omega_{d}}\sin\left( \omega_{d}t \right) \right\rbrack$$

برای بازنمایی عینی این مبحث در یک قاب سازه‌ای صنعتی مهندسی، داده‌های محاسباتی پس از بارگذاری پله‌ای ناگهانی و رهاسازی سریع به شرح زیر ارزیابی می‌گردد: یک سازه با جرم مؤثر $m = ۴۰۰۰\text{ kg}$، ضریب سختی جانبی $k = ۱۶۰\text{ kN/m}$ و نسبت میرایی بحرانی $\zeta = ۰٫۰۵$ (۵ درصد میرایی ذاتی مصالح بتنی و فولادی) در نظر گرفته می‌شود. بر این اساس، فرکانس طبیعی زاویه‌ای معادل $\omega_{n} = \sqrt{۱۶۰۰۰۰/۴۰۰۰} = ۶٫۳۲۵\text{ rad/s}$، زمان تناوب طبیعی ارتعاش $T_{n} = ۲\pi/۶٫۳۲۵ \approx ۰٫۹۹۳\text{ s}$ و فرکانس نوسان میرا $\omega_{d} = ۶٫۳۲۵ \times \sqrt{1 - ۰٫۰۵^{۲}} = ۶٫۳۱۷\text{ rad/s}$ تعیین می‌گردد.

با اعمال یک جابه‌جایی اولیهٔ ناشی از بارگذاری ناگهانی برابر با $u(0) = ۰٫۰۳۰\text{ m}$ (معادل ۳۰ میلی‌متر) و سرعت رهاسازی اولیه $\dot{u}(0) = ۰\text{ m/s}$، روند میرایی پیوستهٔ دامنه در طول زمان محاسبه می‌شود: در زمان اولیه $t = ۰\text{ s}$ دامنهٔ جابه‌جایی برابر با ۳۰ میلی‌متر است؛ پس از گذشت یک دورهٔ تناوب کامل در $t = ۰٫۹۹۳\text{ s}$ دامنهٔ اوج با کاهش نمایی به $۲۱٫۹\text{ mm}$ افت می‌کند؛ در انتهای دورهٔ دوم یعنی $t = ۱٫۹۸۶\text{ s}$ دامنه به $۱۶٫۰\text{ mm}$ می‌رسد؛ در $t = ۲٫۹۸۰\text{ s}$ دامنه برابر با $۱۱٫۷\text{ mm}$ ثبت می‌شود و در انتهای دورهٔ چهارم در $t = ۳٫۹۷۳\text{ s}$ بیشینهٔ تغییرمکان به $۸٫۵\text{ mm}$ تقلیل می‌یابد. این تحلیل عددی دقیق اثبات می‌کند که انرژی ناشی از بارگذاری ناگهانی سازه کاملاً در محیط مکانیکی مستهلک شده و از الگوی زوال لگاریتمی تبعیت می‌کند.

## ۴ میدان‌های کوانتومی و نوسانات خلأ: کالبدشکافی فیزیکی حالت پایه

در فیزیک کوانتومی، گذار از مکانیک کلاسیک به نظریهٔ میدان با کوانتش میدان‌های اسکالر و برداری صورت می‌گیرد. بر خلاف مکانیک کلاسیک که در آن حالت پایه نمایانگر سکون و انرژی صفر در نقطهٔ تعادل است، اصل عدم قطعیت هایزنبرگ مانع از صفر شدن هم‌زمان عملگر میدان $\widehat{\phi}\left( \mathbf{x},t \right)$ و تکانهٔ مزدوج آن $\widehat{\pi}\left( \mathbf{x},t \right)$ می‌شود ([Peskin & Schroeder, 1995](https://doi.org/10.1201/9780429503559)):

$$\left\lbrack \widehat{\phi}\left( \mathbf{x},t \right),\widehat{\pi}\left( \mathbf{x}',t \right) \right\rbrack = i\hbar\,\delta^{(3)}\left( \mathbf{x} - \mathbf{x}' \right)$$

در نظریهٔ میدان کلین-گوردون، هامیلتونی میدان آزاد با بسط عملگرهای نابودی (${\widehat{a}}_{\mathbf{p}}$) و آفرینش (${\widehat{a}}_{\mathbf{p}}^{\dagger}$) به‌صورت مجموعه‌ای از نوسانگرهای هماهنگ بیان می‌شود:

$$\widehat{H} = \int \frac{d^{3}p}{(2\pi)^{3}}\,\omega_{\mathbf{p}}\left( {\widehat{a}}_{\mathbf{p}}^{\dagger}{\widehat{a}}_{\mathbf{p}} + \frac{1}{2}(2\pi)^{3}\delta^{(3)}\left( \mathbf{0} \right)\right)$$

مقدار چشم‌داشت حالت خلأ ($|0\rangle$) برای میدان صفر است، اما چشم‌داشت مجذور نوسانات به‌دلیل وجود عبارت انرژی نقطهٔ صفر ($\tfrac{1}{2}\hbar\omega_{\mathbf{p}}$) مقداری ناصفر دارد:

$$\langle 0|\widehat{\phi}\left( \mathbf{x} \right)|0\rangle = 0,\quad\quad\langle 0|{\widehat{\phi}}^{2}\left( \mathbf{x} \right)|0\rangle \neq 0$$

پیامد تجربی این نوسانات، پدیدهٔ اثر کازیمیر است که در آن تغییر در چگالی حالت‌های خلأ بین دو صفحهٔ رسانای موازی در فاصلهٔ $a$، موجب پیدایش نیروی جاذبهٔ کوانتومی در واحد سطح می‌گردد ([Bordag et al., 2001](https://doi.org/10.1016/S0370-1573(01)00015-1)):

$$\frac{F_{c}}{A} = -\frac{\pi^{2}\hbar c}{240\, a^{4}}$$

از دیدگاه نسبیت عام و هندسهٔ فضازمان، تانسور انرژی-تکانهٔ ناشی از این انرژی خلأ مستقیماً با انحنای فضازمان در معادلات میدان اینشتین پیوند می‌خورد ([Misner et al., 1973](https://press.princeton.edu/books/hardcover/9780691177793/gravitation)):

$$G_{\mu\nu} + \Lambda g_{\mu\nu} = \frac{8\pi G}{c^{4}}T_{\mu\nu}$$

این انرژی به ثابت کیهان‌شناختی ($\Lambda$) یا انرژی تاریک مربوط است، نه به مادهٔ تاریک یا ارتعاش مکانیکی سازه‌ها.

## ۵ تمایز بنیادین ارتعاش ماکروسکوپیک سازه، خلأ کوانتومی و ماده تاریک

برای رفع هرگونه ابهام میان حوزه‌های مهندسی سازه، فیزیک ذرات و کیهان‌شناسی، تفکیک دقیق ماهیت متغیرها، مقیاس و منشأ پدیده‌ها ضروری است. مادهٔ تاریک (Dark Matter) مؤلفه‌ای با برهم‌کنش گرانشی غالب در کیهان است که شواهد رصدی تجربی متعددی نظیر منحنی چرخش کهکشان‌ها، همگرایی گرانشی خوشه‌ها و ناهمسانگردی تابش زمینهٔ کیهانی وجود آن را اثبات کرده‌اند ([Bertone et al., 2005](https://doi.org/10.1016/j.physrep.2004.08.031)). مادهٔ تاریک از جنس جرم و ذرات با برهم‌کنش ضعیف است و ارتباطی ماهوی با ارتعاش آزاد یک شبکهٔ سازه‌ای یا انرژی نقطهٔ صفر خلأ ندارد.

در تحلیل پیوسته و متنی این تمایزها، چهار مؤلفهٔ بنیادین زیر باید به‌روشنی تفکیک گردند:

نخست، از منظر قلمرو و مقیاس فیزیکی، ارتعاش آزاد سازه در قلمرو ماکروسکوپیک با مقیاس متر و ساختارهای مادی قابل رؤیت عمل می‌کند، در حالی که نوسانات کوانتومی خلأ در مقیاس زیراتمی و با ثابت پلانک ($\hbar$) حاکمیت دارند، و در مقابل، مادهٔ تاریک در مقیاس‌های کلان اخترفیزیکی و کیهان‌شناسی (کیلوپارسک تا مگاپارسک) تعریف می‌شود.

دوم، از منظر معادلات حاکم ریاضی، دینامیک سازه با معادلات دیفرانسیل کلاسیک مرتبهٔ دوم شامل ماتریس‌های جرم، میرایی و سختی ($\mathbf{M}\ddot{\mathbf{u}} + \mathbf{C}\dot{\mathbf{u}} + \mathbf{K}\mathbf{u} = \mathbf{0}$) توصیف می‌شود؛ نوسانات نقطهٔ صفر خلأ از روابط جابه‌جایی کوانتومی و هامیلتونی میدان آزاد ($\left\lbrack \widehat{\phi},\widehat{\pi} \right\rbrack = i\hbar\delta$) برمی‌خیزد؛ و مادهٔ تاریک از طریق معادلات میدان گرانشی اینشتین ($G_{\mu\nu} = \frac{8\pi G}{c^{4}}T_{\mu\nu}$) بر اساس توزیع تانسور انرژی-تکانهٔ نامرئی تحلیل می‌گردد.

سوم، از نظر منشأ و پایداری زمانی، نوسان سازه حاصل از تبدیل انرژی کرنشی و جنبشی اولیه است که به‌دلیل میرایی ویسکوز با زمان میرا می‌شود ($e^{- \zeta\omega t}$)، در حالی که نوسانات خلأ حالتی پایدار و نامیرا در انرژی نقطهٔ صفر کوانتومی است و مادهٔ تاریک نیز ساختاری مادی و پایدار در طول کل تاریخ انبساط کیهان دارد.

چهارم، در شیوهٔ سنجش تجربی، پاسخ ارتعاش سازه از طریق سنسورهای شتاب‌سنج و روش‌های پردازش سیگنال محیطی ثبت می‌شود، نوسانات خلأ با اثر مستقیم نیروی کازیمیر و جابه‌جایی لمب به اثبات می‌رسد، و مادهٔ تاریک با رصد انحراف نور گرانشی و منحنی‌های سرعت مداری کهکشان‌ها سنجیده می‌گردد. بنابراین تشبیه ارتعاش آزاد یک سازه پس از باربرداری به کیهان پس از یک درهم‌تنیدگی یا نوسان خلأ، صرفاً یک تمثیل ذوقی و استعارهٔ ادبی است و هرگز یک نظریهٔ هم‌ارز فیزیکی محسوب نمی‌شود.

## ۶ نتیجه‌گیری و مراجع (References) به سبک APA

این پژوهش با تفکیک دقیق چارچوب‌های ریاضی نشان داد که ارتعاش آزاد در دینامیک سازه ناشی از عدم تعادل نیروهای داخلی بر مبنای شرایط اولیهٔ مکانی و سرعتی در یک محیط پیوستهٔ مادی ماکروسکوپیک است و همواره با میرایی الاستیک کاهش می‌یابد. در نقطهٔ مقابل، خلأ کوانتومی پدیده‌ای ذاتی، پایدار و کوانتومی در بستر میدان‌های بنیادی است که با انرژی نقطهٔ صفر تبیین می‌شود. افزون بر این، مادهٔ تاریک ساختاری جرمی با کشش گرانشی است که نه با خلأ کوانتومی یکی است و نه با ارتعاشات ارتعاشی یک محیط مکانیکی. پایبندی به تفکیک روش‌شناختی این قلمروها، شرط بنیادین در پژوهش‌های اصیل بین‌رشته‌ای به شمار می‌رود.

### ۶.۱ منابع (References)

- Bertone, G., Hooper, D., & Silk, J. (2005). Particle dark matter: Evidence, candidates and constraints. *Physics Reports*, 405(5–6), 279–390. <https://doi.org/10.1016/j.physrep.2004.08.031>
- Bordag, M., Mohideen, U., & Mostepanenko, V. M. (2001). New developments in the Casimir effect. *Physics Reports*, 353(1–3), 1–205. <https://doi.org/10.1016/S0370-1573(01)00015-1>
- Chopra, A. K. (2020). *Dynamics of structures: Theory and applications to earthquake engineering* (5th ed., SI Units). Pearson Education. <https://www.pearson.com/en-us/subject-catalog/p/dynamics-of-structures/P200000003264>
- Misner, C. W., Thorne, K. S., & Wheeler, J. A. (1973). *Gravitation*. W. H. Freeman and Company. <https://press.princeton.edu/books/hardcover/9780691177793/gravitation>
- Peskin, M. E., & Schroeder, D. V. (1995). *An introduction to quantum field theory*. Westview Press. <https://doi.org/10.1201/9780429503559>

---

<div lang="en" markdown>

## English version { #english-version }

**A Comparative Examination of the Mathematical Foundations of Free Structural Vibration and Vacuum Fluctuations in Quantum Field Theory: Conceptual Boundaries Among Structural Dynamics, Zero-Point Energy, and Dark Matter**

### 1. Preface: A Symbolic Monologue and Philosophical Reflection on the Nature of Stillness and Vibration

The workshop’s silence has sunk into the dust of midnight,  
and the concrete columns stand firm in the twilight,  
where the loads have subsided and everyone believes the structure has fallen into an eternal sleep.  
Yet in the heart of the joints bound with steel, a hidden dance of stress memory awakens;  
as though every strand of matter were counting the beats of a whip once laid across its body.  
I gazed upon the geometry of the beams and saw that stillness is only a deceptive mask  
upon the face of the suffering wrought by tensile forces;  
just as, in the depths of the cosmos, what they call “nothing” is filled with the unseen seething of particles.  
Is not the universe itself an endless structure, wandering between a released load and a lasting vibration?  
In limbo between cold mathematics and our beating emotions, we have made stiffness and mass mourn—  
to say that the absence of an apparent load never means the silence of this body’s hidden vibration;  
and so, at the boundary between earth and the stars, the structure still murmurs and trembles in its silence.

---

### 2. Abstract and Introduction: Defining the Problem and Distinguishing Conceptual Boundaries

#### Abstract
Understanding the behavior of physical systems in the absence of external excitation is a fundamental question in structural engineering and theoretical physics. In civil engineering and structural dynamics, removing dynamic loads does not necessarily lead to immediate rest; rather, the system enters a transient or undamped free-vibration phase. At another level of nature, quantum field theory demonstrates that the vacuum is not devoid of physical events, but instead is a minimum-energy configuration with persistent zero-point fluctuations. Nevertheless, conflating macroscopic mechanical vibrations, quantum vacuum energy, and dark matter has created a methodological flaw in popular and interdisciplinary literature. Drawing on analytical formulations of second-order differential equations, quantum field operators, and the field equations of general relativity, this study establishes the definitive boundaries among these three domains in a standard journal format.

**Keywords:** Structural dynamics, free vibration, quantum vacuum, zero-point fluctuations, dark matter, Casimir effect.

#### Introduction
The study of continuous and discrete mechanical systems shows that a structure’s dynamic response after the effects of the initial loading have been removed results directly from the elastic potential energy and kinetic energy stored in the structure’s mass (Chopra, 2020). In particle physics and quantum field theory (QFT), the concept of the vacuum has been redefined and is recognized as a dynamic state with a nonzero expectation value of the squared field (Peskin & Schroeder, 1995). A precise mathematical account prevents the unscientific extension of structural-dynamics relations to fundamental cosmic phenomena such as dark matter.

---

### 3. Analytical Foundations of Structural Dynamics and the Free-Vibration Response of Systems

In the dynamic analysis of building structures and bridges in civil engineering, the general differential equation governing the vibrational response of a multiple-degree-of-freedom (MDOF) system under external excitation is expressed as follows (Chopra, 2020):

$$\mathbf{M}\ddot{\mathbf{u}}(t) + \mathbf{C}\dot{\mathbf{u}}(t) + \mathbf{K}\mathbf{u}(t) = \mathbf{F}(t)$$

Here, $\mathbf{M}$ is the symmetric positive-definite mass matrix, $\mathbf{C}$ is the viscous damping matrix, $\mathbf{K}$ is the linear elastic stiffness matrix, and $\mathbf{u}(t)$ is the generalized nodal displacement vector as a function of time.

When the dynamic load is removed ($\mathbf{F}(t) = \mathbf{0}$), the structure enters a free-vibration phase because of the energy stored as a result of its initial conditions, including initial displacement $\mathbf{u}(0) = \mathbf{u}_{0}$ and initial velocity $\dot{\mathbf{u}}(0) = {\dot{\mathbf{u}}}_{0}$:

$$\mathbf{M}\ddot{\mathbf{u}}(t) + \mathbf{C}\dot{\mathbf{u}}(t) + \mathbf{K}\mathbf{u}(t) = \mathbf{0}$$

For a linear, undamped, single-degree-of-freedom (SDOF) system ($c = 0$), the differential equation reduces to:

$$m\ddot{u}(t) + ku(t) = 0 \Longrightarrow \ddot{u}(t) + \omega_{n}^{2}u(t) = 0$$

The natural angular frequency of structural vibration ($\omega_{n}$) and the natural period ($T_{n}$) are calculated on the basis of the mass and stiffness distribution as follows:

$$\omega_{n} = \sqrt{\frac{k}{m}},\quad\quad T_{n} = \frac{2\pi}{\omega_{n}} = 2\pi\sqrt{\frac{m}{k}}$$

The analytical free-vibration response of this system is a harmonic function of its initial conditions:

$$u(t) = u(0)\cos\left( \omega_{n}t \right) + \frac{\dot{u}(0)}{\omega_{n}}\sin\left( \omega_{n}t \right)$$

In real structures, the critical damping ratio ($\zeta = c/\left( 2\sqrt{km} \right)$) causes the oscillation amplitude to dissipate gradually according to an exponential envelope $e^{- \zeta\omega_{n}t}$. The damped free-vibration response, with damped angular frequency $\omega_{d} = \omega_{n}\sqrt{1 - \zeta^{2}}$, is given by the following analytical form:

$$u(t) = e^{- \zeta\omega_{n}t}\left\lbrack u(0)\cos\left( \omega_{d}t \right) + \frac{\dot{u}(0) + \zeta\omega_{n}u(0)}{\omega_{d}}\sin\left( \omega_{d}t \right) \right\rbrack$$

To present this subject concretely for an engineered industrial structural frame, the computational data following sudden step loading and rapid release are evaluated as follows: Consider a structure with effective mass $m = 4000\text{ kg}$, lateral stiffness coefficient $k = 160\text{ kN/m}$, and critical damping ratio $\zeta = 0.05$ (5 percent inherent damping in concrete and steel materials). On this basis, the equivalent natural angular frequency $\omega_{n} = \sqrt{160000/4000} = 6.325\text{ rad/s}$, natural vibration period $T_{n} = 2\pi/6.325 \approx 0.993\text{ s}$, and damped oscillation frequency $\omega_{d} = 6.325 \times \sqrt{1 - 0.05^{2}} = 6.317\text{ rad/s}$ are determined.

With an initial displacement resulting from sudden loading of $u(0) = 0.030\text{ m}$ (equivalent to 30 millimeters) and an initial release velocity of $\dot{u}(0) = 0\text{ m/s}$, the continuous decay of the amplitude over time is calculated: at the initial time $t = 0\text{ s}$, the displacement amplitude is 30 millimeters; after one complete period, at $t = 0.993\text{ s}$, the peak amplitude decreases exponentially to $21.9\text{ mm}$; at the end of the second period, at $t = 1.986\text{ s}$, the amplitude reaches $16.0\text{ mm}$; at $t = 2.980\text{ s}$, the amplitude is $11.7\text{ mm}$; and at the end of the fourth period, at $t = 3.973\text{ s}$, the maximum displacement is reduced to $8.5\text{ mm}$. This precise numerical analysis demonstrates that the energy from the sudden loading is entirely dissipated in the mechanical medium and follows a logarithmic-decay pattern.

---

### 4. Quantum Fields and Vacuum Fluctuations: A Physical Examination of the Ground State

In quantum physics, the transition from classical mechanics to field theory is made by quantizing scalar and vector fields. Unlike classical mechanics, where the ground state represents rest and zero energy at the equilibrium point, Heisenberg’s uncertainty principle prevents the field operator $\widehat{\phi}\left( \mathbf{x},t \right)$ and its conjugate momentum $\widehat{\pi}\left( \mathbf{x},t \right)$ from both being zero (Peskin & Schroeder, 1995):

$$\left\lbrack \widehat{\phi}\left( \mathbf{x},t \right),\widehat{\pi}\left( \mathbf{x}',t \right) \right\rbrack = i\hbar\,\delta^{(3)}\left( \mathbf{x} - \mathbf{x}' \right)$$

In Klein–Gordon field theory, the Hamiltonian of the free field is expressed as a collection of harmonic oscillators through the expansion of annihilation (${\widehat{a}}_{\mathbf{p}}$) and creation (${\widehat{a}}_{\mathbf{p}}^{\dagger}$) operators:

$$\widehat{H} = \int \frac{d^{3}p}{(2\pi)^{3}}\,\omega_{\mathbf{p}}\left( {\widehat{a}}_{\mathbf{p}}^{\dagger}{\widehat{a}}_{\mathbf{p}} + \frac{1}{2}(2\pi)^{3}\delta^{(3)}\left( \mathbf{0} \right)\right)$$

The vacuum-state expectation value ($|0\rangle$) of the field is zero, but the expectation value of the squared fluctuations is nonzero because of the zero-point-energy term ($\frac{1}{2}\hbar\omega_{\mathbf{p}}$):

$$\langle 0|\widehat{\phi}\left( \mathbf{x} \right)|0\rangle = 0,\quad\quad\langle 0|{\widehat{\phi}}^{2}\left( \mathbf{x} \right)|0\rangle \neq 0$$

An experimental consequence of these fluctuations is the Casimir effect, in which a change in the density of vacuum states between two parallel conducting plates separated by a distance $a$ produces a quantum attractive force per unit area (Bordag et al., 2001):

$$\frac{F_{c}}{A} = -\frac{\pi^{2}\hbar c}{240\, a^{4}}$$

From the perspective of general relativity and spacetime geometry, the energy–momentum tensor arising from this vacuum energy is directly linked to spacetime curvature in Einstein’s field equations (Misner et al., 1973):

$$G_{\mu\nu} + \Lambda g_{\mu\nu} = \frac{8\pi G}{c^{4}}T_{\mu\nu}$$

This energy is associated with the cosmological constant ($\Lambda$) or dark energy, not with dark matter or the mechanical vibration of structures.

---

### 5. Fundamental Distinctions Among Macroscopic Structural Vibration, the Quantum Vacuum, and Dark Matter

To resolve any ambiguity among structural engineering, particle physics, and cosmology, it is necessary to distinguish precisely the nature, scale, and origin of these phenomena. Dark matter is a component of the universe whose dominant interaction is gravitational. Multiple observational findings, including galaxy rotation curves, gravitational lensing by clusters, and anisotropies in the cosmic microwave background, provide evidence for its existence (Bertone et al., 2005). Dark matter consists of mass and weakly interacting particles; it has no intrinsic connection to the free vibration of a structural framework or to the vacuum’s zero-point energy.

For a clear and systematic account of these distinctions, the following four fundamental aspects should be separated:

1. **Domain and physical scale:** Free structural vibration operates in the macroscopic domain, at the scale of meters and visible material structures. Quantum vacuum fluctuations, by contrast, occur at the subatomic scale, where Planck’s constant ($\hbar$) governs; dark matter is defined at large astrophysical and cosmological scales, from kiloparsecs to megaparsecs.
2. **Governing mathematical equations:** Structural dynamics is described by classical second-order differential equations that include mass, damping, and stiffness matrices ($\mathbf{M}\ddot{\mathbf{u}} + \mathbf{C}\dot{\mathbf{u}} + \mathbf{K}\mathbf{u} = \mathbf{0}$). Vacuum zero-point fluctuations arise from quantum commutation relations and the free-field Hamiltonian ($\left\lbrack \widehat{\phi},\widehat{\pi} \right\rbrack = i\hbar\delta$). Dark matter is analyzed through Einstein’s gravitational field equations ($G_{\mu\nu} = \frac{8\pi G}{c^{4}}T_{\mu\nu}$), on the basis of the distribution of an invisible energy–momentum tensor.
3. **Origin and temporal stability:** Structural vibration results from the conversion of initial strain and kinetic energy and decays over time because of viscous damping ($e^{- \zeta\omega t}$). Vacuum fluctuations, on the other hand, are a stable, undamped state of quantum zero-point energy. Dark matter, in turn, is a material structure that has remained stable throughout the history of the universe’s expansion.
4. **Experimental measurement:** A structure’s vibrational response is recorded using accelerometer sensors and ambient signal-processing methods; vacuum fluctuations are demonstrated through the direct effects of the Casimir force and the Lamb shift; and dark matter is measured by observing gravitational deflection of light and the orbital velocity curves of galaxies.

Therefore, comparing a structure’s free vibration after unloading to the universe after an entanglement or vacuum fluctuation is merely an imaginative analogy and literary metaphor; it is never an equivalent physical theory.

---

### 6. Conclusion and References (APA Style)

By precisely distinguishing the mathematical frameworks, this study has shown that free vibration in structural dynamics results from an imbalance in internal forces, based on initial spatial and velocity conditions in a macroscopic material continuum, and that it always decreases through elastic damping. By contrast, the quantum vacuum is an intrinsic, stable, quantum phenomenon in the context of fundamental fields, explained by zero-point energy. Furthermore, dark matter is a mass-bearing structure with gravitational attraction; it is neither identical to the quantum vacuum nor to the vibrational motion of a mechanical medium. Adhering to a methodological distinction among these domains is a fundamental requirement for original interdisciplinary research.

#### 6.1 References

- Bertone, G., Hooper, D., & Silk, J. (2005). Particle dark matter: Evidence, candidates and constraints. *Physics Reports*, 405(5–6), 279–390. https://doi.org/10.1016/j.physrep.2004.08.031
- Bordag, M., Mohideen, U., & Mostepanenko, V. M. (2001). New developments in the Casimir effect. *Physics Reports*, 353(1–3), 1–205. https://doi.org/10.1016/S0370-1573(01)00015-1
- Chopra, A. K. (2020). *Dynamics of structures: Theory and applications to earthquake engineering* (5th ed., SI Units). Pearson Education. https://www.pearson.com/en-us/subject-catalog/p/dynamics-of-structures/P200000003264
- Misner, C. W., Thorne, K. S., & Wheeler, J. A. (1973). *Gravitation*. W. H. Freeman and Company. https://press.princeton.edu/books/hardcover/9780691177793/gravitation
- Peskin, M. E., & Schroeder, D. V. (1995). *An introduction to quantum field theory*. Westview Press. https://doi.org/10.1201/9780429503559

</div>
