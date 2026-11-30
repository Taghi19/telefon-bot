#!/usr/bin/env python3
"""
Telefon Flip Bot — tap.az + lalafo.az yeni iPhone elanlarını izləyir,
bazardan ucuz və "təmiz" görünənləri Telegram-a göndərir.

Mühit dəyişənləri (GitHub Secrets):
  TG_TOKEN   — @BotFather-dən aldığın bot token
  TG_CHAT_ID — sənin chat id
"""
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

import requests

# ================= AYARLAR =================
DISCOUNT = 0.15          # orta qiymətdən ən az 15% ucuz olsun
MIN_PRICE = 150          # bundan ucuz elanlar (aksesuar, saxta) atılır
MODEL_RE = r"^iPhone (1[3-9]|Air)"   # yalnız iPhone 13 və yuxarı
LALAFO_PAGES = 2         # hər yoxlamada lalafo-dan neçə səhifə (50 elan) oxunsun
HISTORY_LEN = 80         # hər model üçün yadda saxlanan son qiymət sayı

# Bu sözlər varsa elan GÖNDƏRİLMİR (ciddi problem)
HARD_BAD = [
    r"əvəz", r"evez", r"dəyiş", r"deyiş", r"deyis", r"dəyis", r"dəyş", r"deyş",
    r"işləmir", r"islemir", r"işlemir", r"isləmir",
    r"face ?id (yox|getdi|gedib|işləmir)", r"true ?tone yox",
    r"sınıq", r"siniq", r"sınıb", r"sinib", r"qırıq", r"qiriq", r"çat var",
    r"xətt", r"xett", r"ləkə", r"leke",
    r"icloud", r"kilidli", r"ehtiyat hiss", r"yığma", r"yigma",
    r"bilinmeyen", r"unknown part", r"naməlum",
    r"kopya", r"replika", r"dublikat",
    r"bəyan (olunmay|yox|edilməy)", r"beyan (olunmay|yox|edilmey)", r"beyansiz", r"bəyansız",
    r"qeydiyyatsız", r"qeydiyyatsiz", r"qeydiyyat yox", r"reqstrasiya yox", r"registrasiya yox",
    r"set(i|ı)? ba(g|ğ)lan", r"şəbəkə(si)? (yox|bağlı)", r"operator(a)? bağlı",
    r"ll/a", r"amerika (modeli|cihaz)", r"e ?sim(ler|lər)? ba(g|ğ)lan",
    r"rüsum(u)? ödənməy", r"rusumu? odenmey",
    r"zavod de(i|y)l", r"usta(da)? (olub|açıb|acib)",
]
# Bu sözlər varsa göndərilir, amma ⚠️ ilə işarələnir
SOFT_WARN = {
    r"kred|kret": "kredit qeyd olunub — imei.az-da mütləq yoxla",
    r"\b(6\d|7\d) ?(%|pil)|pil ?(6\d|7\d)\b|%(6\d|7\d)": "pil 80%-dən aşağı ola bilər",
    r"(cızıq|ciziq|cizig|cızığ|czg)\w* var": "cızıq qeyd olunub",
    r"barter": "barter istəyir",
}
GOOD = r"zavod|təmirdə olmay|temirde olmay|açılmay|acilmay|dəyişəni yox|deyiseni yox|ideal"

# Başlanğıc orta qiymətlər (30.11.2026, şəxsi satıcılar, AZN).
# Bot işlədikcə öz real qiymət tarixçəsini toplayıb bunları əvəz edir.
SEED_MEDIANS = {
    "iPhone 13 128GB": 540, "iPhone 13 256GB": 600,
    "iPhone 13 Pro 128GB": 600, "iPhone 13 Pro Max 128GB": 600,
    "iPhone 14 128GB": 690, "iPhone 14 Pro 128GB": 830, "iPhone 14 Pro 256GB": 920,
    "iPhone 14 Pro Max 256GB": 900,
    "iPhone 15 128GB": 850, "iPhone 15 Pro 128GB": 1100, "iPhone 15 Pro 256GB": 1200,
    "iPhone 15 Pro Max 256GB": 1230,
    "iPhone 16 128GB": 1200, "iPhone 16 Pro 128GB": 1500, "iPhone 16 Pro 256GB": 1500,
    "iPhone 16 Pro Max 256GB": 1680,
    "iPhone 17 256GB": 2000, "iPhone 17 Pro 256GB": 2100, "iPhone 17 Pro Max 256GB": 2000,
}
# ===========================================

