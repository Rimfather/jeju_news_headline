#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static integrity + security checks for the 유럽메뉴학습 bundle (9 packs)."""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
APP = HERE
WEB = os.path.join(APP, "web")
PAGES = os.path.join(REPO, "europe-menu")
ANDROID = os.path.join(APP, "android")
ASSETS = os.path.join(ANDROID, "app", "src", "main", "assets")
AUDIO_AND = os.path.join(ASSETS, "audio")
INDEX = os.path.join(WEB, "index.html")

errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)
        print("FAIL:", msg)


def audio_files(d):
    return sorted(f for f in os.listdir(d) if f.endswith(".mp4"))


# ---------- index.html copies identical ----------
html_web = open(INDEX, encoding="utf-8").read()
for p in (os.path.join(ASSETS, "index.html"), os.path.join(PAGES, "index.html")):
    check(os.path.exists(p), "missing " + p)
    check(open(p, encoding="utf-8").read() == html_web, "index.html differs: " + p)

m = re.search(r'<script id="app-data" type="application/json">(.*?)</script>', html_web, re.S)
check(bool(m), "app-data JSON not found")
data = json.loads(m.group(1))

# ---------- packs ----------
EXPECT = {"FR": (20, 16), "GB": (20, 16), "DE": (20, 16), "ES": (20, 16), "NL": (20, 16),
          "IT": (20, 16), "CZ": (20, 16), "BE": (20, 16), "HR": (20, 16)}
check(list(data.keys()) == ["FR", "GB", "DE", "ES", "NL", "IT", "CZ", "BE", "HR"],
      "pack codes/order wrong: %s" % list(data.keys()))
all_ids = {}
ref_audio = set()
ex_total = 0
ex_no_audio = 0
LANGS = ("ko", "en", "ja", "zh")
for code, (nw, nm) in EXPECT.items():
    p = data[code]
    words, menus = p["words"], p["menus"]
    print("%s: words=%d menus=%d cats=%d menuCats=%d" % (code, len(words), len(menus), len(p["categories"]), len(p["menuCats"])))
    check(len(words) == nw, "%s word count %d != %d" % (code, len(words), nw))
    check(len(menus) == nm, "%s menu count %d != %d" % (code, len(menus), nm))
    for l in LANGS:
        check(bool(p["name"].get(l)), "%s pack name missing %s" % (code, l))
    check(bool(p.get("flag")), "%s flag missing" % code)
    cat_ids = {c["id"] for c in p["categories"]}
    mcat_ids = {c["id"] for c in p["menuCats"]}
    check(len(cat_ids) == 5, "%s word categories != 5" % code)
    check(len(mcat_ids) == 6, "%s menu categories != 6" % code)
    for c in p["categories"] + p["menuCats"]:
        for l in LANGS:
            check(bool((c["label"].get(l) or "").strip()), "%s category %s missing %s" % (code, c["id"], l))
    for kind, arr, catset in (("word", words, cat_ids), ("menu", menus, mcat_ids)):
        for it in arr:
            iid = it["id"]
            check(bool(re.match(r"^[a-z0-9_]{1,64}$", iid)), "bad id %s" % iid)
            check(iid.startswith(code.lower() + "_"), "%s id prefix wrong: %s" % (code, iid))
            check(iid not in all_ids, "duplicate id %s (%s/%s)" % (iid, all_ids.get(iid), code))
            all_ids[iid] = code
            ref_audio.add(iid)
            check(it["cat"] in catset, "%s %s bad cat %s" % (code, iid, it["cat"]))
            for k in ("hanzi", "pinyin", "hangul") + LANGS:
                check(bool((it.get(k) or "").strip()), "%s %s missing %s" % (code, iid, k))
            if kind == "word":
                check(len(it["examples"]) == 2, "%s %s examples %d" % (code, iid, len(it["examples"])))
                for ex in it["examples"]:
                    ex_total += 1
                    for k in ("hanzi",) + LANGS:
                        check(bool((ex.get(k) or "").strip()), "%s %s example missing %s" % (code, iid, k))
                    if ex.get("audio"):
                        ref_audio.add(ex["audio"])
                    else:
                        ex_no_audio += 1
            else:
                joined = "".join(t["h"] for t in it["tokens"])
                check(re.sub(r"\s+", "", joined) == re.sub(r"\s+", "", it["hanzi"]),
                      "%s %s token concat %s != %s" % (code, iid, joined, it["hanzi"]))
                for t in it["tokens"]:
                    for k in ("h", "p") + LANGS:
                        check(bool((t.get(k) or "").strip()), "%s %s token %s missing %s" % (code, iid, t.get("h"), k))

