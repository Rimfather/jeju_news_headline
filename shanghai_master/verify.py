#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static integrity + security checks for the 상하이마스터 bundle."""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
APP = HERE
WEB = os.path.join(APP, "web")
PAGES = os.path.join(REPO, "shanghai-master")
ANDROID = os.path.join(APP, "android")
ASSETS = os.path.join(ANDROID, "app", "src", "main", "assets")
AUDIO_AND = os.path.join(ASSETS, "audio")
INDEX = os.path.join(WEB, "index.html")
LANGS = ("ko", "en", "ja", "zh")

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
    if os.path.exists(p):
        check(open(p, encoding="utf-8").read() == html_web, "index.html differs: " + p)

m = re.search(r'<script id="app-data" type="application/json">(.*?)</script>', html_web, re.S)
check(bool(m), "app-data JSON not found")
data = json.loads(m.group(1))
check(data["meta"]["app"] == "상하이마스터" and data["meta"]["version"] == "1.3.0" and data["meta"]["versionCode"] == 4, "meta wrong")

# ---------- places ----------
places = data["places"]
place_cats = data["placeCats"]
food_cats = data["foodCats"]
cat_ids = [c["id"] for c in place_cats]
EXPECT_CATS = ["all", "hotpot", "skewer", "duck", "dimsum", "braised", "crayfish", "cafe", "sight"]
check(cat_ids == EXPECT_CATS, "place categories/order wrong: %s" % cat_ids)
check(len(places) == 116, "places != 116: %d" % len(places))
print("places: %d | categories: %s" % (len(places), cat_ids))
place_ids = set()
per_cat = {}
for c in place_cats:
    for l in LANGS:
        check(bool((c["label"].get(l) or "").strip()), "placeCat %s missing %s" % (c["id"], l))
for p in places:
    pid = p["id"]
    check(bool(re.match(r"^[a-z0-9_]{1,64}$", pid)), "bad place id %s" % pid)
    check(pid not in place_ids, "duplicate place id %s" % pid)
    place_ids.add(pid)
    check(p["cat"] in food_cats or p["cat"] == "sight", "place %s bad cat %s" % (pid, p["cat"]))
    check((p["cat"] in food_cats) == (p["cat"] != "sight"), "foodCats mismatch %s" % pid)
    per_cat[p["cat"]] = per_cat.get(p["cat"], 0) + 1
    for l in LANGS:
        for f in ("name", "desc", "tip"):
            check(bool((p[f].get(l) or "").strip()), "place %s %s missing %s" % (pid, f, l))
    check(bool(p["addr"].strip()), "place %s addr empty" % pid)
    check(("区" in p["addr"]) or ("路" in p["addr"]) or ("镇" in p["addr"]), "place %s addr not Chinese: %s" % (pid, p["addr"]))
    check(31.0 < p["lat"] < 31.4 and 120.9 < p["lon"] < 121.8, "place %s coord not Shanghai: %s,%s" % (pid, p["lat"], p["lon"]))
    # GCJ-02 sanity: GCJ is shifted (~+0.0045 lon at Shanghai's lat) from WGS84.
    # Known landmark GCJ north of 31.2 / east of 121.4; only range check + precision check here.
    check(abs(round(p["lat"], 5) - p["lat"]) < 1e-9 and abs(round(p["lon"], 5) - p["lon"]) < 1e-6, "place %s coord precision" % pid)
for c in EXPECT_CATS[1:]:
    want = 11 if c == "sight" else 15
    check(per_cat.get(c, 0) == want, "category %s has %d places (want %d)" % (c, per_cat.get(c, 0), want))
print("per-category:", per_cat)

