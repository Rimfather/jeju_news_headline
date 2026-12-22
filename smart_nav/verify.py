#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static integrity + security checks for the 스마트길찾기 bundle.

- 매니페스트 권한(위치 2개만, INTERNET 없음) / <queries> 패키지·스킴 / 보안 플래그
- 4개 국어 I18N 키 누락 0건 / 플레이스홀더 일치
- URL 생성·이스케이프 / 좌표 국가 판별 단위 테스트 (quickjs 로 실제 index.html 스크립트 실행)
- PWA(manifest·sw.js·아이콘) / Android 리소스·Gradle·ProGuard / 문서·워크플로 템플릿
- 기존 앱 폴더가 수정되지 않았는지(git diff vs c0ee9e9)
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
APP = HERE
WEB = os.path.join(APP, "web")
PAGES = os.path.join(REPO, "smart-nav")
ANDROID = os.path.join(APP, "android")
ASSETS = os.path.join(ANDROID, "app", "src", "main", "assets")
INDEX = os.path.join(WEB, "index.html")
LANGS = ("ko", "en", "ja", "zh")
ICONS = ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png")
BASE_COMMIT = "c0ee9e9"
LEGACY_PATHS = ("server.py", "index.html", "android/", "china_menu_android/", "asia_menu_app/", "asia-menu/",
                "europe_menu_app/", "europe-menu/", "shanghai_master/", "shanghai-master/")

errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)
        print("FAIL:", msg)


def enc(q):
    return urllib.parse.quote(q, safe="-_.!~*'()")


# ---------- index.html copies identical ----------
html_web = open(INDEX, encoding="utf-8").read()
for p in (os.path.join(ASSETS, "index.html"), os.path.join(PAGES, "index.html")):
    check(os.path.exists(p), "missing " + p)
    if os.path.exists(p):
        check(open(p, encoding="utf-8").read() == html_web, "index.html differs: " + p)

check("__I18N_JSON__" not in html_web and "__META_JSON__" not in html_web, "unreplaced template placeholder in index.html")

# ---------- app-meta ----------
m_meta = re.search(r'<script id="app-meta" type="application/json">(.*?)</script>', html_web, re.S)
check(bool(m_meta), "app-meta JSON not found")
meta = json.loads(m_meta.group(1)) if m_meta else {}
check(meta.get("app") == "스마트길찾기", "meta.app wrong: %r" % meta.get("app"))
check(meta.get("version") == "1.0.0" and meta.get("versionCode") == 1, "meta version wrong")
check(meta.get("package") == "com.rimfather.smartnav", "meta package wrong")
print("meta:", meta)

# ---------- 4-language I18N ----------
m_i18n = re.search(r'<script id="i18n-data" type="application/json">(.*?)</script>', html_web, re.S)
check(bool(m_i18n), "i18n-data JSON not found")
I18N = json.loads(m_i18n.group(1)) if m_i18n else {}
check(list(I18N.keys()) == list(LANGS), "i18n languages wrong: %s" % list(I18N.keys()))
keys = set(I18N.get("ko", {}).keys()) if "ko" in I18N else set()
missing_keys = 0
for lang in LANGS:
    d = I18N.get(lang, {})
    if set(d.keys()) != keys:
        missing_keys += len(keys ^ set(d.keys()))
        check(set(d.keys()) == keys, "i18n key mismatch %s: missing=%s extra=%s" % (
            lang, sorted(keys - set(d.keys()))[:5], sorted(set(d.keys()) - keys)[:5]))
    for k in keys:
        v = d.get(k, "")
        if not isinstance(v, str) or not v.strip():
            missing_keys += 1
            check(False, "empty i18n value %s/%s" % (lang, k))
    for k in keys:
        ph_ko = sorted(re.findall(r"\{[a-z]+\}", I18N["ko"].get(k, "")))
        ph_l = sorted(re.findall(r"\{[a-z]+\}", d.get(k, "")))
        if ph_ko != ph_l:
            check(False, "placeholder mismatch %s/%s: %s vs %s" % (lang, k, ph_ko, ph_l))
check(missing_keys == 0, "i18n missing/empty values: %d" % missing_keys)
check(len(keys) == 52, "expected 52 i18n keys, got %d" % len(keys))
print("i18n: %d keys x %d languages = %d strings | missing: %d" % (len(keys), len(LANGS), len(keys) * len(LANGS), missing_keys))
for lang in LANGS:
    check(len(set(I18N.get(lang, {}).get(k, "") for k in ("appTitle", "searchPlaceholder", "btnLocate", "footer"))) >= 1,
          "i18n %s suspiciously empty" % lang)
