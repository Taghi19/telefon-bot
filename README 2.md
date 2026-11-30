# Telefon Flip Bot

Bu bot tap.az və lalafo.az saytlarında yeni çıxan iPhone elanlarını hər 5 dəqiqədən bir yoxlayır. Bazardan **15%+ ucuz** olan və təsvirində problem yazılmayan elanları sənə Telegram-a göndərir. GitHub Actions-da pulsuz işləyir, ayrıca server lazım deyil.

## Quraşdırma (~10 dəq)

### 1. Telegram botu yarat
1. Telegram-da **@BotFather** botunu aç və `/newbot` yaz. Bota ad ver, sonra sənə **token** verəcək (formatı `123456:ABC...` kimidir).
2. Yeni yaratdığın bota keç və `/start` yaz.
3. Brauzerdə bu ünvanı aç: `https://api.telegram.org/bot<TOKEN>/getUpdates`. Cavabda `"chat":{"id":123456789` hissəsini tap, bu rəqəm sənin **chat id**-indir.

### 2. GitHub repo yarat
1. github.com-da yeni repo yarat. Repo **Public** olmalıdır, çünki public repolarda Actions limitsiz pulsuzdur. Private repoda ayda verilən 2000 dəqiqə bu bota çatmır.
2. Bu qovluqdakı faylları repoya yüklə: `bot.py`, `README.md` və `.github/workflows/bot.yml`.

### 3. Secret-ləri əlavə et
Repoda **Settings → Secrets and variables → Actions → New repository secret** bölməsinə keç və iki secret yarat:
- `TG_TOKEN` — BotFather-in verdiyi token
- `TG_CHAT_ID` — 1-ci addımda tapdığın chat id

Token kodda saxlanmır, yalnız secret kimi qalır, ona görə repo public olsa da təhlükəsizdir.

### 4. Botu işə sal
Repoda **Actions → telefon-bot → Run workflow** düyməsini bas.
- **İlk işə salınma:** bot mövcud elanları yadda saxlayır, sənə heç nə göndərmir.
- **Sonrakı işə salınmalar:** yalnız yeni elanlar haqqında bildiriş gəlir.

## Ayarlar (`bot.py`-in əvvəlində)
- `DISCOUNT = 0.15` — elanın orta qiymətdən ən az neçə faiz ucuz olması lazımdır
- `MODEL_RE` — hansı modellər izlənir (hazırda iPhone 13 və yuxarı)
- `HARD_BAD` — bu sözlər olan elanlar göndərilmir: "dəyişib", "bəyan olunmayıb", "seti bağlanıb", "LL/A", "icloud" və s.
- `SOFT_WARN` — bu sözlər olan elanlar göndərilir, amma ⚠️ ilə işarələnir: kredit, aşağı pil, cızıq
- `SEED_MEDIANS` — başlanğıc orta qiymətlər. Bot işlədikcə hər model üçün öz real qiymət tarixçəsini toplayır və bunları avtomatik əvəz edir.

## Bilmən lazım olanlar
- GitHub cron-u dəqiq işləmir, yoxlamalar bəzən 5–15 dəqiqə gecikir.
- Bot elanların şəkillərini görmür. "Zavod" yazılan elan da yalan ola bilər, buna görə hər elanda yenə: **IMEI istə → imei.az-da yoxla → Parts & Service ekran görüntüsünü istə**.
- tap.az GitHub serverlərinin IP-lərini bloklaya bilər. Actions loglarında `tap.az XƏTA` çıxsa, bot yalnız lalafo ilə işləməyə davam edəcək.
- GitHub 60 gün aktivlik olmayan repolarda cron-u söndürür. Bot hər işə düşəndə `state.json`-u commit etdiyi üçün bu problem olmamalıdır.