# ---------- v1.3.0: 블로그 후기 링크 (음식·카페 105곳) ----------
from urllib.parse import quote_plus, unquote
WEB_HOSTS = ("blog.naver.com", "m.blog.naver.com", "m.search.naver.com", "search.naver.com", "uri.amap.com")
BLOG_DIRECT_HOSTS = ("blog.naver.com", "m.blog.naver.com")
direct_posts = 0
fallback_posts = 0
direct_hosts = {}
for p in places:
    if p["cat"] not in food_cats:
        continue
    burl = p.get("blogUrl") or ""
    check(isinstance(burl, str) and burl.startswith("https://"), "place %s blogUrl missing/not https" % p["id"])
    check(".." not in burl and "http://" not in burl, "place %s blogUrl unsafe: %s" % (p["id"], burl))
    host = burl.split("/")[2].lower() if burl.startswith("https://") else ""
    check(host in WEB_HOSTS or host.endswith(".tistory.com"), "place %s blog host not whitelisted: %s" % (p["id"], host))
    if p.get("blogDirect") is True:
        direct_posts += 1
        check(host in BLOG_DIRECT_HOSTS or host.endswith(".tistory.com"),
              "place %s direct blog must be naver/tistory: %s" % (p["id"], host))
        check(bool((p.get("blogTitle") or "").strip()), "place %s direct blogTitle empty" % p["id"])
        check(len(p.get("blogTitle") or "") >= 6, "place %s blogTitle too short" % p["id"])
        direct_hosts[host] = direct_hosts.get(host, 0) + 1
        # 실제 게시글 경로 (숫자 글번호 또는 tistory 글 경로) 확인
        if host.endswith("tistory.com"):
            check(bool(re.search(r"\.tistory\.com/(entry/)?[A-Za-z0-9%_-]+", burl)), "place %s tistory url odd" % p["id"])
        else:
            check(bool(re.search(r"/(?:[A-Za-z0-9_-]+/)?\d{6,}(?:[?#].*)?$", burl)), "place %s naver post url odd: %s" % (p["id"], burl))
    elif p.get("blogDirect") is False:
        fallback_posts += 1
        check(burl.startswith("https://m.search.naver.com/search.naver?where=blog&query="),
              "place %s fallback blogUrl wrong: %s" % (p["id"], burl))
        q = unquote(burl.split("query=", 1)[1]).replace("+", " ")
        check(q == "상하이 " + p["name"]["ko"], "place %s search query wrong: %s" % (p["id"], q))
        check((p.get("blogTitle") or "") == "", "place %s fallback blogTitle should be empty" % p["id"])
    else:
        check(False, "place %s blogDirect must be bool" % p["id"])
food_total = sum(1 for p in places if p["cat"] in food_cats)
check(food_total == 105, "food/cafe places != 105: %d" % food_total)
check(direct_posts + fallback_posts == food_total, "blog links != food places: %d + %d" % (direct_posts, fallback_posts))
check(direct_posts >= 35, "direct blog posts too few: %d (want >= 35)" % direct_posts)
check(direct_posts == 40, "direct blog posts expected 40, got %d" % direct_posts)
for p in places:
    if p["cat"] == "sight":
        check("blogUrl" not in p, "sight %s must not have blogUrl" % p["id"])
print("blog links: direct=%d fallback=%d hosts=%s" % (direct_posts, fallback_posts, direct_hosts))