# zh completeness: every item has a real zh meaning (not equal to ko/en)
for code in EXPECT:
    for it in data[code]["words"] + data[code]["menus"]:
        check(it["zh"] != it["ko"] and it["zh"] != it["en"], "%s %s zh not translated" % (code, it["id"]))

# required core native names from the brief
REQ = {
    "FR": ("grillé|rôti|mijoté|frit|salé|sucré|épicé|crémeux|bœuf|porc|poulet|poisson|fromage|légumes|champignon|crème|vin|pain|dessert|café",
           "Soupe à l'oignon, Bouillabaisse, Pot-au-feu, Sole meunière, Moules-frites, Salade niçoise, Ratatouille, Croque-monsieur, Quiche lorraine, Crème brûlée, Tarte Tatin, Profiteroles, Bœuf bourguignon, Coq au vin, Blanquette de veau, Entrecôte grillée"),
    "GB": ("roasted|fried|grilled|smoked|salty|sweet|spicy|creamy|beef|pork|lamb|chicken|cheese|potato|mushroom|tomato|tea|beer|bread|pudding",
           "Leek and potato soup, Scotch broth, Cock-a-leekie soup, Shepherd's pie, Cottage pie, Sunday roast, Bangers and mash, Fish and chips, Smoked salmon, Bubble and squeak, Cauliflower cheese, Ploughman's lunch, Cornish pasty, Sticky toffee pudding, Apple crumble, Victoria sponge cake"),
    "DE": ("gebraten|frittiert|gegrillt|geschmort|süß|salzig|würzig|sauer|Rind|Schwein|Hähnchen|Fisch|Käse|Kartoffel|Pilze|Sauerkraut|Bier|Wein|Brot|Kuchen",
           "Kartoffelsuppe, Gulaschsuppe, Erbsensuppe, Sauerbraten, Schweinebraten, Wiener Schnitzel, Rinderrouladen, Forelle Müllerin Art, Matjesfilet, Käsespätzle, Kartoffelsalat, Brezel, Currywurst, Schwarzwälder Kirschtorte, Apfelstrudel, Bienenstich"),
    "ES": ("a la plancha|frito|asado|guisado|dulce|salado|picante|cremoso|ternera|cerdo|pollo|marisco|queso|patata|setas|tomate|vino|cerveza|pan|postre",
           "Gazpacho, Cocido madrileño, Sopa de ajo, Paella valenciana, Pollo al ajillo, Chuletón de buey, Cordero asado, Pulpo a la gallega, Gambas al ajillo, Tortilla española, Pisto manchego, Croquetas de jamón, Pan con tomate, Churros con chocolate, Crema catalana, Tarta de Santiago"),
    "NL": ("gebakken|gefrituurd|gegrild|gestoofd|zoet|zout|pittig|romig|rundvlees|varkensvlees|kip|vis|kaas|aardappel|champignon|ui|bier|wijn|brood|pannenkoek",
           "Erwtensoep, Uiensoep, Bruine bonensoep, Stamppot boerenkool, Hutspot, Hachee, Biefstuk, Haring, Kibbeling, Hollandse asperges, Rodekool met appel, Bitterballen, Uitsmijter, Stroopwafel, Poffertjes, Appeltaart"),
    "IT": ("alla griglia|fritto|al forno|brasato|dolce|salato|piccante|cremoso|manzo|maiale|pollo|pesce|formaggio|pomodoro|funghi|basilico|vino|birra|pane|caffè",
           "Minestrone, Ribollita, Pasta e fagioli, Pizza margherita, Lasagne alla bolognese, Ossobuco, Bistecca alla fiorentina, Spaghetti alle vongole, Risotto ai frutti di mare, Caprese, Melanzane alla parmigiana, Bruschetta, Arancini, Tiramisù, Panna cotta, Gelato"),
    "CZ": ("grilovaný|smažený|pečený|dušený|sladký|slaný|pikantní|krémový|hovězí|vepřové|kuřecí|ryba|sýr|brambora|houba|zelí|pivo|víno|chléb|káva",
           "Česnečka, Kuřecí vývar, Kulajda, Svíčková na smetaně, Vepřo knedlo zelo, Smažený řízek, Pečené vepřové koleno, Smažený kapr, Pstruh na másle, Bramborák, Šopský salát, Smažený sýr, Chlebíčky, Trdelník, Palačinky, Ovocné knedlíky"),
    "BE": ("grillé|frit|mijoté|braisé|sucré|salé|épicé|crémeux|bœuf|porc|poulet|poisson|fromage|chicon|champignon|légumes|bière|vin|pain|gaufre",
           "Waterzooi, Mosselsoep, Carbonnade flamande, Moules-frites, Vol-au-vent, Filet américain, Paling in 't groen, Garnaalkroketten, Stoemp, Chicons au gratin, Frites, Pistolet, Gaufre de Liège, Dame blanche, Speculoos, Tarte au riz"),
    "HR": ("pečen|pržen|kuhan|dinstan|sladak|slan|ljut|kremast|govedina|svinjetina|piletina|riba|sir|krumpir|gljive|paprika|pivo|vino|kruh|kava",
           "Goveđa juha, Riblja juha, Ćevapi, Pljeskavica, Peka, Pašticada, Sarma, Crni rižot, Škampi na buzaru, Punjene paprike, Blitva s krumpirom, Burek, Štrukli, Kremšnita, Fritule, Rožata"),
}
for code, spec in REQ.items():
    req_words = [x.strip() for x in spec[0].split("|")]
    req_menus = [x.strip() for x in spec[1].split(",")]
    have_w = {w["hanzi"] for w in data[code]["words"]}
    have_m = {x["hanzi"] for x in data[code]["menus"]}
    miss_w = [x for x in req_words if x not in have_w]
    miss_m = [x for x in req_menus if x not in have_m]
    check(not miss_w, "%s required words missing: %s" % (code, miss_w))
    check(not miss_m, "%s required menus missing: %s" % (code, miss_m))