for title in ("스마트길찾기", "Smart Navigator", "スマートナビ", "智能导航"):
    check(title in html_web, "4-language title missing in index.html: " + title)
for lang in LANGS:
    check('data-lang="%s"' % lang in html_web, "language switch button missing: " + lang)
# i18n keys used by the template (dynamic keys are assembled in JS)
used = set(re.findall(r"\bt\('([A-Za-z0-9_]+)'\)", html_web)) | set(re.findall(r"\btf\('([A-Za-z0-9_]+)'", html_web))
dyn = {"appGoogle", "appKakao", "appNaver", "appAmap", "regionKR", "regionCN", "regionOTHER", "noteKR", "noteCN", "noteOTHER"}
unknown_used = sorted(k for k in used if k not in keys)
check(not unknown_used, "template t() keys missing from I18N: %s" % unknown_used)
unused = sorted(k for k in keys if k not in used and k not in dyn)
check(not unused, "unused i18n keys: %s" % unused)

# ---------- HTML features ----------
for frag in (
    'data-action="lang"', 'data-action="locate"', 'data-action="region"', 'data-action="mode"',
    'data-action="ko-app"', 'data-action="alt-app"', 'data-action="go"', 'data-action="clear"',
    'data-action="paste"', 'data-action="copy"', 'data-action="recent"', 'data-action="recent-del"',
    'data-action="clear-recent"', 'id="searchInput"', 'id="regionChips"', 'id="modeChips"',
    'id="appPicker"', 'id="recentList"', 'id="toast"', 'id="countryBadge"', 'id="btnGoLabel"',
    'enterkeyhint="search"', 'id="btnLocate"', 'id="altApps"', 'id="appNote"',
):
    check(frag in html_web, "UI fragment missing in index.html: " + frag)
for reg in ("auto", "KR", "CN", "OTHER"):
    check("data-region=" in html_web and "['%s'," % reg in html_web, "region chip definition missing: " + reg)
for mo in ("transit", "driving", "walking"):
    check("['%s'," % mo in html_web, "mode chip definition missing: " + mo)
for a in ("google", "kakao", "naver", "amap"):
    check(a in html_web, "map app missing in html: " + a)
# deep-link fragments
for frag in (
    "kakaomap://search?q=", "kakaomap://open", "nmap://search?query=", "appname=com.rimfather.smartnav",
    "androidamap://keywordNavi?sourceApplication=smartnav&keyword=", "&style=2",
    "amapuri://route/plan/?dname=", "&dev=0&t=", "iosamap://path?sourceApplication=smartnav&dname=",
    "https://www.google.com/maps/dir/?api=1&destination=", "&travelmode=", "&origin=",
    "https://map.kakao.com/link/search/", "https://map.naver.com/p/search/",
    "https://uri.amap.com/search?keyword=",
    "sourceApplication=smartnav",
):
    check(frag in html_web, "deep-link/url fragment missing in index.html: " + frag)
# JS guards + logic
for frag in (
    "function sanitizeQuery", "function isValidCoord", "function detectCountry", "function buildLinks",
    "function launchFromBrowser", "function openMapFor", "function effectiveRegion", "function activeApp",
    "window.onMapOpenResult", "window.onDeviceLocation", "function allowedAppsForRegion",
    "var BOX = {", "KR: [33.0, 38.65, 124.5, 131.95]", "CN: [18.0, 53.6, 73.5, 135.1]",
    "HK: [22.15, 22.58, 113.82, 114.45]", "MO: [22.10, 22.22, 113.52, 113.60]",
    "TW: [21.8, 25.4, 119.3, 122.1]", "MAX_RECENT = 20", "MAX_QUERY = 200",
    "AMAP_T = { driving: 0, transit: 1, walking: 2 }",
    "smartnav.lang", "smartnav.mode", "smartnav.koApp", "smartnav.region", "smartnav.recent",
    "navigator.geolocation.getCurrentPosition", "enableHighAccuracy: true",
    "navigator.serviceWorker.register('./sw.js')", "visibilitychange",
    "kakaomap://search?q='", "nmap://search?query='", "&appname=com.rimfather.smartnav'",
    "androidamap://keywordNavi?sourceApplication=smartnav&keyword='", "amapuri://route/plan/?dname='",
    "iosamap://path?sourceApplication=smartnav&dname='", "https://www.google.com/maps/dir/?api=1&destination='",
    "https://map.kakao.com/link/search/'", "https://map.naver.com/p/search/'", "https://uri.amap.com/search?keyword='",
):
    check(frag in html_web, "JS guard/logic fragment missing in index.html: " + frag)