# known Chinese names required by the brief
REQ_NAMES = ["朱光玉火锅馆", "很久以前羊肉串", "红盔甲", "沪小胖", "点都德", "星巴克臻选上海烘焙工坊",
             "豫园", "外滩", "天安千树", "兴业太古汇", "武康大楼", "新天地", "第一食品商店", "上海城市规划展示馆",
             "朱家角古镇", "上海迪士尼乐园", "南翔馒头店", "小杨生煎", "京云华烤鸭点心", "全聚德", "大董",
             "小大董", "左庭右院", "海底捞", "苏小柳点心", "多几谷", "老吉士", "兰心餐厅", "上海老饭店", "海金滋",
             "复茂小龙虾", "老麦咖啡馆", "Manner Coffee", "霸王茶姬", "% Arabica", "山东杂粮煎饼",
             # v1.1.0 신규 7개 카테고리 15곳씩
             "电台巷火锅", "哥老官重庆美蛙鱼头", "蜀大侠火锅", "大龙燚火锅", "湊湊火锅", "捞王锅物料理", "东来顺",
             "谭鸭血老火锅", "王富贵火锅", "左庭右院鲜牛肉火锅(环球港店)", "丰茂烤串", "耶里夏丽", "塔哈尔",
             "楼兰新疆主题餐厅", "二雷烧烤", "南门涮肉", "新疆帕米尔餐厅", "撸啊撸铁签小肉", "怡妮新疆风味",
             "全聚德烤鸭店(浦东店)", "大董(国金中心店)", "小大董(凯德晶萃店)", "羲和雅苑烤鸭坊", "鸭王(静安店)",
             "燕云楼", "汉舍中国菜馆", "老北京前门烤鸭", "大壶春", "佳家汤包", "富春小笼", "绿波廊", "王家沙点心店",
             "沈大成", "莱莱小笼", "鼎泰丰", "茂隆餐厅", "春餐厅", "兰亭餐厅", "瑞福园", "老正兴菜馆", "光明邨大酒家",
             "圆苑", "人和馆", "王宝和酒家", "德兴馆", "小绍兴", "聚红尚龙虾", "靓靓蒸虾", "段氏龙虾", "虾乐园",
             "乾隆美食", "蓝瓶咖啡", "铁手咖啡制造局", "皮爷咖啡", "M Stand", "Seesaw Coffee", "明谦咖啡",
             "% Arabica(外滩源店)"]
all_names = json.dumps(places, ensure_ascii=False)
for nm in REQ_NAMES:
    check(nm in all_names, "required place missing: " + nm)
# never any personal itinerary / schedule / exchange-rate / cart data
for bad in ("일정", "환율", "장바구니", "주문 메모", "즐겨찾기"):
    check(bad not in html_web, "forbidden feature word in index.html: " + bad)

# ---------- phrases ----------
phrases = data["phrases"]
phrase_cats = data["phraseCats"]
check(len(phrases) == 90, "phrases != 90: %d" % len(phrases))
ref_audio = set()
ph_ids = set()
for ph in phrases:
    pid = ph["id"]
    check(bool(re.match(r"^[a-z0-9_]{1,64}$", pid)), "bad phrase id " + pid)
    check(pid not in ph_ids, "dup phrase id " + pid)
    ph_ids.add(pid)
    ref_audio.add(pid)
    check(ph["cat"] in [c["id"] for c in phrase_cats], "phrase %s bad cat %s" % (pid, ph["cat"]))
    for k in ("zh", "pinyin", "ko", "en", "ja"):
        check(bool((ph.get(k) or "").strip()), "phrase %s missing %s" % (pid, k))
pcat_ids = [c["id"] for c in phrase_cats]
check(pcat_ids == ["rest", "shop", "hotel", "didi", "metro", "emg", "custom"],
      "phrase categories/order wrong: %s" % pcat_ids)
for cid, want in (("rest", 20), ("shop", 15), ("hotel", 15), ("didi", 15), ("metro", 15), ("emg", 10)):
    check(sum(1 for p in phrases if p["cat"] == cid) == want, "phrase category %s count != %d" % (cid, want))
pcat_ko = {c["id"]: c["label"]["ko"] for c in phrase_cats}
check(pcat_ko.get("didi") == "디디택시" and pcat_ko.get("metro") == "지하철" and pcat_ko.get("custom") == "내 문장",
      "phrase category Korean labels wrong: %s" % pcat_ko)
print("phrases: %d | phrase cats: %s" % (len(phrases), pcat_ids))