# ---------- audio (3 folders equal, 1:1 with ids, ffprobe) ----------
for d in (os.path.join(WEB, "audio"), os.path.join(PAGES, "audio"), AUDIO_AND):
    files = audio_files(d)
    ids = {f[:-4] for f in files}
    other = [f for f in os.listdir(d) if not f.endswith(".mp4")]
    check(not other, "non-mp4 in %s: %s" % (d, other[:5]))
    check(ids == ref_audio, "%s audio mismatch missing=%s extra=%s" %
          (d, sorted(ref_audio - ids)[:5], sorted(ids - ref_audio)[:5]))
print("examples total: %d | examples_without_audio: %d" % (ex_total, ex_no_audio))
check(ex_no_audio == 0, "examples_without_audio == %d (must be 0)" % ex_no_audio)
check(ex_total == 360, "expected 360 examples, got %d" % ex_total)
print("referenced audio ids: %d | files: %d" % (len(ref_audio), len(audio_files(AUDIO_AND))))
check(len(audio_files(AUDIO_AND)) == len(ref_audio),
      "audio files (%d) not 1:1 with referenced ids (%d)" % (len(audio_files(AUDIO_AND)), len(ref_audio)))
AUDIO_COUNT = 455
check(len(audio_files(AUDIO_AND)) == AUDIO_COUNT, "expected %d audio files, got %d" % (AUDIO_COUNT, len(audio_files(AUDIO_AND))))

bad = []
dur_min, dur_max = 99, 0
for f in audio_files(AUDIO_AND):
    p = os.path.join(AUDIO_AND, f)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,bit_rate:stream=codec_name,sample_rate,channels",
                        "-of", "json", p], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
        st = j["streams"][0]
        dur = float(j["format"]["duration"])
        br = int(j["format"].get("bit_rate", 0))
    except Exception:
        bad.append((f, "ffprobe failed"))
        continue
    dur_min, dur_max = min(dur_min, dur), max(dur_max, dur)
    with open(p, "rb") as fh:
        head = fh.read(min(os.path.getsize(p), 200000))
    moov, mdat = head.find(b"moov"), head.find(b"mdat")
    faststart = moov != -1 and (mdat == -1 or moov < mdat)
    ok = (st.get("codec_name") == "aac" and st.get("channels") == 1
          and str(st.get("sample_rate")) == "24000" and dur > 0.25 and faststart
          and 16000 <= br <= 100000)
    if not ok:
        bad.append((f, st, dur, br, faststart))
