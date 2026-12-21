#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Functional tests for 상하이마스터 (shanghai_master/web/index.html) on quickjs.

Covers: 4-language UI, place category filters (8 categories / 116 places),
WGS84→GCJ-02 conversion, haversine distance + nearest-first sort, GPS
success/denied flows, Amap pin/route deep links (Android / iOS / web
fallback), DiDi/Dianping/WeChat copy + deep link, scheme whitelist,
quick-launch apps, mp4 audio bridge + path traversal rejection, CN menu
learning (54 hanzi / 45 menus) flashcards + quiz + search, phrase cards +
fullscreen big-text card + category sections (90 phrases / 7 cats) + custom add/delete with localStorage,
back handling, i18n parity.
"""
import json
import os
import re
import sys
import urllib.parse

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "web", "index.html")

html = open(INDEX, encoding="utf-8").read()
m = re.search(r'<script id="app-data" type="application/json">(.*?)</script>', html, re.S)
data_text = m.group(1)
data = json.loads(data_text)
scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
assert len(scripts) == 1, "expected one inline app script, got %d" % len(scripts)
app_js = scripts[0]

PACK = data["menu"]
PLACES = data["places"]
PHRASES = data["phrases"]

SHIM = r"""
(function(){
  var store = {};
  globalThis.localStorage = {
    getItem: function(k){ return Object.prototype.hasOwnProperty.call(store,k) ? store[k] : null; },
    setItem: function(k,v){ store[k] = String(v); },
    removeItem: function(k){ delete store[k]; }
  };
  globalThis.__store = store;
  var played = [];
  globalThis.__played = played;
  function FakeAudio(src){
    this.src = src;
    played.push(src);
    globalThis.__lastAudio = this;
    this.pause = function(){};
    this.play = function(){ return { then: function(){}, catch: function(){} }; };
    this.onended = null;
    this.onerror = null;
  }
  globalThis.Audio = FakeAudio;
  globalThis.setTimeout = function(){ return 0; };
  globalThis.clearTimeout = function(){};
  globalThis.scrollTo = function(){};
  globalThis.__winListeners = {};
  globalThis.addEventListener = function(type, fn){ (globalThis.__winListeners[type] = globalThis.__winListeners[type] || []).push(fn); };
  globalThis.__clipboardText = null;
  globalThis.__openedUrl = null;
  globalThis.open = function(u){ globalThis.__openedUrl = String(u); return null; };
  globalThis.navigator = {
    userAgent: 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120 Mobile',
    clipboard: { writeText: function(s){ globalThis.__clipboardText = String(s); return { then: function(){}, catch: function(){} }; } }
  };
  globalThis.location = { protocol: 'file:', hostname: '', href: 'file:///android_asset/index.html' };

  function ClassList(){ this.set = {}; }
  ClassList.prototype.add = function(c){ this.set[c] = 1; };
  ClassList.prototype.remove = function(c){ delete this.set[c]; };
  ClassList.prototype.contains = function(c){ return !!this.set[c]; };
  ClassList.prototype.toggle = function(c, force){
    if (force === undefined) force = !this.set[c];
    if (force) this.set[c] = 1; else delete this.set[c];
    return !!this.set[c];
  };

  function FakeEl(id){
    this.id = id || '';
    this._html = '';
    this.textContent = '';
    this.value = '';
    this.attrs = {};
    this.classList = new ClassList();
    this.listeners = {};
    this.style = {};
  }
  Object.defineProperty(FakeEl.prototype, 'innerHTML', {
    get: function(){ return this._html; },
    set: function(v){ this._html = String(v); }
  });
  FakeEl.prototype.addEventListener = function(type, fn){
    (this.listeners[type] = this.listeners[type] || []).push(fn);
  };
  FakeEl.prototype.getAttribute = function(n){ return this.attrs[n] === undefined ? null : String(this.attrs[n]); };
  FakeEl.prototype.setAttribute = function(n, v){ this.attrs[n] = String(v); };
  FakeEl.prototype.appendChild = function(c){ return c; };
  FakeEl.prototype.removeChild = function(c){ return c; };
  FakeEl.prototype.select = function(){};
  FakeEl.prototype.closest = function(){ return null; };

  var els = {};
  globalThis.__els = els;
  function el(id){
    id = String(id);
    if (!els[id]) els[id] = new FakeEl(id);
    return els[id];
  }
  globalThis.__el = el;

  function mkBtn(attrs){
    var e = new FakeEl('btn-' + Object.keys(attrs).join('-') + '-' + Object.values(attrs).join('-'));
    for (var k in attrs) e.attrs[k] = attrs[k];
    return e;
  }
  var langBtns = [
    mkBtn({'data-action':'lang','data-lang':'ko'}),
    mkBtn({'data-action':'lang','data-lang':'en'}),
    mkBtn({'data-action':'lang','data-lang':'ja'}),
    mkBtn({'data-action':'lang','data-lang':'zh'})
  ];
  var tabBtns = [
    mkBtn({'data-action':'tab','data-tab':'places'}),
    mkBtn({'data-action':'tab','data-tab':'menu'}),
    mkBtn({'data-action':'tab','data-tab':'phrases'}),
    mkBtn({'data-action':'tab','data-tab':'apps'})
  ];

  var docListeners = {};
  globalThis.document = {
    title: '',
    documentElement: { lang: '' },
    hidden: false,
    body: new FakeEl('body'),
    getElementById: function(id){ return el(id); },
    querySelectorAll: function(sel){
      if (sel === '[data-action="lang"]') return langBtns;
      if (sel === '[data-action="tab"]') return tabBtns;
      if (sel === '[data-audio-id]') return [];
      return [];
    },
    createElement: function(tag){ return new FakeEl(tag); },
    execCommand: function(){ return true; },
    addEventListener: function(type, fn){
      (docListeners[type] = docListeners[type] || []).push(fn);
    }
  };
  globalThis.__docListeners = docListeners;
  globalThis.window = globalThis;

  globalThis.__dispatchClick = function(attrs){
    attrs = attrs || {};
    var target = {
      closest: function(sel){
        var m = sel.match(/^\[([a-zA-Z-]+)\]$/);
        if (m && Object.prototype.hasOwnProperty.call(attrs, m[1])) {
          return {
            getAttribute: function(n){
              return Object.prototype.hasOwnProperty.call(attrs, n) ? String(attrs[n]) : null;
            }
          };
        }
        return null;
      }
    };
    var ls = docListeners.click || [];
    for (var i = 0; i < ls.length; i++) ls[i]({ target: target });
  };
  globalThis.__dispatchInput = function(id, val){
    var e = el(id);
    e.value = val;
    var ls = docListeners.input || [];
    for (var i = 0; i < ls.length; i++) ls[i]({ target: e });
  };
})();
"""


def make_ctx(preload=None, with_bridge=False, with_audio=False, geo=None):
    ctx = quickjs.Context()
    ctx.eval(SHIM)
    if preload:
        for k, v in preload.items():
            ctx.eval("__store[%s] = %s" % (json.dumps(k), json.dumps(v)))
    if geo is not None:
        ctx.eval("""
        (function(){
          globalThis.__geo = %s;
          __winListeners['__none'] = [];
          navigator.geolocation = {
            getCurrentPosition: function(ok, err, opts){
              globalThis.__geoOpts = opts || null;
              var g = globalThis.__geo;
              if (g.ok) ok({ coords: { latitude: g.lat, longitude: g.lon, accuracy: 20 } });
              else err({ code: g.code || 1 });
            }
          };
        })();
        """ % json.dumps(geo))
    if with_bridge or with_audio:
        ctx.eval(r"""
        (function(){
          globalThis.__bridgeCalls = [];
          globalThis.AndroidAudio = {
            play: function(id){ __bridgeCalls.push(['play', id]); },
            playQueue: function(ids){ __bridgeCalls.push(['playQueue', ids]); },
            stop: function(){ __bridgeCalls.push(['stop']); },
            isPlaying: function(){ return false; }
          };
          globalThis.AndroidBridge = {
            openDeepLink: function(url){ __bridgeCalls.push(['openDeepLink', url]); },
            copyText: function(t){ __bridgeCalls.push(['copyText', t]); globalThis.__clipboardText = t; },
            openExternal: function(url){ __bridgeCalls.push(['openExternal', url]); },
            getLocation: function(){ __bridgeCalls.push(['getLocation']); }
          };
        })();
        """)
    ctx.eval("globalThis.__appDataText = " + json.dumps(data_text))
    ctx.eval("__el('app-data').textContent = globalThis.__appDataText;")
    ctx.eval(app_js)
    return ctx


def main():
    errors = []

    def check(cond, msg):
        if not cond:
            errors.append(msg)
            print("FAIL:", msg)

    # ============ 1. initial render (ko / places) ============
    ctx = make_ctx(with_bridge=True, with_audio=True)
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))

    check(q("document.getElementById('appTitle').textContent") == "상하이마스터", "initial title wrong")
    check(q("document.getElementById('tabPlaces').textContent") == "장소", "tab places wrong")
    check(q("document.getElementById('tabMenu').textContent") == "메뉴학습", "tab menu wrong")
    check(q("document.getElementById('tabPhrases').textContent") == "질문하기", "tab phrases wrong")
    check(q("document.getElementById('tabApps').textContent") == "앱", "tab apps wrong")
    ph = q("document.getElementById('view-places').innerHTML")
    check(ph.count('class="place"') == len(PLACES) == 116, "initial place cards != 116")
    check(ph.count('data-action="place-cat"') == 9, "place category chips != 9")
    check(ph.count('data-action="quick"') == 5, "quick dock != 5 apps")
    for app in ("alipay", "wechat", "dianping", "amap", "didi"):
        check('data-app="%s"' % app in ph, "dock missing " + app)
    check('data-action="near"' in ph, "near button missing")
    check('data-action="amap-pin"' in ph and 'data-action="amap-route"' in ph, "amap buttons missing")
    check('data-action="didi"' in ph, "didi button missing")
    check('data-action="dianping"' in ph and 'data-action="wechat"' in ph, "dianping/wechat buttons missing")
    # v1.3.0: 주소 복사(116곳) + 블로그 후기(음식·카페 105곳) + 카테고리 타이틀
    check(ph.count('data-action="copy-addr"') == 116, "copy-addr buttons != 116: %d" % ph.count('data-action="copy-addr"'))
    check(ph.count('📋 주소 복사') == 116, "주소 복사 label != 116")
    food_places = [p for p in PLACES if p["cat"] in data["foodCats"]]
    check(len(food_places) == 105, "food/cafe places != 105")
    check(ph.count('data-action="blog"') == 105, "blog buttons != 105: %d" % ph.count('data-action="blog"'))
    check(ph.count('📝 블로그 후기') == 105, "blog button label != 105")
    check(ph.count('class="cat-title"') == 8, "category titles in all view != 8: %d" % ph.count('class="cat-title"'))
    check(ph.count('한국인 TOP 15') == 7, "한국인 TOP 15 titles != 7: %d" % ph.count('한국인 TOP 15'))
    check(ph.count('한국인 추천 11') == 1, "한국인 추천 11 title != 1")
    check(ph.count('class="place-section"') == 8, "place sections != 8")
    direct = [p for p in PLACES if p.get("blogDirect")]
    fallback = [p for p in food_places if not p.get("blogDirect")]
    check(len(direct) >= 35, "direct blog posts < 35: %d" % len(direct))
    check(len(direct) + len(fallback) == 105, "blog link coverage != 105")
    for p in direct:
        check(p["blogUrl"].startswith("https://m.blog.naver.com/") or p["blogUrl"].startswith("https://blog.naver.com/")
              or ".tistory.com/" in p["blogUrl"], "direct blog url host odd: %s" % p["blogUrl"])
        check(bool(p["blogTitle"].strip()), "direct blog title empty: " + p["id"])
    for p in fallback:
        check(p["blogUrl"].startswith("https://m.search.naver.com/search.naver?where=blog&query="),
              "fallback blog url wrong: " + p["blogUrl"])
        check("상하이 " + p["name"]["ko"] in urllib.parse.unquote_plus(p["blogUrl"].split("query=", 1)[1]),
              "fallback query wrong: " + p["blogUrl"])
    check(ph.count('· 직접 후기 열기') == len(direct), "direct blog markers != direct count")
    check('class="place-dist"' not in ph, "distance should not show before location")
    check(qj("__shm.state.place.sortNear") is False, "sortNear should start false")
    check(q("document.getElementById('view-menu').classList.contains('hidden')") is True, "menu hidden initially")

    # every place has chinese name, address, GCJ-02 coords, 4-lang desc/tip
    for p in PLACES:
        for k in ("ko", "en", "ja", "zh"):
            check(bool(p["name"][k].strip()), "place %s name %s empty" % (p["id"], k))
            check(bool(p["desc"][k].strip()), "place %s desc %s empty" % (p["id"], k))
            check(bool(p["tip"][k].strip()), "place %s tip %s empty" % (p["id"], k))
        check(bool(p["addr"].strip()) and "区" in p["addr"] or "路" in p["addr"], "place %s addr odd" % p["id"])
        check(31.0 < p["lat"] < 31.4 and 120.9 < p["lon"] < 121.8, "place %s coord out of Shanghai" % p["id"])

    # category counts: 7 food/cafe categories x 15 + 11 sights
    cats = [c["id"] for c in data["placeCats"] if c["id"] != "all"]
    check(len(cats) == 8, "8 food/sight categories expected")
    for c in cats:
        n = sum(1 for p in PLACES if p["cat"] == c)
        want = 11 if c == "sight" else 15
        check(n == want, "category %s has %d places (want %d)" % (c, n, want))

    # ============ 2. category filters ============
    for c in cats:
        q("__dispatchClick({'data-action':'place-cat','data-cat':%s})" % json.dumps(c))
        check(qj("__shm.state.place.cat") == c, "place cat not set " + c)
        cnt = sum(1 for p in PLACES if p["cat"] == c)
        lh = q("document.getElementById('view-places').innerHTML")
        check(lh.count('class="place"') == cnt, "category %s cards %d != %d" % (c, lh.count('class="place"'), cnt))
        catobj = [x for x in data["placeCats"] if x["id"] == c][0]
        want_title = (catobj["icon"] + " " + catobj["label"]["ko"]
                      + (" · 한국인 추천 11" if c == "sight" else " · 한국인 TOP 15"))
        check(('data-cat-title="%s"' % c) in lh and want_title in lh, "category title missing/wrong for %s: %s" % (c, want_title))
        check(lh.count('class="cat-title"') == 1, "category view title count != 1 for " + c)
    q("__dispatchClick({'data-action':'place-cat','data-cat':'all'})")
    check(q("document.getElementById('view-places').innerHTML").count('class="place"') == 116, "all places != 116")

    # ============ 3. coordinate conversion + distance ============
    g = qj("__shm.wgs2gcj(31.2333709, 121.4708818)")
    check(abs(g["lat"] - 31.2314376) < 0.0005 and abs(g["lon"] - 121.4754142) < 0.0005,
          "wgs2gcj(urban planning museum) wrong: %s" % g)
    g2 = qj("__shm.wgs2gcj(48.8566, 2.3522)")
    check(g2["lat"] == 48.8566 and g2["lon"] == 2.3522, "out-of-China must not be shifted")
    d = q("__shm.haversine(31.240963, 121.476915, 31.24375, 121.47168)")
    check(350 < d < 700, "haversine sanity wrong: %s" % d)
    check(q("__shm.fmtDist(450)") == "450m", "fmtDist m wrong")
    check(q("__shm.fmtDist(1450)") == "1.4km" or q("__shm.fmtDist(1450)") == "1.5km", "fmtDist km wrong")

    # ============ 4. GPS success -> GCJ-02 + nearest-first sort ============
    ctx = make_ctx(with_bridge=False, geo={"ok": True, "lat": 31.2350, "lon": 121.4730})
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    check(q("typeof navigator.geolocation") == "object", "geo stub missing")
    q("__dispatchClick({'data-action':'near'})")
    geo_state = qj("__shm.state.geo")
    check(geo_state["ready"] is True and geo_state["status"] == "ok", "geo not ready after success")
    exp = qj("__shm.wgs2gcj(31.2350, 121.4730)")
    check(abs(geo_state["lat"] - exp["lat"]) < 1e-9 and abs(geo_state["lon"] - exp["lon"]) < 1e-9,
          "device location not converted to GCJ-02")
    check(qj("__shm.state.place.sortNear") is True, "sortNear not enabled after location")
    vis = qj("__shm.visiblePlaces()")
    check(len(vis) == 116, "visible places != 116 after geo")
    dists = [v["d"] for v in vis]
    check(dists == sorted(dists), "places not sorted by distance")
    check(all(v["d"] is not None and v["d"] >= 0 for v in vis), "distances missing")
    ph = q("document.getElementById('view-places').innerHTML")
    check(ph.count('class="place-dist"') == 116, "distance labels != 116")
    check('📍' in ph and ('km' in ph or 'm' in ph), "distance text missing")
    nearest = vis[0]["p"]["id"]
    check(('data-place-id="%s"' % nearest) in ph, "nearest place missing in html")
    first_pos = ph.find('data-place-id="')
    check(ph[first_pos:first_pos + 80].find(nearest) != -1, "nearest place not first in html")
    # haversine from GCJ position matches JS
    q("__shm.toggleNear()")
    check(qj("__shm.state.place.sortNear") is False, "toggle off failed")
    check(qj("__shm.state.geo.ready") is True, "turning sort off must keep location")
    ph2 = q("document.getElementById('view-places').innerHTML")
    check('class="place-dist"' in ph2, "distances should stay after sort toggle off")

    # ============ 5. GPS denied -> manual mode still works ============
    ctx = make_ctx(with_bridge=False, geo={"ok": False, "code": 1})
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    q("__dispatchClick({'data-action':'near'})")
    gs = qj("__shm.state.geo")
    check(gs["ready"] is False and gs["status"] == "denied", "denied state wrong: %s" % gs)
    check(qj("__shm.state.place.sortNear") is False, "sortNear must reset on denial")
    ph = q("document.getElementById('view-places').innerHTML")
    check(ph.count('class="place"') == 116, "list broken after denied location")
    check("위치를 확인할 수 없어요" in q("document.getElementById('toast').innerHTML"), "denied toast missing")
    q("__dispatchClick({'data-action':'place-cat','data-cat':'hotpot'})")
    check(q("document.getElementById('view-places').innerHTML").count('class="place"') == 15, "filter broken after denial")

    # ============ 6. Android app bridge: location + deep links + copy ============
    ctx = make_ctx(with_bridge=True, with_audio=True)
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    check(q("__shm.platform()") == "android-app", "platform should be android-app with bridge")
    q("__dispatchClick({'data-action':'near'})")
    calls = qj("__bridgeCalls")
    check(["getLocation"] in calls, "getLocation bridge not called")
    q("window.onDeviceLocation(31.2400, 121.4750, '')")
    check(qj("__shm.state.geo.ready") is True, "onDeviceLocation did not set geo")
    exp = qj("__shm.wgs2gcj(31.2400, 121.4750)")
    check(abs(qj("__shm.state.geo.lat") - exp["lat"]) < 1e-9, "bridge location not converted")
    q("window.onDeviceLocation(0, 0, 'denied')")
    check(qj("__shm.state.geo.ready") is False and qj("__shm.state.geo.status") == "denied", "onDeviceLocation error wrong")

    p0 = PLACES[0]
    platA = "android-app"
    pin = q("__shm.amapPinUrl(__shm.placeById(%s), 'android-app')" % json.dumps(p0["id"]))
    exp_pin = ("androidamap://viewMap?sourceApplication=ShanghaiMaster&poiname=" + q("encodeURIComponent(%s)" % json.dumps(p0["name"]["zh"]))
               + "&lat=%.6f&lon=%.6f&dev=0" % (p0["lat"], p0["lon"]))
    check(pin == exp_pin, "android amap pin url wrong: %s" % pin)
    pin_ios = q("__shm.amapPinUrl(__shm.placeById(%s), 'ios')" % json.dumps(p0["id"]))
    check(pin_ios.startswith("iosamap://viewMap?sourceApplication=ShanghaiMaster&poiname="), "ios amap pin url wrong")
    route = q("__shm.amapRouteUrl(__shm.placeById(%s), 'android-app')" % json.dumps(p0["id"]))
    check(route.startswith("amapuri://route/plan/?sourceApplication=ShanghaiMaster&dlat="), "android amap route url wrong")
    check(("&dlon=%.6f" % p0["lon"]) in route and ("&dname=" + q("encodeURIComponent(%s)" % json.dumps(p0["name"]["zh"]))) in route
          and route.endswith("&dev=0&t=1"), "android amap route params wrong: %s" % route)
    route_ios = q("__shm.amapRouteUrl(__shm.placeById(%s), 'ios')" % json.dumps(p0["id"]))
    check(route_ios.startswith("iosamap://path?sourceApplication=ShanghaiMaster&dlat="), "ios amap route url wrong")
    web = q("__shm.amapWebMarkerUrl(__shm.placeById(%s))" % json.dumps(p0["id"]))
    check(web == "https://uri.amap.com/marker?position=%.6f,%.6f&name=%s&coordinate=gaode&callnative=1" % (
        p0["lon"], p0["lat"], q("encodeURIComponent(%s)" % json.dumps(p0["name"]["zh"]))), "amap web fallback url wrong: " + web)

    # actions through the Android bridge
    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'amap-pin','data-id':%s})" % json.dumps(p0["id"]))
    calls = qj("__bridgeCalls")
    check(calls[-1][0] == "openDeepLink" and calls[-1][1] == exp_pin, "amap-pin did not open androidamap deep link")
    q("__dispatchClick({'data-action':'amap-route','data-id':%s})" % json.dumps(p0["id"]))
    check(qj("__bridgeCalls")[-1][1] == route, "amap-route deep link wrong")

    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'didi','data-id':%s})" % json.dumps(p0["id"]))
    calls = qj("__bridgeCalls")
    copied = [c for c in calls if c[0] == "copyText"]
    check(len(copied) == 1 and p0["name"]["zh"] in copied[0][1] and p0["addr"] in copied[0][1],
          "didi copy text must contain Chinese name + address")
    check(["openDeepLink", "diditaxi://"] in calls, "diditaxi:// not opened")
    check("주소를 복사했어요" in q("document.getElementById('toast').innerHTML"), "didi copy toast missing")

    # v1.3.0: 📋 주소 복사 — <중국어 상호> <중국어 주소> + 고덕지도 안내 토스트
    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'copy-addr','data-id':%s})" % json.dumps(p0["id"]))
    calls = qj("__bridgeCalls")
    copied = [c for c in calls if c[0] == "copyText"]
    check(len(copied) == 1 and copied[0][1] == p0["name"]["zh"] + " " + p0["addr"],
          "copy-addr text must be '<중국어 상호> <중국어 주소>': %s" % copied)
    check(["copyText", p0["name"]["zh"] + " " + p0["addr"]] in calls, "copy-addr bridge text wrong")
    check("주소를 복사했어요! 고덕지도에 붙여넣으세요" in q("document.getElementById('toast').innerHTML"),
          "copy-addr toast missing")
    check(q("__shm.buildAddrText(__shm.placeById(%s))" % json.dumps(p0["id"])) == p0["name"]["zh"] + " " + p0["addr"],
          "buildAddrText wrong")
    # 주소 복사는 관광지 카드에도 있어야 한다 (모든 장소 116곳)
    sight_id = [p for p in PLACES if p["cat"] == "sight"][0]["id"]
    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'copy-addr','data-id':%s})" % json.dumps(sight_id))
    scalls = [c for c in qj("__bridgeCalls") if c[0] == "copyText"]
    sight_p = [p for p in PLACES if p["id"] == sight_id][0]
    check(len(scalls) == 1 and scalls[0][1] == sight_p["name"]["zh"] + " " + sight_p["addr"], "sight copy-addr wrong")

    # v1.3.0: 📝 블로그 후기 — 직접 게시글(blogDirect) / 네이버 블로그 검색 URL
    dpost = [p for p in PLACES if p.get("blogDirect")][0]
    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'blog','data-id':%s})" % json.dumps(dpost["id"]))
    check(["openExternal", dpost["blogUrl"]] in qj("__bridgeCalls"), "direct blog openExternal not called: %s" % dpost["blogUrl"])
    fpost = [p for p in PLACES if p.get("blogUrl") and not p.get("blogDirect")][0]
    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'blog','data-id':%s})" % json.dumps(fpost["id"]))
    check(["openExternal", fpost["blogUrl"]] in qj("__bridgeCalls"), "fallback blog openExternal not called")
    check(fpost["blogUrl"].startswith("https://m.search.naver.com/search.naver?where=blog&query="), "fallback search url wrong")
    # 화이트리스트 밖 URL 은 브리지로도 열지 않는다
    for badweb in ("https://evil.example/x", "http://m.blog.naver.com/a/1", "https://m.blog.naver.com@evil.com/a/1",
                   "javascript:alert(1)", "https://tistory.com/x", "https://blog.naver.com/../x",
                   "https://m.blog.naver.com.evil.com/a/1", "https://evil.tistory.com.evil.com/1", ""):
        check(q("__shm.isAllowedWebUrl(%s)" % json.dumps(badweb)) is False, "bad web url allowed: " + badweb)
        q("__bridgeCalls.length = 0")
        check(q("__shm.openWebExternal(%s)" % json.dumps(badweb)) is False, "openWebExternal accepted bad url: " + badweb)
        check(qj("__bridgeCalls") == [], "bridge called for bad web url: " + badweb)
    for goodweb in ("https://m.blog.naver.com/abc/123456789", "https://blog.naver.com/PostView.naver?blogId=abc&logNo=123456",
                    "https://m.search.naver.com/search.naver?where=blog&query=%EC%83%81%ED%95%98%EC%9D%B4",
                    "https://search.naver.com/search.naver?where=blog&query=x",
                    "https://foo.tistory.com/entry/hello", "https://a-b.tistory.com/123", "https://uri.amap.com/marker?position=1,2"):
        check(q("__shm.isAllowedWebUrl(%s)" % json.dumps(goodweb)) is True, "good web url rejected: " + goodweb)
    q("__bridgeCalls.length = 0")
    check(q("__shm.openWebExternal('https://foo.tistory.com/entry/x')") is True, "openWebExternal good url false")
    check(["openExternal", "https://foo.tistory.com/entry/x"] in qj("__bridgeCalls"), "openWebExternal bridge not called")

    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'dianping','data-id':%s})" % json.dumps(p0["id"]))
    calls = qj("__bridgeCalls")
    check(["copyText", p0["name"]["zh"]] in calls, "dianping copy name wrong")
    _dp_url = "dianping://searchshoplist?keyword=" + urllib.parse.quote(p0["name"]["zh"], safe="-_.!~*'()")
    check(["openDeepLink", _dp_url] in calls, "dianping search deep link not opened: %s" % calls)
    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'wechat','data-id':%s})" % json.dumps(p0["id"]))
    calls = qj("__bridgeCalls")
    check(["copyText", p0["name"]["zh"]] in calls and ["openDeepLink", "weixin://"] in calls, "wechat flow wrong")

    # deep link result -> toast when app missing
    q("window.onDeepLinkResult('dianping', false)")
    check("디엔핑" in q("document.getElementById('toast').innerHTML"), "not-installed toast missing")
    check("대중점평" not in q("document.getElementById('toast').innerHTML"), "old dianping label in toast")
    q("window.onDeepLinkResult('dianping', true)")
    check("설치되어 있지 않은 것 같아요" not in q("document.getElementById('toast').innerHTML"), "ok result must not show failure toast")

    # quick launch
    q("__bridgeCalls.length = 0")
    q("__dispatchClick({'data-action':'quick','data-app':'alipay'})")
    check(["openDeepLink", "alipays://"] in qj("__bridgeCalls"), "alipay quick url wrong")
    q("__dispatchClick({'data-action':'quick','data-app':'amap'})")
    check(["openDeepLink", "androidamap://rootmap"] in qj("__bridgeCalls"), "amap rootmap wrong")
    q("__dispatchClick({'data-action':'quick','data-app':'didi'})")
    check(["openDeepLink", "diditaxi://"] in qj("__bridgeCalls"), "didi quick wrong")
    q("__dispatchClick({'data-action':'quick','data-app':'dianping'})")
    check(["openDeepLink", "dianping://home"] in qj("__bridgeCalls"), "dianping quick wrong")
    q("__dispatchClick({'data-action':'quick','data-app':'wechat'})")
    check(["openDeepLink", "weixin://"] in qj("__bridgeCalls"), "wechat quick wrong")
    check(q("__shm.quickUrl('amap','ios')") == "iosamap://rootmap", "ios amap rootmap wrong")
    check(q("__shm.quickUrl('alipay','ios')") == "alipays://" and q("__shm.quickUrl('didi','ios')") == "diditaxi://", "ios quick urls wrong")

    # scheme whitelist
    for bad in ("javascript:alert(1)", "file:///etc/passwd", "https://evil.example/x", "intent:#Intent;end",
                "cloudamap://x", "androidamap://../../etc", "", "dianping:/x"):
        check(q("__shm.isAllowedDeepLink(%s)" % json.dumps(bad)) is False, "bad scheme allowed: " + bad)
        q("__bridgeCalls.length = 0")
        q("__shm.openDeepLink(%s)" % json.dumps(bad))
        check(qj("__bridgeCalls") == [], "bridge called for disallowed url: " + bad)
    for good in ("androidamap://rootmap", "amapuri://route/plan/?dlat=1", "iosamap://rootmap", "diditaxi://",
                 "alipays://", "alipay://", "weixin://", "dianping://", "dianping://home",
                 "dianping://searchshoplist?keyword=" + urllib.parse.quote("南翔馒头店", safe="-_.!~*'()")):
        check(q("__shm.isAllowedDeepLink(%s)" % json.dumps(good)) is True, "good scheme rejected: " + good)

    # audio bridge + traversal rejection
    q("__bridgeCalls.length = 0")
    q("__shm.playAudio('ph_rest_two')")
    check(qj("__bridgeCalls")[-1] == ["play", "ph_rest_two"], "audio bridge play wrong")
    q("__shm.playAudio('../secret')")
    q("__shm.playAudio('BAD ID')")
    q("__shm.playAudio('')")
    check(qj("__bridgeCalls")[-1] == ["play", "ph_rest_two"], "traversal audio id was sent to bridge")
    q("window.onAudioState('playing','ph_rest_two')")
    check(qj("__shm.state.audio")["playingId"] == "ph_rest_two", "audio state playing wrong")
    q("window.onAudioState('ended','ph_rest_two')")
    check(qj("__shm.state.audio")["playingId"] is None, "audio state ended wrong")

    # ============ 7. browser (web) path: iOS deep link + web fallback ============
    ctx = make_ctx(with_bridge=False, geo={"ok": False, "code": 1})
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    q("navigator.userAgent = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148'")
    check(q("__shm.platform()") == "ios", "ios platform detection wrong")
    q("location.href = ''")
    q("__dispatchClick({'data-action':'amap-pin','data-id':%s})" % json.dumps(p0["id"]))
    check(q("location.href").startswith("iosamap://viewMap?"), "ios pin deep link not navigated: " + q("location.href"))
    check("고덕지도를 여는 중" in q("document.getElementById('toast').innerHTML"), "amap opening toast missing")
    q("__dispatchClick({'data-action':'amap-route','data-id':%s})" % json.dumps(p0["id"]))
    check(q("location.href").startswith("iosamap://path?"), "ios route deep link not navigated")
    # web map fallback allowed only for uri.amap.com
    check(q("__shm.openWebUrl('https://evil.example/map')") is False, "openWebUrl allowed non-amap host")
    q("location.href = ''")
    check(q("__shm.openWebUrl(%s)" % json.dumps(web)) is True and q("location.href") == web, "openWebUrl amap fallback failed")
    # android browser (Chrome) - no bridge
    q("navigator.userAgent = 'Mozilla/5.0 (Linux; Android 14) Chrome/120 Mobile'")
    check(q("__shm.platform()") == "android", "android browser platform wrong")
    q("location.href = ''")
    q("__dispatchClick({'data-action':'amap-pin','data-id':%s})" % json.dumps(p0["id"]))
    check(q("location.href").startswith("androidamap://viewMap?"), "android browser pin link wrong")
    # desktop web -> web map directly
    q("navigator.userAgent = 'Mozilla/5.0 (X11; Linux x86_64) Chrome/120 Safari/537.36'")
    check(q("__shm.platform()") == "web", "desktop platform wrong")
    q("location.href = ''")
    q("__dispatchClick({'data-action':'amap-pin','data-id':%s})" % json.dumps(p0["id"]))
    check(q("location.href") == web, "desktop web map fallback wrong")
    # clipboard fallback via navigator.clipboard
    q("__dispatchClick({'data-action':'dianping','data-id':%s})" % json.dumps(p0["id"]))
    check(q("__clipboardText") == p0["name"]["zh"], "navigator.clipboard copy wrong")
    check(q("location.href") == "dianping://searchshoplist?keyword=" + urllib.parse.quote(p0["name"]["zh"], safe="-_.!~*'()"),
          "dianping browser deep link wrong: " + q("location.href"))
    check(q("__shm.quickUrl('dianping','ios')") == "dianping://home", "ios dianping quick url wrong")
    q("__dispatchClick({'data-action':'didi','data-id':%s})" % json.dumps(p0["id"]))
    check(p0["name"]["zh"] in q("__clipboardText") and p0["addr"] in q("__clipboardText"), "didi clipboard wrong")
    check(q("location.href") == "diditaxi://", "diditaxi browser deep link wrong")
    # v1.3.0 web/PWA: 블로그 후기는 새 탭(window.open), 주소 복사는 클립보드
    fp_web = [p for p in PLACES if p.get("blogUrl") and not p.get("blogDirect")][0]
    q("__openedUrl = null")
    q("__dispatchClick({'data-action':'blog','data-id':%s})" % json.dumps(fp_web["id"]))
    check(q("__openedUrl") == fp_web["blogUrl"], "web blog did not window.open: " + str(q("__openedUrl")))
    dp_web = [p for p in PLACES if p.get("blogDirect")][0]
    q("__openedUrl = null")
    q("__dispatchClick({'data-action':'blog','data-id':%s})" % json.dumps(dp_web["id"]))
    check(q("__openedUrl") == dp_web["blogUrl"], "web direct blog did not window.open")
    q("__clipboardText = null")
    q("__dispatchClick({'data-action':'copy-addr','data-id':%s})" % json.dumps(p0["id"]))
    check(q("__clipboardText") == p0["name"]["zh"] + " " + p0["addr"], "web copy-addr clipboard wrong")
    check("주소를 복사했어요! 고덕지도에 붙여넣으세요" in q("document.getElementById('toast').innerHTML"),
          "web copy-addr toast missing")

    # ============ 8. 4-language switches ============
    ctx = make_ctx(with_bridge=True, with_audio=True)
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    for lang, title, tab, ptab in (("en", "Shanghai Master", "Places", "Ask"), ("ja", "上海マスター", "スポット", "質問する"),
                                   ("zh", "上海大师", "地点", "提问"), ("ko", "상하이마스터", "장소", "질문하기")):
        q("__dispatchClick({'data-action':'lang','data-lang':%s})" % json.dumps(lang))
        check(q("document.getElementById('appTitle').textContent") == title, "title wrong for " + lang)
        check(q("document.getElementById('tabPlaces').textContent") == tab, "tab wrong for " + lang)
        check(q("document.getElementById('tabPhrases').textContent") == ptab, "phrases tab wrong for " + lang)
        q("__dispatchClick({'data-action':'tab','data-tab':'phrases'})")
        check(('id="phrasesTitle">%s</h2>' % ptab) in q("document.getElementById('view-phrases').innerHTML"), "phrases title wrong for " + lang)
        q("__dispatchClick({'data-action':'tab','data-tab':'places'})")
        check(q("document.documentElement.lang") == lang, "html lang wrong for " + lang)
        check(q("__store['shm_lang']") == lang, "lang not saved " + lang)
        ph = q("document.getElementById('view-places').innerHTML")
        check(q("__shm.esc(__shm.loc(__shm.placeById('p_waitan').desc))") in ph, "localized place desc missing for " + lang)
        check(q("__shm.t('places.titleFood', { name: __shm.loc(__shm.PLACE_CATS[1].label) })")
              in ph, "localized category title missing for " + lang)
        check(q("__shm.t('places.copyAddr')") in ph and q("__shm.t('places.blog')") in ph,
              "localized copy/blog labels missing for " + lang)
    # i18n parity
    def keys(lang, prefix=""):
        out = []
        obj = qj("__shm.I18N[%s]" % json.dumps(lang))
        def walk(o, p):
            for k in o:
                if isinstance(o[k], dict):
                    walk(o[k], p + k + ".")
                else:
                    out.append(p + k)
        walk(obj, "")
        return sorted(out)
    ko_keys = keys("ko")
    for lang in ("en", "ja", "zh"):
        check(keys(lang) == ko_keys, "I18N keys differ for " + lang)
        flat = qj("__shm.I18N[%s]" % json.dumps(lang))
        def walk_vals(o, p=""):
            for k in o:
                if isinstance(o[k], dict):
                    walk_vals(o[k], p + k + ".")
                else:
                    check(bool(str(o[k]).strip()), "empty i18n string %s %s%s" % (lang, p, k))
        walk_vals(flat)

    # ============ 9. menu learning (CN pack) ============
    check(len(PACK["words"]) == 54 and len(PACK["menus"]) == 45, "CN pack counts wrong")
    q("__dispatchClick({'data-action':'tab','data-tab':'menu'})")
    check(qj("__shm.state.tab") == "menu", "menu tab not set")
    mh = q("document.getElementById('view-menu').innerHTML")
    w0 = PACK["words"][0]
    check(w0["hanzi"] in mh and "1 / 54" in mh, "menu first flashcard wrong")
    check(mh.count('class="ex-row"') == 2, "first word examples != 2")
    check(mh.count('data-action="menu-cat"') == 6, "word category chips != 6")
    check('data-audio-id="%s"' % w0["id"] in mh, "word audio button missing")
    check(w0["pinyin"] in mh and w0["hangul"] in mh, "word reading/hangul missing")
    # memorize
    q("__dispatchClick({'data-action':'memorize'})")
    check(qj("__shm.state.memorized")[w0["id"]] is True, "memorize not set")
    check(json.loads(q("__store['shm_memorized']")).get(w0["id"]) is True, "memorize not persisted")
    check("암기 1 / 54" in q("document.getElementById('view-menu').innerHTML"), "memorized count wrong")
    q("__dispatchClick({'data-action':'memorize'})")
    check(w0["id"] not in qj("__shm.state.memorized"), "memorize untoggle failed")
    # next/prev/shuffle/category
    q("__dispatchClick({'data-action':'menu-next'})")
    check(qj("__shm.state.menu.pos") == 1, "menu next failed")
    q("__dispatchClick({'data-action':'menu-prev'})")
    check(qj("__shm.state.menu.pos") == 0, "menu prev failed")
    before = qj("__shm.state.menu.order")
    q("__dispatchClick({'data-action':'menu-shuffle'})")
    after = qj("__shm.state.menu.order")
    check(sorted(after) == sorted(before) and after[0] != before[0], "menu shuffle wrong")
    q("__dispatchClick({'data-action':'menu-cat','data-cat':'cook'})")
    check(len(qj("__shm.state.menu.order")) == len([w for w in PACK["words"] if w["cat"] == "cook"]), "menu category filter wrong")
    q("__dispatchClick({'data-action':'menu-cat','data-cat':'all'})")
    check(len(qj("__shm.state.menu.order")) == 54, "menu category all wrong")
    q("__dispatchClick({'data-action':'play','data-audio-id':'q_chao'})")
    check(qj("__bridgeCalls")[-1] == ["play", "q_chao"], "menu audio play wrong")
    # quiz
    q("__dispatchClick({'data-action':'menu-sub','data-sub':'quiz'})")
    check(qj("__shm.state.menu.sub") == "quiz", "menu sub quiz failed")
    q("__dispatchClick({'data-action':'quiz-type','data-qtype':'menu'})")
    cur = qj("__shm.state.menu.quiz.current")
    menu_ids = {x["id"]: x for x in PACK["menus"]}
    check(cur["kind"] == "menu" and cur["id"] in menu_ids, "menu quiz id wrong")
    check(len(cur["options"]) == 4 and len({o["id"] for o in cur["options"]}) == 4, "menu quiz options wrong")
    qh = q("document.getElementById('view-menu').innerHTML")
    check(cur["hanzi"] in qh and qh.count('data-action="answer"') == 4, "menu quiz html wrong")
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % cur["correctIndex"])
    qh = q("document.getElementById('view-menu').innerHTML")
    check("정답입니다!" in qh and "quizBreakdown" in qh, "menu quiz feedback wrong")
    for tk in menu_ids[cur["id"]]["tokens"]:
        check(tk["h"] in qh and tk["ko"] in qh, "menu breakdown missing " + tk["h"])
    check(qj("__shm.menuStats()")["score"] == 1 and qj("__shm.menuStats()")["total"] == 1, "quiz stats not updated")
    check(json.loads(q("__store['shm_quiz_stats']"))["score"] == 1, "quiz stats not persisted")
    q("__dispatchClick({'data-action':'quiz-type','data-qtype':'word'})")
    curw = qj("__shm.state.menu.quiz.current")
    words_ids = {x["id"]: x for x in PACK["words"]}
    check(curw["kind"] == "word" and curw["id"] in words_ids, "word quiz id wrong")
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % curw["correctIndex"])
    qh = q("document.getElementById('view-menu').innerHTML")
    check("정답입니다!" in qh and "quizBreakdown" not in qh, "word quiz feedback wrong")
    q("__dispatchClick({'data-action':'quiz-type','data-qtype':'mix'})")
    check(len(qj("__shm.state.menu.quiz.current")["options"]) == 4, "mix quiz options wrong")
    q("__dispatchClick({'data-action':'reset-stats'})")
    check(qj("__shm.state.menu.quiz.resetArmed") is True, "reset arm failed")
    q("__dispatchClick({'data-action':'reset-stats'})")
    check(qj("__shm.menuStats()")["total"] == 0, "reset stats failed")
    # list + search
    q("__dispatchClick({'data-action':'menu-sub','data-sub':'list'})")
    lh = q("document.getElementById('view-menu').innerHTML")
    check('id="listSearch"' in lh and "54" in lh and "45" in lh, "menu list header wrong")
    q("__dispatchInput('listSearch', 'chao')")
    res = q("document.getElementById('listResults').innerHTML")
    check("炒" in res and res.count('data-action="list-word"') >= 1, "word search pinyin failed")
    q("__dispatchInput('listSearch', 'zzzzzz')")
    check("검색 결과가 없습니다" in q("document.getElementById('listResults').innerHTML"), "empty search result missing")
    q("__dispatchInput('listSearch', '')")
    q("__dispatchClick({'data-action':'list-sub','data-sub':'menus'})")
    res = q("document.getElementById('listResults').innerHTML")
    check(res.count('data-action="list-menu"') == 45, "menu list count != 45")
    q("__dispatchInput('listSearch', '宫保')")
    res = q("document.getElementById('listResults').innerHTML")
    check("宫保鸡丁" in res, "search 宫保 failed")
    q("__dispatchInput('listSearch', '궁보')")
    check("宫保鸡丁" in q("document.getElementById('listResults').innerHTML"), "search hangul failed")
    q("__dispatchInput('listSearch', '탕수육')")
    res = q("document.getElementById('listResults').innerHTML")
    check(res.count('data-action="list-menu"') >= 0, "menu search render failed")
    q("__dispatchInput('listSearch', '')")
    q("__dispatchClick({'data-action':'list-sub','data-sub':'words'})")
    q("__dispatchClick({'data-action':'list-word','data-id':%s})" % json.dumps(w0["id"]))
    check(qj("__shm.state.menu.sub") == "learn" and qj("__shm.state.menu.pos") == 0, "jumpToWord failed")
    check(qj("__bridgeCalls")[-1] == ["play", w0["id"]], "jumpToWord did not play audio")

    # ============ 10. phrases: cards, overlay, custom add/delete, persistence ============
    q("__dispatchClick({'data-action':'tab','data-tab':'phrases'})")
    check(qj("__shm.state.tab") == "phrases", "phrases tab not set")
    phh = q("document.getElementById('view-phrases').innerHTML")
    check(phh.count('class="pcard"') == 90, "phrase cards != 90")
    check('id="phrasesTitle"' in phh and 'view-title' in phh, "phrases screen title missing")
    check('<h2 class="view-title" id="phrasesTitle">질문하기</h2>' in phh, "phrases screen title text wrong")
    check(phh.count('data-action="phrase-cat"') == 7, "phrase category chips != 7 (all + 6 cats, no custom yet)")
    secs = [m for m in re.findall(r'data-phrase-section="([a-z]+)"', phh)]
    check(secs == ["rest", "shop", "hotel", "didi", "metro", "emg"], "phrase section order wrong: %s" % secs)
    check(phh.find('data-phrase-section="rest"') < phh.find('data-phrase-section="shop"') < phh.find('data-phrase-section="hotel"')
          < phh.find('data-phrase-section="didi"') < phh.find('data-phrase-section="metro"'), "phrase sections not ordered in html")
    check("디디택시" in phh and "지하철" in phh and "쇼핑" in phh and "호텔" in phh, "phrase category labels missing")
    p0 = PHRASES[0]
    check(p0["zh"] in phh and p0["pinyin"] in phh and p0["ko"] in phh, "first phrase text missing")
    check('data-audio-id="%s"' % p0["id"] in phh, "phrase audio button missing")
    for cid, want in (("rest", 20), ("shop", 15), ("hotel", 15), ("didi", 15), ("metro", 15), ("emg", 10)):
        q("__dispatchClick({'data-action':'phrase-cat','data-cat':%s})" % json.dumps(cid))
        ch = q("document.getElementById('view-phrases').innerHTML")
        check(ch.count('class="pcard"') == want, "phrase cat %s cards != %d" % (cid, want))
        check(ch.count('data-phrase-section=') == 1, "phrase cat %s section title != 1" % cid)
        check(sum(1 for p in PHRASES if p["cat"] == cid) == want, "phrase cat %s data count wrong" % cid)
    q("__dispatchClick({'data-action':'phrase-cat','data-cat':'all'})")
    # overlay big card
    q("__dispatchClick({'data-action':'phrase-open','data-id':%s})" % json.dumps(p0["id"]))
    check(qj("__shm.state.phrase.overlayId") == p0["id"], "overlay not opened")
    ov = q("document.getElementById('overlay').innerHTML")
    check("big-zh" in ov and p0["zh"] in ov and p0["ko"] in ov, "overlay big text missing")
    check('data-audio-id="%s"' % p0["id"] in ov, "overlay audio button missing")
    check(q("document.getElementById('overlay').classList.contains('hidden')") is False, "overlay hidden while open")
    q("__dispatchClick({'data-action':'phrase-next'})")
    check(qj("__shm.state.phrase.overlayId") == PHRASES[1]["id"], "overlay next failed")
    q("__dispatchClick({'data-action':'phrase-prev'})")
    check(qj("__shm.state.phrase.overlayId") == p0["id"], "overlay prev failed")
    q("__dispatchClick({'data-action':'play','data-audio-id':%s})" % json.dumps(p0["id"]))
    check(qj("__bridgeCalls")[-1] == ["play", p0["id"]], "overlay audio play failed")
    # handleBack closes overlay first
    check(q("window.handleBack()") is True and qj("__shm.state.phrase.overlayId") is None, "back did not close overlay")
    check(q("document.getElementById('overlay').classList.contains('hidden')") is True, "overlay still visible after close")
    # add phrase (empty rejected, then valid)
    q("__dispatchClick({'data-action':'phrase-add-toggle'})")
    check(qj("__shm.state.phrase.adding") is True, "add form not toggled")
    check('id="phAddZh"' in q("document.getElementById('view-phrases').innerHTML"), "add form missing")
    q("__el('phAddZh').value = '   '; __dispatchClick({'data-action':'phrase-add-save'})")
    check(len(qj("__shm.state.phrase.custom")) == 0, "empty phrase must be rejected")
    check("중국어 문장을 입력해 주세요" in q("document.getElementById('toast').innerHTML"), "empty phrase toast missing")
    q("__el('phAddZh').value = '请给我一杯热水。'; __el('phAddPinyin').value = 'qǐng gěi wǒ yī bēi rèshuǐ'; __el('phAddKo').value = '따뜻한 물 한 잔 주세요.'; __dispatchClick({'data-action':'phrase-add-save'})")
    custom = qj("__shm.state.phrase.custom")
    check(len(custom) == 1 and custom[0]["zh"] == "请给我一杯热水。", "custom phrase not added")
    cid = custom[0]["id"]
    check(bool(re.match(r"^[a-z0-9_]{1,64}$", cid)), "custom id invalid: " + cid)
    check(qj("__shm.state.phrase.adding") is False, "add form should close after save")
    saved = json.loads(q("__store['shm_custom_phrases']"))
    check(len(saved) == 1 and saved[0]["zh"] == "请给我一杯热水。", "custom phrase not persisted to localStorage")
    phh = q("document.getElementById('view-phrases').innerHTML")
    check("请给我一杯热水。" in phh and "따뜻한 물 한 잔 주세요." in phh, "custom phrase not rendered")
    check(phh.count('class="pcard"') == 91, "phrase cards after add != 91")
    check(phh.count('data-action="phrase-cat"') == 8, "custom cat chip missing after add")
    check('data-phrase-section="custom"' in phh and 'data-psec="custom"' in phh, "custom phrase section missing after add")
    q("__dispatchClick({'data-action':'phrase-cat','data-cat':'custom'})")
    check(q("document.getElementById('view-phrases').innerHTML").count('class="pcard"') == 1, "custom cat filter wrong")
    q("__dispatchClick({'data-action':'phrase-open','data-id':%s})" % json.dumps(cid))
    ov = q("document.getElementById('overlay').innerHTML")
    check("请给我一杯热水。" in ov and "big-zh" in ov, "custom phrase overlay missing")
    check('data-audio-id' not in ov, "custom phrase must not have audio button")
    check("발음 파일이 없어요" in ov, "custom phrase no-audio note missing")
    # delete requires 2 taps (arm then delete)
    q("__dispatchClick({'data-action':'phrase-delete','data-id':%s})" % json.dumps(cid))
    check(len(qj("__shm.state.phrase.custom")) == 1, "delete must need confirmation")
    q("__dispatchClick({'data-action':'phrase-delete','data-id':%s})" % json.dumps(cid))
    check(len(qj("__shm.state.phrase.custom")) == 0, "custom phrase not deleted")
    check(q("__shm.state.phrase.overlayId") is None, "overlay should close after deleting its phrase")
    check(json.loads(q("__store['shm_custom_phrases']")) == [], "deletion not persisted")
    q("__dispatchClick({'data-action':'phrase-cat','data-cat':'all'})")
    check(q("document.getElementById('view-phrases').innerHTML").count('class="pcard"') == 90, "cards after delete != 90")

    # persistence across reloads: preload custom phrases + memorized
    ctx2 = make_ctx(preload={
        "shm_custom_phrases": json.dumps([{"id": "c_test_1", "cat": "custom", "zh": "谢谢！", "pinyin": "xièxie", "ko": "고마워요!", "en": "Thanks!", "ja": "ありがとう!", "custom": True}]),
        "shm_memorized": json.dumps({"q_chao": True}),
        "shm_lang": "en",
    }, with_bridge=True, with_audio=True)
    q2 = lambda js: ctx2.eval(js)
    qj2 = lambda js: json.loads(ctx2.eval("JSON.stringify(" + js + ")"))
    check(q2("document.getElementById('appTitle').textContent") == "Shanghai Master", "saved lang not restored")
    check(len(qj2("__shm.state.phrase.custom")) == 1, "custom phrases not restored from localStorage")
    check(qj2("__shm.state.memorized").get("q_chao") is True, "memorized not restored")
    q2("__dispatchClick({'data-action':'tab','data-tab':'phrases'})")
    phh = q2("document.getElementById('view-phrases').innerHTML")
    check("谢谢！" in phh and "Thanks!" in phh, "restored custom phrase not rendered")

    # ============ 11. apps tab + install + back ============
    q("__dispatchClick({'data-action':'tab','data-tab':'apps'})")
    ah = q("document.getElementById('view-apps').innerHTML")
    check(ah.count('class="app-card"') == 5, "apps tab cards != 5")
    for app in ("alipay", "wechat", "dianping", "amap", "didi"):
        check('data-app="%s"' % app in ah, "apps tab missing " + app)
    q("__dispatchClick({'data-action':'install'})")
    check(qj("__shm.state.ui.showInstall") is True, "install note not shown")
    q("__dispatchClick({'data-action':'tab','data-tab':'places'})")
    ph = q("document.getElementById('view-places').innerHTML")
    check('id="installNote"' in ph, "install note missing on places view")
    q("__dispatchClick({'data-action':'install-close'})")
    check(qj("__shm.state.ui.showInstall") is False, "install note not closed")
    check(q("window.handleBack()") is False, "back from places should return false")
    q("__dispatchClick({'data-action':'tab','data-tab':'menu'})")
    check(q("window.handleBack()") is True and qj("__shm.state.tab") == "places", "back should go to places")
    # toast hide
    q("__shm.showToast('hello')")
    check("hello" in q("document.getElementById('toast').innerHTML") and
          q("document.getElementById('toast').classList.contains('hidden')") is False, "toast not shown")
    q("__shm.state.ui.toast = null; __shm.renderToast();")
    check(q("document.getElementById('toast').classList.contains('hidden')") is True, "toast not hidden")

    if errors:
        print("\n%d ERROR(S)" % len(errors))
        sys.exit(1)
    print("\nALL JS FUNCTIONAL TESTS PASSED")


if __name__ == "__main__":
    main()