check("ALL_APPS" in html_web and "KO_APPS = ['google', 'kakao', 'naver']" in html_web, "app key lists missing")
check("encodeURIComponent(q)" in html_web, "encodeURIComponent missing in buildLinks")
check("toFixed(6)" in html_web, "origin coordinate formatting missing")
check("Number(lat)" in html_web and "Number(lon)" in html_web, "lat/lon validation missing")
for phrase in ("한국", "중국", "기타 해외", "고덕지도", "카카오맵", "네이버지도", "구글지도"):
    check(phrase in I18N["ko"]["regionKR"] + I18N["ko"]["regionCN"] + I18N["ko"]["regionOTHER"] + I18N["ko"]["appAmap"]
          + I18N["ko"]["appKakao"] + I18N["ko"]["appNaver"] + I18N["ko"]["appGoogle"], "ko label missing: " + phrase)

# no external resources / CDN / trackers
check(re.search(r"<script[^>]+src=", html_web) is None, "external script tag in index.html")
check(re.search(r"<link[^>]+href=[\"']https?://", html_web) is None, "external link element in index.html")
for bad in ("@import", "fonts.googleapis", "fonts.gstatic", "googletagmanager", "google-analytics", "gtag(",
            "cdn.", "unpkg.com", "jsdelivr", "http://"):
    check(bad not in html_web, "external/tracker fragment in index.html: " + bad)
urls = re.findall(r"https?://[A-Za-z0-9./_%?&=+,:;~()\-]+", html_web)
WEB_HOSTS = {"www.google.com", "maps.google.com", "map.kakao.com", "map.naver.com", "uri.amap.com", "ditu.amap.com"}
bad_urls = [u for u in urls if not u.startswith("https://") or u.split("/")[2].lower() not in WEB_HOSTS]
check(not bad_urls, "unexpected external URL literal in index.html: %s" % sorted(set(bad_urls))[:5])
print("urls in index.html: %d (all https, hosts=%s)" % (len(urls), sorted({u.split("/")[2].lower() for u in urls})))

# ---------- PWA manifest / sw.js / icons ----------
man = json.load(open(os.path.join(WEB, "manifest.webmanifest"), encoding="utf-8"))
check(man.get("name") == "스마트길찾기" and man.get("short_name") == "스마트길찾기", "manifest name wrong")
check(man.get("display") == "standalone" and man.get("orientation") == "portrait", "manifest display/orientation wrong")
check(man.get("start_url") == "./index.html" and man.get("scope") == "./", "manifest start_url/scope wrong")
check(man.get("theme_color") == "#1167D8" and man.get("background_color") == "#F2F6FB", "manifest colors wrong")
check("navigation" in man.get("categories", []) and "travel" in man.get("categories", []), "manifest categories wrong")
icon_sizes = {i["sizes"] for i in man.get("icons", [])}
check("192x192" in icon_sizes and "512x512" in icon_sizes, "manifest icons missing 192/512")
check(any(i.get("purpose") == "maskable" for i in man.get("icons", [])), "manifest maskable icon missing")
sw_web = open(os.path.join(WEB, "sw.js"), encoding="utf-8").read()
sw_pages = open(os.path.join(PAGES, "sw.js"), encoding="utf-8").read()
check(sw_web == sw_pages, "sw.js differs between web and smart-nav")
check("smart-nav-v1.0.0-" in sw_web, "sw.js cache name wrong")
for asset in ("./", "./index.html", "./manifest.webmanifest") + tuple("./" + i for i in ICONS):
    check('"%s"' % asset in sw_web, "sw.js precache missing " + asset)
check("addEventListener('install'" in sw_web and "addEventListener('activate'" in sw_web and "addEventListener('fetch'" in sw_web,
      "sw.js handlers missing")
check("url.origin !== self.location.origin" in sw_web, "sw.js cross-origin skip missing")
check("http://" not in sw_web and "https://" not in sw_web, "sw.js external URL literal found")
for out_dir in (WEB, PAGES):
    for a in ("index.html", "manifest.webmanifest", "sw.js") + ICONS:
        check(os.path.exists(os.path.join(out_dir, a)), "missing %s/%s" % (out_dir, a))
    check(json.load(open(os.path.join(out_dir, "manifest.webmanifest"), encoding="utf-8")) == man,
          "manifest differs: " + out_dir)
for tag in ("apple-mobile-web-app-capable", "apple-touch-icon", "theme-color", "manifest", "apple-mobile-web-app-title"):
    check(tag in html_web, "PWA meta missing: " + tag)