check(not bad, "bad audio files: %s" % bad[:5])
print("audio durations: %.2f ~ %.2f s | bad: %d" % (dur_min, dur_max, len(bad)))

# ---------- PWA ----------
man = json.load(open(os.path.join(WEB, "manifest.webmanifest"), encoding="utf-8"))
check(man.get("name") == "유럽메뉴학습", "manifest name wrong")
check(man.get("short_name") == "유럽메뉴", "manifest short_name wrong")
check(man.get("display") == "standalone", "manifest display not standalone")
icon_sizes = {i["sizes"] for i in man.get("icons", [])}
check("192x192" in icon_sizes and "512x512" in icon_sizes, "manifest icons missing 192/512")
for out_dir in (WEB, PAGES):
    for a in ("index.html", "manifest.webmanifest", "sw.js", "icon-192.png", "icon-512.png",
              "icon-maskable-512.png", "apple-touch-icon.png"):
        check(os.path.exists(os.path.join(out_dir, a)), "missing %s/%s" % (out_dir, a))
    sw = open(os.path.join(out_dir, "sw.js"), encoding="utf-8").read()
    check("./index.html" in sw and "./audio/fr_grille.mp4" in sw and "./audio/it_tiramisu.mp4" in sw
          and "./audio/hr_cevapi.mp4" in sw and "./audio/ex_fr_roti_1.mp4" in sw,
          "sw.js precache list incomplete: " + out_dir)
    check("europe-menu-v1-" in sw, "sw.js cache name wrong: " + out_dir)
for tag in ("apple-mobile-web-app-capable", "apple-touch-icon", "theme-color", "manifest"):
    check(tag in html_web, "PWA meta missing: " + tag)
check("유럽메뉴학습" in html_web and "ヨーロッパ料理メニュー学習" in html_web and "Europe Menu Study" in html_web
      and "欧洲菜单学习" in html_web, "4-language titles missing in index.html")
for stale in ("아시아", "asia-menu", "amh_", "asia_menu", "AsiaMenu"):
    check(stale not in html_web, "Asia leftover in index.html: " + stale)
from PIL import Image
im192 = Image.open(os.path.join(WEB, "icon-192.png")); check(im192.size == (192, 192), "icon-192 size wrong")
im512 = Image.open(os.path.join(WEB, "icon-512.png")); check(im512.size == (512, 512), "icon-512 size wrong")

# ---------- security static checks ----------
mf = open(os.path.join(ANDROID, "app", "src", "main", "AndroidManifest.xml"), encoding="utf-8").read()
check("android.permission.INTERNET" not in mf, "INTERNET permission present!")
check("uses-permission" not in mf, "some permission is declared")
check('android:allowBackup="false"' in mf, "allowBackup not false")
check('android:fullBackupContent="false"' in mf, "fullBackupContent not false")
check('android:usesCleartextTraffic="false"' in mf, "usesCleartextTraffic not false")
check('android:networkSecurityConfig="@xml/network_security_config"' in mf, "networkSecurityConfig missing")
check('android:dataExtractionRules="@xml/data_extraction_rules"' in mf, "dataExtractionRules missing")
check('android:debuggable' not in mf, "debuggable declared in manifest")
exp = re.findall(r'android:exported="(\w+)"', mf)
check(exp == ["true"], "exported should be true only once (launcher activity): %s" % exp)

nsc = open(os.path.join(ANDROID, "app", "src", "main", "res", "xml", "network_security_config.xml"), encoding="utf-8").read()
check('cleartextTrafficPermitted="false"' in nsc, "network_security_config cleartext not false")
der = open(os.path.join(ANDROID, "app", "src", "main", "res", "xml", "data_extraction_rules.xml"), encoding="utf-8").read()
check(der.count("<exclude") >= 8, "data_extraction_rules excludes missing")