# ---------- menu pack (copied CN from asia_menu_app) ----------
pack = data["menu"]
words, menus = pack["words"], pack["menus"]
print("menu pack: words=%d menus=%d wordCats=%d menuCats=%d" % (len(words), len(menus), len(pack["categories"]), len(pack["menuCats"])))
check(len(words) == 54, "CN words != 54")
check(len(menus) == 45, "CN menus != 45")
check(len(pack["categories"]) == 5 and len(pack["menuCats"]) == 8, "CN pack categories wrong")
menu_ids = set()
for kind, arr in (("word", words), ("menu", menus)):
    for it in arr:
        iid = it["id"]
        check(bool(re.match(r"^[a-z0-9_]{1,64}$", iid)), "bad menu id " + iid)
        check(iid not in menu_ids, "dup menu id " + iid)
        menu_ids.add(iid)
        ref_audio.add(iid)
        for k in ("hanzi", "pinyin", "hangul", "ko", "en", "ja", "zh"):
            check(bool((it.get(k) or "").strip()), "%s %s missing %s" % (kind, iid, k))
        if kind == "word":
            check(len(it.get("examples", [])) == 2, "word %s examples != 2" % iid)
            for ex in it["examples"]:
                ex_id = ex.get("audio")
                check(bool(ex_id) and bool(re.match(r"^[a-z0-9_]{1,64}$", ex_id)), "word %s example audio id bad" % iid)
                if ex_id:
                    ref_audio.add(ex_id)
        else:
            joined = "".join(tk["h"] for tk in it["tokens"])
            check(re.sub(r"\s+", "", joined) == re.sub(r"\s+", "", it["hanzi"]), "menu %s token concat mismatch" % iid)
# must match the source CN pack exactly (reused, not regenerated)
src_html = open(os.path.join(REPO, "asia_menu_app", "web", "index.html"), encoding="utf-8").read()
src_json = json.loads(re.search(r'<script id="app-data" type="application/json">(.*?)</script>', src_html, re.S).group(1))["CN"]
check(pack == src_json, "menu pack differs from asia_menu_app CN pack (must be reused as-is)")

# ---------- audio (3 folders equal, 1:1 with ids, ffprobe) ----------
ref_dirs = (os.path.join(WEB, "audio"), os.path.join(PAGES, "audio"), AUDIO_AND)
ids_ref = set()
for d in ref_dirs:
    files = audio_files(d)
    ids = {f[:-4] for f in files}
    other = [f for f in os.listdir(d) if not f.endswith(".mp4")]
    check(not other, "non-mp4 in %s: %s" % (d, other[:5]))
    check(ids == ref_audio, "%s audio mismatch missing=%s extra=%s" %
          (d, sorted(ref_audio - ids)[:5], sorted(ids - ref_audio)[:5]))
    ids_ref.add(len(files))
print("referenced audio ids: %d | files per dir: %s" % (len(ref_audio), sorted(ids_ref)))
check(len(ref_audio) == 241, "expected 241 referenced audio ids, got %d" % len(ref_audio))
check(len(audio_files(AUDIO_AND)) == 241, "expected 241 audio files, got %d" % len(audio_files(AUDIO_AND)))
OLD_PHRASE_IDS = ["ph_rest_two", "ph_rest_menu", "ph_rest_spicy", "ph_rest_mild", "ph_rest_cilantro",
                  "ph_pay_bill", "ph_pay_card", "ph_pay_alipay", "ph_pay_wechat", "ph_pay_receipt",
                  "ph_shop_price", "ph_shop_cheaper", "ph_shop_tryon", "ph_shop_size", "ph_shop_return",
                  "ph_shop_color", "ph_shop_taxfree",
                  "ph_hotel_checkin", "ph_hotel_booking", "ph_hotel_luggage", "ph_hotel_hotwater",
                  "ph_hotel_wifi", "ph_hotel_breakfast", "ph_hotel_latecheckout", "ph_hotel_checkout",
                  "ph_trans_addr", "ph_trans_nanjing", "ph_trans_airport", "ph_hotel_taxi", "ph_didi_here",
                  "ph_didi_wait", "ph_didi_plate", "ph_trans_stop",
                  "ph_metro_station", "ph_trans_ticket", "ph_metro_recharge", "ph_metro_line",
                  "ph_metro_exchange", "ph_metro_exit", "ph_metro_last",
                  "ph_emg_help", "ph_emg_sick", "ph_emg_ambulance", "ph_emg_hospital", "ph_emg_passport"]