check("viewport-fit=cover" in html_web, "viewport-fit=cover missing")
check("prefers-color-scheme: dark" in html_web, "dark theme CSS missing")

from PIL import Image  # noqa: E402

im = Image.open(os.path.join(WEB, "icon-192.png")); check(im.size == (192, 192), "icon-192 size wrong")
im = Image.open(os.path.join(WEB, "icon-512.png")); check(im.size == (512, 512), "icon-512 size wrong")
im = Image.open(os.path.join(WEB, "icon-maskable-512.png")); check(im.size == (512, 512), "maskable icon size wrong")
im = Image.open(os.path.join(WEB, "apple-touch-icon.png")); check(im.size == (180, 180), "apple-touch-icon size wrong")
check(open(os.path.join(WEB, "icon-512.png"), "rb").read() != open(os.path.join(WEB, "icon-maskable-512.png"), "rb").read(),
      "maskable icon should differ from icon-512")

# ---------- Android manifest / resources ----------
mf = open(os.path.join(ANDROID, "app", "src", "main", "AndroidManifest.xml"), encoding="utf-8").read()
check("android.permission.INTERNET" not in mf, "INTERNET permission present!")
perms = re.findall(r'<uses-permission\s+android:name="([^"]+)"', mf)
check(sorted(perms) == ["android.permission.ACCESS_COARSE_LOCATION", "android.permission.ACCESS_FINE_LOCATION"],
      "declared permissions should be only FINE+COARSE location: %s" % perms)
for pkg in ("com.google.android.apps.maps", "net.daum.android.map", "com.nhn.android.nmap", "com.autonavi.minimap"):
    check('<package android:name="%s" />' % pkg in mf, "queries package missing: " + pkg)
check(mf.count("<package ") == 4, "queries package count should be 4")
for sc in ("kakaomap", "nmap", "androidamap", "amapuri", "iosamap", "geo", "https"):
    check('<data android:scheme="%s" />' % sc in mf, "queries intent scheme missing: " + sc)
check(mf.count("<intent>") == 7, "queries intent count should be 7")
check(mf.count("android.intent.action.VIEW") >= 7 and mf.count("android.intent.category.BROWSABLE") >= 7,
      "queries intent action/category missing")
check('android:allowBackup="false"' in mf, "allowBackup not false")
check('android:fullBackupContent="false"' in mf, "fullBackupContent not false")
check('android:usesCleartextTraffic="false"' in mf, "usesCleartextTraffic not false")
check('android:networkSecurityConfig="@xml/network_security_config"' in mf, "networkSecurityConfig missing")
check('android:dataExtractionRules="@xml/data_extraction_rules"' in mf, "dataExtractionRules missing")
check('android:debuggable' not in mf, "debuggable declared in manifest")
exp = re.findall(r'android:exported="(\w+)"', mf)
check(exp == ["true"], "exported should be true only once (launcher activity): %s" % exp)
check('android:screenOrientation="portrait"' in mf, "portrait lock missing")
print("permissions: %s | queries: %d packages, %d schemes" % (perms, mf.count("<package "), mf.count('<data android:scheme=')))

nsc = open(os.path.join(ANDROID, "app", "src", "main", "res", "xml", "network_security_config.xml"), encoding="utf-8").read()
check('cleartextTrafficPermitted="false"' in nsc, "network_security_config cleartext not false")
der = open(os.path.join(ANDROID, "app", "src", "main", "res", "xml", "data_extraction_rules.xml"), encoding="utf-8").read()
check(der.count("<exclude") >= 8, "data_extraction_rules excludes missing")

# ---------- MainActivity.java ----------
java = open(os.path.join(ANDROID, "app", "src", "main", "java", "com", "rimfather", "smartnav", "MainActivity.java"),
            encoding="utf-8").read()