java = open(os.path.join(ANDROID, "app", "src", "main", "java", "com", "rimfather", "europemenu", "MainActivity.java"), encoding="utf-8").read()
check("package com.rimfather.europemenu;" in java, "java package wrong")
check("TextToSpeech" not in java, "TextToSpeech referenced!")
check("android.speech" not in java, "android.speech referenced!")
check("setWebContentsDebuggingEnabled(false)" in java, "setWebContentsDebuggingEnabled(false) missing")
check("setAllowFileAccessFromFileURLs(false)" in java, "setAllowFileAccessFromFileURLs(false) missing")
check("setAllowUniversalAccessFromFileURLs(false)" in java, "setAllowUniversalAccessFromFileURLs(false) missing")
check("setAllowFileAccess(false)" in java, "setAllowFileAccess(false) missing")
check("setAllowContentAccess(false)" in java, "setAllowContentAccess(false) missing")
check("setBlockNetworkLoads(true)" in java, "setBlockNetworkLoads(true) missing")
check("setSaveFormData(false)" in java, "setSaveFormData(false) missing")
check("setGeolocationEnabled(false)" in java, "setGeolocationEnabled(false) missing")
check("MIXED_CONTENT_NEVER_ALLOW" in java, "MIXED_CONTENT_NEVER_ALLOW missing")
check('Pattern.compile("^[a-z0-9_]{1,64}$")' in java, "id whitelist regex missing")
check("shouldInterceptRequest" in java and "shouldOverrideUrlLoading" in java, "URL blocking overrides missing")
check("file:///android_asset/index.html" in java, "HOME_URL mismatch")
check(re.search(r"https?://", java) is None, "external URL literal in MainActivity.java")
check(re.search(r"https?://", html_web) is None, "external URL literal in index.html")
check(re.search(r"<script[^>]+src=", html_web) is None, "external script tag in index.html")
check(re.search(r"<link[^>]+href=[\"']https?://", html_web) is None, "external link element in index.html")

bg = open(os.path.join(ANDROID, "app", "build.gradle"), encoding="utf-8").read()
check("minifyEnabled true" in bg, "release minifyEnabled true missing")
check("shrinkResources true" in bg, "release shrinkResources true missing")
check("proguard-rules.pro" in bg, "proguardFiles missing")
check('applicationId "com.rimfather.europemenu"' in bg, "applicationId wrong")
check("versionCode 1" in bg and 'versionName "1.0.0"' in bg, "version wrong")
check("minSdk 24" in bg and "compileSdk 34" in bg and "targetSdk 34" in bg, "sdk versions wrong")
pg = open(os.path.join(ANDROID, "app", "proguard-rules.pro"), encoding="utf-8").read()
check("JavascriptInterface" in pg and "AudioBridge" in pg, "proguard bridge keep rules missing")
check("europemenu" in pg, "proguard package path wrong")
strings = open(os.path.join(ANDROID, "app", "src", "main", "res", "values", "strings.xml"), encoding="utf-8").read()
check("유럽메뉴학습" in strings, "app_name wrong")

# docs + workflow + scripts
for d in ("PRIVACY_POLICY.md", "SECURITY.md"):
    check(os.path.exists(os.path.join(APP, "docs", d)), "missing docs/" + d)
    check(os.path.exists(os.path.join(REPO, "europe_menu_app", "docs", d)), "missing repo docs/" + d)
check(os.path.exists(os.path.join(APP, "docs", "build-europe-menu-apk.yml")), "workflow yml missing in docs")
for s in ("verify.py", "test_js.py"):
    check(os.path.exists(os.path.join(REPO, "europe_menu_app", s)), "missing europe_menu_app/" + s)

# untouched legacy files
for legacy in ("server.py", "index.html", "android/app/build.gradle", "china_menu_android/app/build.gradle",
               "asia_menu_app/android/app/build.gradle", "asia-menu/index.html"):
    check(os.path.exists(os.path.join(REPO, legacy)), "legacy file missing: " + legacy)

if errors:
    print("\n%d ERROR(S)" % len(errors))
    sys.exit(1)
print("\nALL STATIC CHECKS PASSED")