check(set(OLD_PHRASE_IDS) <= ph_ids, "old v1.1.0 phrase ids missing: %s" % sorted(set(OLD_PHRASE_IDS) - ph_ids)[:5])
check(len(OLD_PHRASE_IDS) == 45, "old phrase id list wrong")
# phrase audio must be the freshly generated AAC mp4 (90); CN audio reused from asia pack (151)
ph_ids_audio = {f[:-4] for f in audio_files(os.path.join(WEB, "audio")) if f.startswith("ph_")}
check(ph_ids_audio == ph_ids, "phrase audio files mismatch")
check(len(ph_ids_audio) == 90, "phrase audio files != 90: %d" % len(ph_ids_audio))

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
check(man.get("name") == "상하이마스터", "manifest name wrong")
check(man.get("short_name") == "상하이마스터", "manifest short_name wrong")
check(man.get("display") == "standalone", "manifest display not standalone")
icon_sizes = {i["sizes"] for i in man.get("icons", [])}
check("192x192" in icon_sizes and "512x512" in icon_sizes, "manifest icons missing 192/512")
for out_dir in (WEB, PAGES):
    for a in ("index.html", "manifest.webmanifest", "sw.js", "icon-192.png", "icon-512.png",
              "icon-maskable-512.png", "apple-touch-icon.png"):
        check(os.path.exists(os.path.join(out_dir, a)), "missing %s/%s" % (out_dir, a))
    sw = open(os.path.join(out_dir, "sw.js"), encoding="utf-8").read()
    check("./index.html" in sw and "./audio/ph_rest_two.mp4" in sw and "./audio/m_kungpao.mp4" in sw
          and "./audio/q_chao.mp4" in sw and "./audio/ex_cn_q_ban_2.mp4" in sw,
          "sw.js precache list incomplete: " + out_dir)
    check("shanghai-master-v1.3.0-" in sw, "sw.js cache name wrong: " + out_dir)
    check(sw.count("./audio/") == 241, "sw.js audio precache count != 241: " + out_dir)
for tag in ("apple-mobile-web-app-capable", "apple-touch-icon", "theme-color", "manifest"):
    check(tag in html_web, "PWA meta missing: " + tag)
for title in ("상하이마스터", "Shanghai Master", "上海マスター", "上海大师"):
    check(title in html_web, "4-language title missing in index.html: " + title)
check("tab: { places: '장소', menu: '메뉴학습', phrases: '질문하기', apps: '앱' }" in html_web, "ko tab label 질문하기 missing")
check("tab: { places: 'Places', menu: 'Learn Menu', phrases: 'Ask', apps: 'Apps' }" in html_web, "en tab label Ask missing")
check("tab: { places: 'スポット', menu: 'メニュー学習', phrases: '質問する', apps: 'アプリ' }" in html_web, "ja tab label 質問する missing")
check("tab: { places: '地点', menu: '菜单学习', phrases: '提问', apps: '应用' }" in html_web, "zh tab label 提问 missing")
check("회화" not in html_web, "old label 회화 still in index.html")
check("phrasesTitle" in html_web and "view-title" in html_web, "질문하기 screen title missing")
for old_term in ("대중점평", "대중점덕", "따종디엔핑"):
    check(old_term not in html_web, "old dianping label remains: " + old_term)
check("dianping: '디엔핑'" in html_web, "디엔핑 label missing")
check("dianping://" in html_web, "dianping deep link must stay")
check("dianping://home" in html_web, "dianping quick-launch URL dianping://home missing")
check("dianping://searchshoplist?keyword=" in html_web, "dianping search deep link missing")
check("data-phrase-section" in html_web and "phraseSectionTitle" in html_web, "phrase section grouping missing")
# ---------- v1.3.0 UI features ----------
for frag in ("📋 ", "주소 복사", "data-action=\"copy-addr\"", "actionCopyAddress", "buildAddrText",
             "📝 ", "블로그 후기", "직접 후기 열기", "data-action=\"blog\"", "actionBlog",
             "한국인 TOP 15", "한국인 추천 11", "titleFood", "titleSight", "catTitleHtml", "place-section"):
    check(frag in html_web, "v1.3.0 UI fragment missing in index.html: " + frag)