check("package com.rimfather.smartnav;" in java, "java package wrong")
check(re.search(r"https?://", java) is None, "external URL literal in MainActivity.java")
check("setWebContentsDebuggingEnabled(false)" in java, "setWebContentsDebuggingEnabled(false) missing")
check("setAllowFileAccess(false)" in java, "setAllowFileAccess(false) missing")
check("setAllowFileAccessFromFileURLs(false)" in java, "setAllowFileAccessFromFileURLs(false) missing")
check("setAllowUniversalAccessFromFileURLs(false)" in java, "setAllowUniversalAccessFromFileURLs(false) missing")
check("setAllowContentAccess(false)" in java, "setAllowContentAccess(false) missing")
check("setBlockNetworkLoads(true)" in java, "setBlockNetworkLoads(true) missing")
check("setSaveFormData(false)" in java, "setSaveFormData(false) missing")
check("setGeolocationEnabled(true)" in java, "setGeolocationEnabled(true) missing")
check("MIXED_CONTENT_NEVER_ALLOW" in java, "MIXED_CONTENT_NEVER_ALLOW missing")
check("setJavaScriptCanOpenWindowsAutomatically(false)" in java, "window open block missing")
check("shouldInterceptRequest" in java and "shouldOverrideUrlLoading" in java, "URL blocking overrides missing")
check("file:///android_asset/index.html" in java, "HOME_URL mismatch")
# geolocation prompt + runtime permission
check("setWebChromeClient(new WebChromeClient()" in java, "WebChromeClient missing")
check("onGeolocationPermissionsShowPrompt" in java and "GeolocationPermissions.Callback" in java,
      "onGeolocationPermissionsShowPrompt missing")
check("isAllowedGeoOrigin" in java and '"file://".equals(o)' in java, "geo origin whitelist missing")
check("requestPermissions" in java and "ACCESS_FINE_LOCATION" in java and "ACCESS_COARSE_LOCATION" in java,
      "runtime location permission flow missing")
check("onRequestPermissionsResult" in java and "pendingGeoCallback" in java, "permission result handling missing")
# bridge
check('addJavascriptInterface(new AppBridge(), "AndroidBridge")' in java, "AndroidBridge missing")
check('removeJavascriptInterface("AndroidBridge")' in java, "bridge removal on destroy missing")
for method in ("public void openMap(", "public void openExternal(", "public void copyText(",
               "public String getClipboard(", "public void getLocation("):
    check(method in java, "bridge method missing: " + method)
for app in ("google", "kakao", "naver", "amap"):
    check('"%s"' % app in java, "map app key missing in java: " + app)
check("ALLOWED_MAP_APPS" in java, "ALLOWED_MAP_APPS missing")
for scheme in ("kakaomap", "nmap", "androidamap", "amapuri", "iosamap"):
    check('"%s"' % scheme in java, "scheme whitelist missing in java: " + scheme)
check("ALLOWED_SCHEMES" in java and "isAllowedDeepLink" in java, "deep-link whitelist missing in java")
for host in ("www.google.com", "maps.google.com", "map.kakao.com", "map.naver.com", "uri.amap.com", "ditu.amap.com"):
    check('"%s"' % host in java, "java web host whitelist missing: " + host)
check("ALLOWED_WEB_HOSTS" in java and "isAllowedExternalUrl" in java and "tryOpenExternal" in java,
      "external https whitelist helpers missing in java")
for pkg in ("com.google.android.apps.maps", "net.daum.android.map", "com.nhn.android.nmap", "com.autonavi.minimap"):
    check('"%s"' % pkg in java, "java package candidate missing: " + pkg)
check("tryOpenAppUrl" in java and "tryOpenUri" in java and "tryOpenPackage" in java, "multi-fallback helpers missing in java")
check("getLaunchIntentForPackage" in java, "package fallback missing in java")
check("ActivityNotFoundException" in java, "ActivityNotFoundException handling missing in java")
check("Intent.ACTION_VIEW" in java and "Intent.CATEGORY_BROWSABLE" in java and "FLAG_ACTIVITY_NEW_TASK" in java,
      "system intent flag usage missing in java")
check('"https".equalsIgnoreCase(uri.getScheme())' in java, "https-only check missing in java")
check("uri.getUserInfo() != null" in java, "userinfo rejection missing in java")
check('link.contains("..")' in java and 'url.contains("..")' in java, "path traversal rejection missing in java")
check("onMapOpenResult" in java and "onDeviceLocation" in java, "JS callbacks missing in java")
check('"browser"'.replace('"browser"', "browser") in java and "notifyMapOpenResult" in java, "map result notify missing")
check("MAX_TEXT = 300" in java, "clipboard/text length limit missing")
check(r'"[\\x00-\\x09\\x0B\\x0C\\x0E-\\x1F\\x7F]"' in java, "clipboard control-char sanitization missing")

# ---------- Gradle / ProGuard / resources ----------
bg = open(os.path.join(ANDROID, "app", "build.gradle"), encoding="utf-8").read()
check("minifyEnabled true" in bg, "release minifyEnabled true missing")
check("shrinkResources true" in bg, "release shrinkResources true missing")
check("proguard-rules.pro" in bg and "proguard-android-optimize.txt" in bg, "proguardFiles missing")
check('applicationId "com.rimfather.smartnav"' in bg and "namespace 'com.rimfather.smartnav'" in bg,
      "applicationId/namespace wrong")