STATE_FILE = Path(__file__).with_name("state.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept-Language": "az,en;q=0.8"})

TAPAZ_LIST = "https://tap.az/elanlar/elektronika/telefonlar?p%5B749%5D=3855"  # yalnız Apple iPhone
LALAFO_API = "https://lalafo.az/api/search/v3/feed/search"
LALAFO_HEADERS = {"device": "pc", "country-id": "13", "language": "az_AZ"}


# ---------- köməkçilər ----------
def norm_model(title: str):
    """'Apple iPhone 14 Pro Max Deep Purple 256GB/6GB' -> 'iPhone 14 Pro Max 256GB'"""
    t = re.sub(r"\s+", " ", title.replace(",", " "))
    m = re.search(r"i ?phone\s*(\d{2}|air|x[rs]?|se)\s*(pro max|pro|plus|mini|max|air|e)?\b", t, re.I)
    if not m:
        return None
    gen = m.group(1).upper() if not m.group(1).isdigit() else m.group(1)
    if gen == "AIR":
        gen = "Air"
    var = (m.group(2) or "").strip().title().replace("Max", "Max")
    st = re.search(r"(\d{2,4})\s*(GB|TB)", t, re.I)
    storage = f"{st.group(1)}{st.group(2).upper()}" if st else ""
    return re.sub(r"\s+", " ", f"iPhone {gen} {var} {storage}").strip()


CLEAN_PHRASES = r"(dəyişəni|deyiseni|dəyişən|deyisen|deyişən|dəyisəni)\s*(yox|yoxdu|yoxdur)|heç nə dəyişməyib|hec ne deyismeyib|dəyişməyib|deyismeyib|deyişmeyib|təmirdə olmayıb|temirde olmayib|ustada olmayıb|ustada olmayib"


def check_text(text: str):
    low = re.sub(CLEAN_PHRASES, " ", text.lower())
    for pat in HARD_BAD:
        if re.search(pat, low):
            return False, [], pat
    warns = [msg for pat, msg in SOFT_WARN.items() if re.search(pat, low)]
    return True, warns, None


def median_for(model, state):
    hist = state["prices"].get(model, [])
    if len(hist) >= 8:
        return statistics.median(hist)
    return SEED_MEDIANS.get(model)


def add_price(model, price, state):
    h = state["prices"].setdefault(model, [])
    h.append(price)
    del h[:-HISTORY_LEN]


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"seen": [], "prices": {}, "initialized": False}


def save_state(state):
    state["seen"] = state["seen"][-6000:]
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=0))


# ---------- tap.az ----------
def next_data(html):
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        raise RuntimeError("tap.az: __NEXT_DATA__ tapılmadı (sayt bloklaya bilər)")
    return json.loads(m.group(1))["props"]["pageProps"]["apolloState"]


def fetch_tapaz():
    r = S.get(TAPAZ_LIST, timeout=30)
    r.raise_for_status()
    st = next_data(r.text)
    out = []
    for k, a in st.items():
        if not k.startswith("Ad:"):
            continue
        out.append({
            "src": "tap.az",
            "id": f"tap:{a['legacyResourceId']}",
            "title": a["title"],
            "price": a.get("price") or 0,
            "shop": bool(a.get("shop")),
            "city": a.get("region", ""),
            "url": "https://tap.az" + a["path"],
            "desc": None,  # yalnız lazım olanda detal səhifədən çəkilir
        })
    return out


def tapaz_details(ad):
    r = S.get(ad["url"], timeout=30)
    r.raise_for_status()
    st = next_data(r.text)
    a = next(v for k, v in st.items() if k.startswith("Ad:"))
    ad["desc"] = a.get("body") or ""
    ad["photos"] = len(a.get("photos") or [])