for lbl in ("주소를 복사했어요! 고덕지도에 붙여넣으세요", "Address copied! Paste it into Amap.",
            "住所をコピーしました！高徳地図に貼り付けてください。", "已复制地址！请粘贴到高德地图。"):
    check(lbl in html_web, "addrCopied toast missing: " + lbl)
for lbl in ("한국인 TOP 15", "Korean Top 15", "韓国人TOP 15", "韩国人TOP 15",
            "한국인 추천 11", "Korean Picks 11", "韓国人おすすめ 11", "韩国人推荐 11"):
    check(lbl in html_web, "category title missing: " + lbl)
for lbl in ("블로그 후기", "Blog reviews", "ブログ口コミ", "博客评价",
            "직접 후기 열기", "Open review post", "口コミ記事を開く", "打开原帖",
            "주소 복사", "Copy address", "住所コピー", "复制地址"):
    check(lbl in html_web, "places label missing: " + lbl)
for frag in ("isAllowedWebUrl", "openWebExternal", "WEB_HOST_WHITELIST", "openExternal"):
    check(frag in html_web, "web external link guard missing: " + frag)
for stale in ("유럽", "Europe Menu", "asia-menu", "amh_", "emh_", "europe_menu", "AsiaMenu", "유럽메뉴"):
    check(stale not in html_web, "stale leftover in index.html: " + stale)
from PIL import Image
im192 = Image.open(os.path.join(WEB, "icon-192.png")); check(im192.size == (192, 192), "icon-192 size wrong")
im512 = Image.open(os.path.join(WEB, "icon-512.png")); check(im512.size == (512, 512), "icon-512 size wrong")

# ---------- security static checks ----------
mf = open(os.path.join(ANDROID, "app", "src", "main", "AndroidManifest.xml"), encoding="utf-8").read()
check("android.permission.INTERNET" not in mf, "INTERNET permission present!")
perms = re.findall(r'<uses-permission\s+android:name="([^"]+)"', mf)
check(sorted(perms) == ["android.permission.ACCESS_COARSE_LOCATION", "android.permission.ACCESS_FINE_LOCATION"],
      "declared permissions should be only FINE+COARSE location: %s" % perms)
for pkg in ("com.autonavi.minimap", "com.sdu.didi.psnger", "com.didiglobal.passenger",
            "com.eg.android.AlipayGphone", "hk.alipay.wallet", "com.tencent.mm", "com.dianping.v1"):
    check('<package android:name="%s" />' % pkg in mf, "queries missing package " + pkg)
check(mf.count("<package ") == 7, "queries package count should be 7")
for sc in ("dianping", "alipays", "alipay", "weixin", "diditaxi", "androidamap", "amapuri", "iosamap"):
    check('<data android:scheme="%s" />' % sc in mf, "queries intent scheme missing: " + sc)
check('<data android:scheme="https" />' in mf, "queries https scheme intent missing")
check(mf.count("<intent>") == 9, "queries intent count should be 9")
check(mf.count('android.intent.action.VIEW') >= 9 and mf.count('android.intent.category.BROWSABLE') >= 9,
      "queries intent action/category missing")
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

java = open(os.path.join(ANDROID, "app", "src", "main", "java", "com", "rimfather", "shanghaimaster", "MainActivity.java"), encoding="utf-8").read()
check("package com.rimfather.shanghaimaster;" in java, "java package wrong")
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
for scheme in ("androidamap", "amapuri", "iosamap", "diditaxi", "alipays", "alipay", "weixin", "dianping"):
    check('"%s"' % scheme in java, "scheme whitelist missing in java: " + scheme)