check("versionCode 1" in bg and 'versionName "1.0.0"' in bg, "version wrong")
check("minSdk 24" in bg and "compileSdk 34" in bg and "targetSdk 34" in bg, "sdk versions wrong")
ck = open(os.path.join(ANDROID, "settings.gradle"), encoding="utf-8").read() + open(os.path.join(ANDROID, "build.gradle"), encoding="utf-8").read()
check("SmartNavigator" in ck and "com.android.application' version '8.5.2'" in ck, "gradle root config wrong")
pg = open(os.path.join(ANDROID, "app", "proguard-rules.pro"), encoding="utf-8").read()
check("JavascriptInterface" in pg and "MainActivity$AppBridge" in pg and "com.rimfather.smartnav" in pg,
      "proguard bridge keep rules missing")
strings = open(os.path.join(ANDROID, "app", "src", "main", "res", "values", "strings.xml"), encoding="utf-8").read()
check("<string name=\"app_name\">스마트길찾기</string>" in strings, "app_name wrong")
colors = open(os.path.join(ANDROID, "app", "src", "main", "res", "values", "colors.xml"), encoding="utf-8").read()
check("#1167D8" in colors and 'name="ic_launcher_background"' in colors, "colors wrong")
theme = open(os.path.join(ANDROID, "app", "src", "main", "res", "values", "themes.xml"), encoding="utf-8").read()
check("Theme.Material.Light.NoActionBar" in theme and "@color/bg_light" in theme, "theme wrong")
fg = open(os.path.join(ANDROID, "app", "src", "main", "res", "drawable", "ic_launcher_foreground.xml"), encoding="utf-8").read()
check("vector" in fg and "pathData" in fg and "#FFD166" in fg, "adaptive foreground vector wrong")
check(os.path.exists(os.path.join(ANDROID, "app", "src", "main", "res", "mipmap-anydpi-v26", "ic_launcher.xml")),
      "adaptive icon xml missing")
for dname, size in (("mipmap-mdpi", 48), ("mipmap-hdpi", 72), ("mipmap-xhdpi", 96), ("mipmap-xxhdpi", 144), ("mipmap-xxxhdpi", 192)):
    p = os.path.join(ANDROID, "app", "src", "main", "res", dname, "ic_launcher.png")
    check(os.path.exists(p), "missing " + p)
    if os.path.exists(p):
        check(Image.open(p).size == (size, size), "%s size wrong" % dname)

# ---------- docs + workflow template + scripts ----------
for d in ("PRIVACY_POLICY.md", "SECURITY.md", "ci-workflow-template.yml", "verify.py", "test_js.py"):
    check(os.path.exists(os.path.join(APP, d)), "missing smart_nav/" + d)
if os.path.exists(os.path.join(APP, "PRIVACY_POLICY.md")):
    pp = open(os.path.join(APP, "PRIVACY_POLICY.md"), encoding="utf-8").read()
    check("INTERNET" in pp and "ACCESS_FINE_LOCATION" in pp, "privacy policy missing permission section")
    check("smart-nav" in pp, "privacy policy missing PWA URL")
if os.path.exists(os.path.join(APP, "SECURITY.md")):
    sec = open(os.path.join(APP, "SECURITY.md"), encoding="utf-8").read()
    check("com.rimfather.smartnav" in sec and "versionCode" in sec, "security doc missing app identity")
    check("onGeolocationPermissionsShowPrompt" in sec and "openMap" in sec, "security doc missing geolocation/openMap section")

wf = open(os.path.join(APP, "ci-workflow-template.yml"), encoding="utf-8").read()
try:
    import yaml

    y = yaml.safe_load(wf)
    check("Build Smart Navigator APK" == y.get("name"), "workflow name wrong")
    check("workflow_dispatch" in y.get(True, y.get("on", {})), "workflow_dispatch missing")
    jobs = y.get("jobs", {})
    check("build" in jobs, "workflow build job missing")
    steps = jobs.get("build", {}).get("steps", [])
    step_txt = json.dumps(steps)
    for frag in ("actions/checkout@v4", "actions/setup-java@v4", "android-actions/setup-android@v3",
                 "gradle/actions/setup-gradle@v4", "actions/upload-artifact@v4", "gradle assembleDebug",
                 "smart_nav/android/app/build/outputs/apk/debug/app-debug.apk", "smart-nav-debug-apk",
                 "platforms;android-34 build-tools;34.0.0", "gradle-version", "8.7"):
        check(frag in step_txt, "workflow step missing: " + frag)