# ---------- lalafo ----------
def fetch_lalafo():
    out = []
    for page in range(1, LALAFO_PAGES + 1):
        r = S.get(LALAFO_API, headers=LALAFO_HEADERS, timeout=30, params={
            "expand": "url", "page": page, "per-page": 50,
            "category_id": 1361, "sort_by": "newest",
        })
        r.raise_for_status()
        for i in r.json().get("items", []):
            out.append({
                "src": "lalafo",
                "id": f"lal:{i['id']}",
                "title": i.get("title") or "",
                "price": i.get("price") or 0,
                "shop": bool((i.get("user") or {}).get("pro")),
                "city": i.get("city", ""),
                "url": "https://lalafo.az" + (i.get("url") or f"/ads/id-{i['id']}"),
                "desc": i.get("description") or "",
                "photos": len(i.get("images") or []),
            })
        time.sleep(2)
    return out


# ---------- Telegram ----------
def tg_send(text):
    token, chat = os.environ.get("TG_TOKEN"), os.environ.get("TG_CHAT_ID")
    if not token or not chat:
        print("[TG yoxdur]\n" + text + "\n")
        return
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=30, data={
        "chat_id": chat, "text": text, "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    })
    if not r.ok:
        print("Telegram xətası:", r.status_code, r.text[:300])


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(ad, model, med, warns):
    off = round(100 - 100 * ad["price"] / med)
    lines = [
        f"📱 <b>{esc(model)}</b> — <b>{ad['price']} ₼</b>  (orta ~{int(med)} ₼, <b>-{off}%</b>)",
        f"🏷 {ad['src']} · {esc(ad.get('city') or '')} · 📷 {ad.get('photos', '?')} şəkil",
    ]
    if re.search(GOOD, (ad["desc"] or "").lower()):
        lines.append("✅ təsvirdə 'zavod/ideal' yazılıb")
    for w in warns:
        lines.append(f"⚠️ {w}")
    desc = re.sub(r"\s+", " ", ad["desc"] or "").strip()
    if desc:
        lines.append(f"📝 <i>{esc(desc[:350])}</i>")
    lines.append("")
    lines.append("👉 Əvvəl IMEI istə → imei.az yoxla → Parts &amp; Service şəkli istə")
    lines.append(ad["url"])
    return "\n".join(lines)


# ---------- əsas ----------
def main():
    state = load_state()
    seen = set(state["seen"])
    ads = []
    for name, fn in (("tap.az", fetch_tapaz), ("lalafo", fetch_lalafo)):
        try:
            got = fn()
            print(f"{name}: {len(got)} elan")
            ads += got
        except Exception as e:
            print(f"{name} XƏTA: {e}", file=sys.stderr)

    first_run = not state.get("initialized")
    sent = 0
    for ad in ads:
        if ad["id"] in seen:
            continue
        seen.add(ad["id"])
        state["seen"].append(ad["id"])

        model = norm_model(ad["title"])
        if not model or ad["price"] < MIN_PRICE:
            continue
        if not ad["shop"]:
            add_price(model, ad["price"], state)   # qiymət tarixçəsi (yalnız şəxsi satıcılar)
        if first_run or ad["shop"] or not re.search(MODEL_RE, model):
            continue
        med = median_for(model, state)
        if not med or ad["price"] > (1 - DISCOUNT) * med:
            continue

        if ad["desc"] is None:
            try:
                tapaz_details(ad)
                time.sleep(1.5)
            except Exception as e:
                print("detal xətası", ad["url"], e, file=sys.stderr)
                continue
        ok, warns, why = check_text(ad["title"] + " " + ad["desc"])
        if not ok:
            print(f"atıldı ({why}): {ad['url']}")
            continue
        tg_send(fmt(ad, model, med, warns))
        sent += 1

    if first_run:
        state["initialized"] = True
        print("İlk işə salınma: mövcud elanlar yadda saxlandı, bildiriş göndərilmədi.")
    save_state(state)
    print(f"Göndərildi: {sent}")


if __name__ == "__main__":
    main()