check("openDeepLink" in java and "copyText" in java and "getLocation" in java, "AppBridge methods missing")
check("ActivityNotFoundException" in java, "ActivityNotFoundException handling missing in java")
check("getLaunchIntentForPackage" in java, "getLaunchIntentForPackage package fallback missing in java")
check("tryOpenPackage" in java and "tryOpenUri" in java and "fallbackUris" in java,
      "deep-link multi-fallback helpers missing in java")
check("resolveActivity" not in java, "java should try startActivity directly, not rely on resolveActivity")
for pkg in ("com.dianping.v1", "com.autonavi.minimap", "com.sdu.didi.psnger", "com.didiglobal.passenger",
            "com.eg.android.AlipayGphone", "hk.alipay.wallet", "com.tencent.mm"):
    check('"%s"' % pkg in java, "java package candidate missing: " + pkg)
check('"dianping://home"' in java and "searchshoplist" not in java, "java dianping fallback URI check wrong")
check("dianping://" in html_web and "searchshoplist?keyword=" in html_web, "dianping search must be built in JS")
check("requestPermissions" in java and "ACCESS_FINE_LOCATION" in java and "ACCESS_COARSE_LOCATION" in java,
      "runtime location permission flow missing in java")
check("addJavascriptInterface(new AudioBridge(), \"AndroidAudio\")" in java, "AndroidAudio bridge missing")
check("addJavascriptInterface(new AppBridge(), \"AndroidBridge\")" in java, "AndroidBridge bridge missing")
check("removeJavascriptInterface(\"AndroidAudio\")" in java and "removeJavascriptInterface(\"AndroidBridge\")" in java,
      "bridge removal on destroy missing")
check("onDeepLinkResult" in java and "onDeviceLocation" in java, "JS callbacks missing in java")
# ---------- v1.3.0: https 외부 링크 → 시스템 브라우저(화이트리스트 호스트만) ----------
check("ALLOWED_WEB_HOSTS" in java and "isAllowedExternalUrl" in java and "tryOpenExternal" in java,
      "external web link whitelist helpers missing in java")
check("handleUrlLoading" in java and "openExternal" in java, "external web link JS bridge missing in java")
for host in ("blog.naver.com", "m.blog.naver.com", "m.search.naver.com", "search.naver.com", "uri.amap.com"):
    check('"%s"' % host in java, "java web host whitelist missing: " + host)
check(".tistory.com" in java, "java tistory wildcard host missing")
check("Intent.ACTION_VIEW" in java and "Intent.CATEGORY_BROWSABLE" in java and "FLAG_ACTIVITY_NEW_TASK" in java,
      "system browser ACTION_VIEW+BROWSABLE intent missing in java")
check('"https".equalsIgnoreCase(uri.getScheme())' in java, "https-only check missing in java")
check("uri.getUserInfo() != null" in java, "userinfo rejection missing in java")
check("openExternal" in java and "copyText" in java and "getLocation" in java, "AppBridge methods incomplete")

check(re.search(r"<script[^>]+src=", html_web) is None, "external script tag in index.html")
check(re.search(r"<link[^>]+href=[\"']https?://", html_web) is None, "external link element in index.html")
urls = re.findall(r"https?://[A-Za-z0-9./_%?&=+,:;~()\-]+", html_web)
def _url_allowed(u):
    if not u.startswith("https://"):
        return False
    host = u.split("/")[2].lower()
    return host in WEB_HOSTS or host.endswith(".tistory.com")
bad_urls = [u for u in urls if not _url_allowed(u)]
check(not bad_urls, "unexpected external URL literal in index.html: %s" % sorted(set(bad_urls))[:5])
allowed_literals = [u for u in urls if _url_allowed(u)]
check(any(u.startswith("https://m.search.naver.com/search.naver?where=blog&query=") for u in allowed_literals),
      "naver blog search fallback URL literal missing in index.html")
check(any(u.startswith("https://m.blog.naver.com/") or u.startswith("https://blog.naver.com/") for u in allowed_literals),
      "direct naver blog URL literal missing in index.html")