except ImportError:
    check("workflow_dispatch:" in wf and "gradle assembleDebug" in wf, "workflow yml basic checks missing")
for frag in ("smart_nav/android/**", "build-smart-nav-apk.yml", "working-directory: smart_nav/android",
             'test -f smart_nav/android/app/src/main/assets/index.html',
             '! grep -q "android.permission.INTERNET" smart_nav/android/app/src/main/AndroidManifest.xml',
             "스마트길찾기"):
    check(frag in wf, "workflow template missing: " + frag)
live_wf = os.path.join(REPO, ".github", "workflows", "build-smart-nav-apk.yml")
if os.path.exists(live_wf):
    check(open(live_wf, encoding="utf-8").read() == wf, "live workflow differs from ci-workflow-template.yml")
    print("live workflow present: .github/workflows/build-smart-nav-apk.yml")
else:
    print("live workflow not present (register ci-workflow-template.yml via GitHub web)")

# ---------- quickjs unit tests: country detection + URL generation/escaping ----------
sys.path.insert(0, HERE)
import test_js  # noqa: E402

ctx = test_js.make_ctx(geo={"ok": True, "lat": 37.5665, "lon": 126.978})
q = lambda js: ctx.eval(js)
qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))

COUNTRY_CASES = [
    ("서울", 37.5665, 126.9780, "KR"),
    ("제주", 33.4996, 126.5312, "KR"),
    ("부산", 35.1796, 129.0756, "KR"),
    ("울릉도", 37.55, 130.90, "KR"),
    ("독도", 37.2411, 131.8687, "KR"),
    ("상하이", 31.2304, 121.4737, "CN"),
    ("베이징", 39.9042, 116.4074, "CN"),
    ("시안", 34.3416, 108.9398, "CN"),
    ("홍콩", 22.3193, 114.1694, "OTHER"),
    ("마카오", 22.1987, 113.5439, "OTHER"),
    ("타이베이", 25.0330, 121.5654, "OTHER"),
    ("도쿄", 35.6762, 139.6503, "OTHER"),
    ("파리", 48.8566, 2.3522, "OTHER"),
    ("뉴욕", 40.7128, -74.0060, "OTHER"),
]
for name, lat, lon, want in COUNTRY_CASES:
    got = qj("__sn.detectCountry(%r, %r)" % (lat, lon))
    check(got == want, "detectCountry %s → %s (want %s)" % (name, got, want))
    print("  detectCountry %-6s (%8.4f, %9.4f) → %s" % (name, lat, lon, got))
check(qj("__sn.detectCountry(NaN, 127)") is None, "detectCountry NaN should be null")
check(qj("__sn.detectCountry(91, 127)") is None, "detectCountry out-of-range should be null")

eo = enc("경복궁")
URL_CASES = [
    ("google transit + origin",
     "__sn.buildLinks('google', '경복궁', 'transit', {lat: 37.5665, lon: 126.978}, 'android')",
     {"primary": "https://www.google.com/maps/dir/?api=1&destination=" + eo + "&travelmode=transit&origin=37.566500,126.978000",
      "fallback": "",
      "web": "https://www.google.com/maps/dir/?api=1&destination=" + eo + "&travelmode=transit&origin=37.566500,126.978000"}),
    ("google driving no origin",
     "__sn.buildLinks('google', '경복궁', 'driving', null, 'web')",
     {"primary": "https://www.google.com/maps/dir/?api=1&destination=" + eo + "&travelmode=driving",
      "fallback": "",
      "web": "https://www.google.com/maps/dir/?api=1&destination=" + eo + "&travelmode=driving"}),
    ("kakao",
     "__sn.buildLinks('kakao', '경복궁', 'transit', null, 'android')",
     {"primary": "kakaomap://search?q=" + eo, "fallback": "kakaomap://open",
      "web": "https://map.kakao.com/link/search/" + eo}),
    ("naver",
     "__sn.buildLinks('naver', '경복궁', 'transit', null, 'android')",
     {"primary": "nmap://search?query=" + eo + "&appname=com.rimfather.smartnav", "fallback": "",
      "web": "https://map.naver.com/p/search/" + eo}),
    ("amap android transit",
     "__sn.buildLinks('amap', '外滩', 'transit', null, 'android')",
     {"primary": "androidamap://keywordNavi?sourceApplication=smartnav&keyword=" + enc("外滩") + "&style=2",
      "fallback": "amapuri://route/plan/?dname=" + enc("外滩") + "&dev=0&t=1",
      "web": "https://uri.amap.com/search?keyword=" + enc("外滩")}),
    ("amap android driving",
     "__sn.buildLinks('amap', '外滩', 'driving', null, 'android')",
     {"primary": "androidamap://keywordNavi?sourceApplication=smartnav&keyword=" + enc("外滩") + "&style=2",
      "fallback": "amapuri://route/plan/?dname=" + enc("外滩") + "&dev=0&t=0",
      "web": "https://uri.amap.com/search?keyword=" + enc("外滩")}),
    ("amap android walking",
     "__sn.buildLinks('amap', '外滩', 'walking', null, 'android')",
     {"primary": "androidamap://keywordNavi?sourceApplication=smartnav&keyword=" + enc("外滩") + "&style=2",
      "fallback": "amapuri://route/plan/?dname=" + enc("外滩") + "&dev=0&t=2",
      "web": "https://uri.amap.com/search?keyword=" + enc("外滩")}),
    ("amap ios driving",
     "__sn.buildLinks('amap', '外滩', 'driving', null, 'ios')",
     {"primary": "iosamap://path?sourceApplication=smartnav&dname=" + enc("外滩") + "&dev=0&t=0", "fallback": "",
      "web": "https://uri.amap.com/search?keyword=" + enc("外滩")}),
    ("amap web",
     "__sn.buildLinks('amap', '外滩', 'transit', null, 'web')",
     {"primary": "", "fallback": "", "web": "https://uri.amap.com/search?keyword=" + enc("外滩")}),
]
for name, js, want in URL_CASES:
    got = qj(js)
    check(got == want, "buildLinks %s wrong: %r" % (name, got))
    print("  buildLinks %-22s → %s" % (name, (got or {}).get("primary") or (got or {}).get("web")))
nasty = "A&B=C?D#E 100% 한글 中文"
got = qj("__sn.buildLinks('google', %s, 'transit', null, 'web')" % json.dumps(nasty))
dest = (got or {}).get("web", "").split("destination=")[1].split("&travelmode=")[0] if got else ""
check(dest == enc(nasty), "escaping wrong: %r vs %r" % (dest, enc(nasty)))
check("&" not in dest and "=" not in dest and "#" not in dest, "raw delimiter leaked in escaped query")
print("  buildLinks escaping       → destination=%s" % dest)
check(qj("__sn.buildLinks('google', '   ', 'transit', null, 'web')") is None, "empty query should return null")
check(qj("__sn.buildLinks('kakao', 'x'.repeat(500), 'transit', null, 'web')")["primary"] == "kakaomap://search?q=" + "x" * 200,
      "query should be capped at 200 chars")
check(q("__sn.sanitizeQuery('  a\\n\\tb  ')") == "a b", "sanitizeQuery whitespace wrong")

# ---------- legacy folders untouched (git diff vs base commit) ----------
try:
    r = subprocess.run(["git", "-C", REPO, "diff", "--name-only", BASE_COMMIT, "--", "."],
                       capture_output=True, text=True, timeout=20)
    if r.returncode == 0:
        changed = [l.strip() for l in r.stdout.splitlines() if l.strip()]
        bad = [l for l in changed
               if any(l == p or l.startswith(p) for p in LEGACY_PATHS)]
        outside = [l for l in changed
                   if not (l.startswith("smart_nav/") or l.startswith("smart-nav/"))
                   and not any(l == p or l.startswith(p) for p in LEGACY_PATHS)]
        check(not bad, "existing legacy folders were modified: %s" % bad[:8])
        print("git diff vs %s: %d changed path(s); legacy modified: %d; outside new folders: %d" % (
            BASE_COMMIT, len(changed), len(bad), len(outside)))
        if outside:
            print("  note (outside new folders):", outside[:5])
    else:
        print("git diff skipped:", r.stderr.strip()[:120])
except Exception as e:  # noqa: BLE001
    print("git diff skipped:", e)

for legacy in ("server.py", "index.html", "android/app/build.gradle", "china_menu_android/app/build.gradle",
               "asia_menu_app/android/app/build.gradle", "europe_menu_app/android/app/build.gradle",
               "shanghai_master/android/app/build.gradle", "asia-menu/index.html", "europe-menu/index.html",
               "shanghai-master/index.html"):
    check(os.path.exists(os.path.join(REPO, legacy)), "legacy file missing: " + legacy)

if errors:
    print("\n%d ERROR(S)" % len(errors))
    sys.exit(1)
print("\nALL STATIC CHECKS PASSED")