check(sum(1 for u in urls if "m.blog.naver.com/" in u and re.search(r"m\.blog\.naver\.com/[A-Za-z0-9_-]+/\d{6,}", u)) >= 35,
      "direct blog post URL literals < 35 in index.html")
check("http://" not in html_web, "plain http URL in index.html")
for frag in ("androidamap://viewMap?sourceApplication=ShanghaiMaster&poiname=",
             "amapuri://route/plan/?sourceApplication=ShanghaiMaster&dlat=",
             "iosamap://viewMap?sourceApplication=ShanghaiMaster&poiname=",
             "iosamap://path?sourceApplication=ShanghaiMaster&dlat=",
             "https://uri.amap.com/marker?position=", "&coordinate=gaode&callnative=1",
             "diditaxi://", "alipays://", "weixin://", "dianping://",
             "androidamap://rootmap", "iosamap://rootmap"):
    check(frag in html_web, "deep-link fragment missing in index.html: " + frag)
check("SAFE_ID = /^[a-z0-9_]{1,64}$/" in html_web, "JS SAFE_ID regex missing")
check("SCHEME_WHITELIST" in html_web and "isAllowedDeepLink" in html_web, "JS scheme whitelist missing")
check("wgs2gcj" in html_web and "haversine" in html_web, "JS geo conversion missing")

bg = open(os.path.join(ANDROID, "app", "build.gradle"), encoding="utf-8").read()
check("minifyEnabled true" in bg, "release minifyEnabled true missing")
check("shrinkResources true" in bg, "release shrinkResources true missing")
check("proguard-rules.pro" in bg, "proguardFiles missing")
check('applicationId "com.rimfather.shanghaimaster"' in bg and "namespace 'com.rimfather.shanghaimaster'" in bg, "applicationId/namespace wrong")
check("versionCode 4" in bg and 'versionName "1.3.0"' in bg, "version wrong")
check("minSdk 24" in bg and "compileSdk 34" in bg and "targetSdk 34" in bg, "sdk versions wrong")
pg = open(os.path.join(ANDROID, "app", "proguard-rules.pro"), encoding="utf-8").read()
check("JavascriptInterface" in pg and "AudioBridge" in pg and "AppBridge" in pg, "proguard bridge keep rules missing")
check("shanghaimaster" in pg, "proguard package path wrong")
strings = open(os.path.join(ANDROID, "app", "src", "main", "res", "values", "strings.xml"), encoding="utf-8").read()
check("상하이마스터" in strings, "app_name wrong")

# docs + workflow + scripts
for d in ("PRIVACY_POLICY.md", "SECURITY.md", "build-shanghai-master-apk.yml"):
    p = os.path.join(APP, "docs", d)
    check(os.path.exists(p), "missing docs/" + d)
wf = open(os.path.join(APP, "docs", "build-shanghai-master-apk.yml"), encoding="utf-8").read()
check("workflow_dispatch:" in wf and 'test "$n" -ge 181' in wf, "workflow yml checks missing")
live_wf = os.path.join(REPO, ".github", "workflows", "build-shanghai-master-apk.yml")
check(os.path.exists(live_wf), "live workflow build-shanghai-master-apk.yml missing")
if os.path.exists(live_wf):
    check(open(live_wf, encoding="utf-8").read() == wf, "docs workflow copy differs from .github/workflows")
for s in ("verify.py", "test_js.py"):
    check(os.path.exists(os.path.join(APP, s)), "missing shanghai_master/" + s)

# untouched legacy files
for legacy in ("server.py", "index.html", "android/app/build.gradle", "china_menu_android/app/build.gradle",
               "asia_menu_app/android/app/build.gradle", "europe_menu_app/android/app/build.gradle",
               "asia-menu/index.html", "europe-menu/index.html"):
    check(os.path.exists(os.path.join(REPO, legacy)), "legacy file missing: " + legacy)

if errors:
    print("\n%d ERROR(S)" % len(errors))
    sys.exit(1)
print("\nALL STATIC CHECKS PASSED")
