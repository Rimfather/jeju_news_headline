#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Functional tests for 스마트길찾기 (smart_nav/web/index.html) on quickjs.

Covers: 4-language UI (52 keys x 4 langs), current-location → country detection
(KR / CN / OTHER with HK·MO·TW excluded from CN), GPS success/denied/timeout flows
(bridge LocationManager + navigator.geolocation), manual region chips,
Korea map app picker (Google/Kakao/Naver) + other-app buttons, China Amap,
other countries Google, travel modes (transit/driving/walking), deep-link / web URL
building + escaping (Android/iOS/web), browser deep-link fallback with
visibility guard, recent searches (max 20, delete one/all, persistence),
copy/paste, toast results, i18n parity.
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
m = re.search(r'<script id="i18n-data" type="application/json">(.*?)</script>', html, re.S)
assert m, "i18n-data JSON not found"
I18N = json.loads(m.group(1))
scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
assert len(scripts) == 1, "expected one inline app script, got %d" % len(scripts)
app_js = scripts[0]

LANGS = ("ko", "en", "ja", "zh")

SHIM = r"""
(function(){
  var store = {};
  globalThis.localStorage = {
    getItem: function(k){ return Object.prototype.hasOwnProperty.call(store,k) ? store[k] : null; },
    setItem: function(k,v){ store[k] = String(v); },
    removeItem: function(k){ delete store[k]; }
  };
  globalThis.__store = store;

  var timers = {}; var nextTimer = 1;
  globalThis.__timers = timers;
  globalThis.setTimeout = function(fn, ms){ var id = nextTimer++; timers[id] = { fn: fn, ms: ms }; return id; };
  globalThis.clearTimeout = function(id){ delete timers[id]; };
  globalThis.__fireTimersBetween = function(minMs, maxMs){
    var ids = Object.keys(timers); var n = 0;
    for (var i = 0; i < ids.length; i++) {
      var id = ids[i]; var t = timers[id];
      if (t && t.ms >= minMs && t.ms <= maxMs) { delete timers[id]; n++; if (typeof t.fn === 'function') t.fn(); }
    }
    return n;
  };

  globalThis.__winListeners = {};
  globalThis.addEventListener = function(type, fn){ (globalThis.__winListeners[type] = globalThis.__winListeners[type] || []).push(fn); };
  globalThis.scrollTo = function(){};
  globalThis.__openedUrl = null;
  globalThis.open = function(u){ globalThis.__openedUrl = String(u); return { closed: false }; };
  globalThis.__clipboardText = null;
  globalThis.__focused = null;

  globalThis.navigator = { userAgent: '', maxTouchPoints: 0 };
  globalThis.location = { protocol: 'file:', hostname: '', href: 'file:///android_asset/index.html' };
  globalThis.console = { log: function(){}, warn: function(){}, error: function(){} };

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
    this.placeholder = '';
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
  FakeEl.prototype.getAttribute = function(n){ return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; };
  FakeEl.prototype.setAttribute = function(n, v){ this.attrs[n] = String(v); };
  FakeEl.prototype.appendChild = function(c){ return c; };
  FakeEl.prototype.removeChild = function(c){ return c; };
  FakeEl.prototype.focus = function(){ globalThis.__focused = this.id; };
  FakeEl.prototype.blur = function(){};
  FakeEl.prototype.select = function(){};
  FakeEl.prototype.scrollIntoView = function(){};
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
  globalThis.__langBtns = langBtns;

  var docListeners = {};
  globalThis.document = {
    title: '',
    documentElement: { lang: '' },
    hidden: false,
    body: new FakeEl('body'),
    getElementById: function(id){ return el(id); },
    querySelectorAll: function(sel){
      if (sel === '[data-action="lang"]') return langBtns;
      return [];
    },
    createElement: function(tag){ return new FakeEl(tag); },
    execCommand: function(){ return true; },
    addEventListener: function(type, fn){ (docListeners[type] = docListeners[type] || []).push(fn); },
    removeEventListener: function(type, fn){
      var ls = docListeners[type] || [];
      var idx = ls.indexOf(fn);
      if (idx >= 0) ls.splice(idx, 1);
    }
  };
  globalThis.__docListeners = docListeners;
  globalThis.window = globalThis;

  globalThis.__dispatchClick = function(attrs){
    attrs = attrs || {};
    var target = {
      closest: function(sel){
        var mm = sel.match(/^\[([a-zA-Z-]+)\]$/);
        if (mm && Object.prototype.hasOwnProperty.call(attrs, mm[1])) {
          return {
            getAttribute: function(n){
              return Object.prototype.hasOwnProperty.call(attrs, n) ? String(attrs[n]) : null;
            }
          };
        }
        return null;
      }
    };
    var ls = (docListeners.click || []).slice();
    for (var i = 0; i < ls.length; i++) ls[i]({ target: target });
  };
  globalThis.__dispatchInput = function(id, val){
    var e = el(id);
    e.value = val;
    var ls = (docListeners.input || []).slice();
    for (var i = 0; i < ls.length; i++) ls[i]({ target: e });
  };
  globalThis.__dispatchKey = function(id, key){
    var e = el(id);
    var ls = (docListeners.keydown || []).slice();
    for (var i = 0; i < ls.length; i++) {
      ls[i]({ target: e, key: key, keyCode: key === 'Enter' ? 13 : 0, preventDefault: function(){} });
    }
  };
  globalThis.__setHidden = function(h){
    globalThis.document.hidden = !!h;
    var ls = (docListeners.visibilitychange || []).slice();
    for (var i = 0; i < ls.length; i++) ls[i]({});
  };
})();
"""


def make_ctx(preload=None, bridge=False, geo=None, ua="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120 Mobile",
             protocol="file:", hostname="", clipboard="fake"):
    ctx = quickjs.Context()
    ctx.eval(SHIM)
    if preload:
        for k, v in preload.items():
            ctx.eval("__store[%s] = %s" % (json.dumps(k), json.dumps(v)))
    ctx.eval("navigator.userAgent = %s;" % json.dumps(ua))
    ctx.eval("location.protocol = %s; location.hostname = %s;" % (json.dumps(protocol), json.dumps(hostname)))
    if geo is not None:
        ctx.eval("""
        (function(){
          globalThis.__geo = %s;
          navigator.geolocation = {
            getCurrentPosition: function(ok, err, opts){
              globalThis.__geoOpts = opts || null;
              var g = globalThis.__geo;
              if (g.ok) ok({ coords: { latitude: g.lat, longitude: g.lon, accuracy: (g.acc === undefined ? 25 : g.acc) } });
              else err({ code: g.code || 1 });
            }
          };
        })();
        """ % json.dumps(geo))
    if clipboard == "fake":
        ctx.eval("""
        navigator.clipboard = {
          writeText: function(s){ globalThis.__clipboardText = String(s); return { then: function(){ return this; }, catch: function(){ return this; } }; },
          readText: function(){
            var v = globalThis.__deviceClipboard;
            return {
              then: function(onOk, onErr){
                if (v === undefined || v === null) { if (onErr) onErr({ name: 'NotAllowedError' }); }
                else if (onOk) onOk(String(v));
                return { catch: function(){ return this; } };
              },
              catch: function(){ return this; }
            };
          }
        };
        globalThis.__deviceClipboard = '';
        """)
    elif clipboard == "reject":
        ctx.eval("""
        navigator.clipboard = {
          writeText: function(s){ globalThis.__clipboardText = String(s); return { then: function(){ return this; }, catch: function(){ return this; } }; },
          readText: function(){
            return { then: function(onOk, onErr){ if (onErr) onErr({ name: 'NotAllowedError' }); return { catch: function(){ return this; } }; } };
          }
        };
        """)
    if bridge:
        ctx.eval("""
        (function(){
          globalThis.__bridgeCalls = [];
          globalThis.__deviceClipboard = '';
          globalThis.AndroidBridge = {
            openMap: function(app, primary, fallback, web){ __bridgeCalls.push(['openMap', app, primary, fallback, web]); },
            openExternal: function(url){ __bridgeCalls.push(['openExternal', url]); },
            copyText: function(t){ __bridgeCalls.push(['copyText', t]); globalThis.__clipboardText = t; },
            getLocation: function(){ __bridgeCalls.push(['getLocation']); },
            getClipboard: function(){ __bridgeCalls.push(['getClipboard']); return globalThis.__deviceClipboard; }
          };
        })();
        """)
    ctx.eval("__el('i18n-data').textContent = " + json.dumps(m.group(1)))
    ctx.eval(app_js)
    return ctx


def enc(q):
    return urllib.parse.quote(q, safe="-_.!~*'()")


def main():
    errors = []

    def check(cond, msg):
        if not cond:
            errors.append(msg)
            print("FAIL:", msg)

    # ============ 1. initial render (ko, bridge, no fix yet) ============
    ctx = make_ctx(bridge=True)
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))

    check(q("document.title") == "스마트길찾기", "initial document.title wrong")
    check(q("document.getElementById('appTitle').textContent") == "스마트길찾기", "initial appTitle wrong")
    check(q("document.documentElement.lang") == "ko", "initial html lang wrong")
    check(q("document.querySelectorAll('[data-action=\"lang\"]')[0].classList.contains('active')") is True, "ko lang button not active")
    check(q("document.querySelectorAll('[data-action=\"lang\"]')[1].classList.contains('active')") is False, "en lang button should not be active")
    check(q("document.getElementById('locStatus').textContent") == I18N["ko"]["gpsLoading"], "initial locStatus should be loading")
    check(q("document.getElementById('searchInput').placeholder") == I18N["ko"]["searchPlaceholder"], "placeholder wrong")
    check(q("document.getElementById('btnGoLabel').textContent") == "구글지도 길찾기", "default go label wrong")
    check(q("document.getElementById('appNote').textContent") == I18N["ko"]["noteKR"], "default note wrong")
    check(q("document.getElementById('footerNote').textContent") == I18N["ko"]["footer"], "footer wrong")
    badge = q("document.getElementById('countryBadge').innerHTML")
    check("🇰🇷" in badge and "한국" in badge and "자동 감지" in badge, "initial badge wrong: " + badge)
    check("kr" in q("document.getElementById('countryBadge').className"), "badge class wrong")
    rc = q("document.getElementById('regionChips').innerHTML")
    check(rc.count('data-action="region"') == 4, "region chips != 4")
    for reg in ("auto", "KR", "CN", "OTHER"):
        check('data-region="%s"' % reg in rc, "region chip missing " + reg)
    check('class="chip active" data-action="region" data-region="auto"' in rc, "auto chip not active")
    mc = q("document.getElementById('modeChips').innerHTML")
    check(mc.count('data-action="mode"') == 3, "mode chips != 3")
    for mo in ("transit", "driving", "walking"):
        check('data-mode="%s"' % mo in mc, "mode chip missing " + mo)
    check('chip active" data-action="mode" data-mode="transit"' in mc, "transit not default active")
    pk = q("document.getElementById('appPicker').innerHTML")
    check(pk.count('data-action="ko-app"') == 3, "KR app picker buttons != 3")
    for a in ("google", "kakao", "naver"):
        check('data-app="%s"' % a in pk, "KR app picker missing " + a)
    check('seg-btn active" data-action="ko-app" data-app="google"' in pk, "google not default picker")
    alt = q("document.getElementById('altApps').innerHTML")
    check(alt.count('data-action="alt-app"') == 2, "KR alt apps should list the 2 non-selected apps")
    check('data-app="kakao"' in alt and 'data-app="naver"' in alt and 'data-app="google"' not in alt, "alt apps content wrong")
    check(q("document.getElementById('btnClearRecent').classList.contains('hidden')") is True, "clear-recent should start hidden")
    check(I18N["ko"]["recentEmpty"] in q("document.getElementById('recentList').innerHTML"), "recent empty text missing")
    check(qj("__bridgeCalls")[0] == ["getLocation"], "init should request location via bridge")
    check(q("window.__sn.state.geo.status") == "loading", "geo status should be loading after init")
    check(q("window.__sn.effectiveRegion()") == "KR", "default effective region should be KR")

    # ============ 2. bridge location → KR (Jeju) ============
    q("window.onDeviceLocation(33.4996, 126.5312, '')")
    check(q("window.__sn.state.geo.status") == "ok", "bridge fix not applied")
    check(q("window.__sn.state.geo.country") == "KR", "Jeju should detect KR")
    check(q("document.getElementById('locStatus').textContent") == I18N["ko"]["gpsOk"], "gpsOk text wrong")
    check("33.49960" in q("document.getElementById('locCoords').textContent") and
          "126.53120" in q("document.getElementById('locCoords').textContent"), "coords text wrong")
    # bridge openMap with current location as origin
    q("__dispatchInput('searchInput', '  경복궁  ')")
    q("__dispatchClick({'data-action':'go'})")
    calls = qj("__bridgeCalls")
    om = [c for c in calls if c[0] == "openMap"]
    check(len(om) == 1, "expected 1 openMap call, got %d" % len(om))
    if om:
        c = om[-1]
        exp_g = "https://www.google.com/maps/dir/?api=1&destination=" + enc("경복궁") + "&travelmode=transit&origin=33.499600,126.531200"
        check(c[1] == "google" and c[2] == exp_g and c[4] == exp_g, "bridge openMap google args wrong: %r" % (c,))
    check(q("window.__sn.state.recent.length") == 1 and q("window.__sn.state.recent[0]") == "경복궁", "recent not added trimmed")
    check(json.loads(q("__store['smartnav.recent']")) == ["경복궁"], "recent not persisted")
    check(q("document.getElementById('searchInput').value") == "경복궁", "input not normalized on submit")
    check(I18N["ko"]["recentPicked"] not in q("document.getElementById('toast').textContent"), "unexpected toast")

    # ============ 3. bridge result callbacks → toast ============
    q("window.onMapOpenResult('kakao', 'deeplink')")
    check(q("document.getElementById('toast').textContent") == "카카오맵에서 열었어요", "toast deeplink wrong")
    check(q("document.getElementById('toast').classList.contains('hidden')") is False, "toast should be visible")
    q("window.onMapOpenResult('naver', 'package')")
    check(q("document.getElementById('toast').textContent") == "네이버지도에서 열었어요", "toast package wrong")
    q("window.onMapOpenResult('google', 'app')")
    check(q("document.getElementById('toast').textContent") == "구글지도에서 열었어요", "toast google app wrong")
    q("window.onMapOpenResult('amap', 'browser')")
    check(q("document.getElementById('toast').textContent") == "고덕지도 앱이 없어 브라우저로 열었어요", "toast browser wrong")
    q("window.onMapOpenResult('kakao', 'failed')")
    check(q("document.getElementById('toast').textContent") == "지도를 열 수 없어요", "toast failed wrong")
    n = q("__fireTimersBetween(2000, 3000)")
    check(n >= 1, "toast timer should exist")
    check(q("document.getElementById('toast').classList.contains('hidden')") is True, "toast should auto-hide")
    check(q("window.__sn.state.toast") is None, "toast state should clear")

    # device location error branches
    q("window.onDeviceLocation(0, 0, 'timeout')")
    check(q("window.__sn.state.geo.status") == "timeout", "timeout not handled")
    check(q("document.getElementById('locStatus').textContent") == I18N["ko"]["gpsTimeout"], "timeout text wrong")
    q("window.onDeviceLocation(0, 0, 'denied')")
    check(q("window.__sn.state.geo.status") == "denied", "denied not handled")
    check(q("document.getElementById('locStatus').textContent") == I18N["ko"]["gpsDenied"], "denied text wrong")
    q("window.onDeviceLocation(0, 0, 'unavailable')")
    check(q("document.getElementById('locStatus').textContent") == I18N["ko"]["gpsUnavailable"], "unavailable text wrong")
    q("window.onDeviceLocation(0, 0, 'error')")
    check(q("document.getElementById('locStatus').textContent") == I18N["ko"]["gpsError"], "error text wrong")
    q("window.onDeviceLocation(0, 0, '')")
    check(q("window.__sn.state.geo.status") == "error", "null-island fix must be rejected")
    # after denied: region falls back to KR default; override still works
    q("__dispatchClick({'data-action':'region','data-region':'CN'})")
    check(q("window.__sn.state.regionOverride") == "CN", "CN override not set")
    check(q("__store['smartnav.region']") == "CN", "CN override not persisted")
    b2 = q("document.getElementById('countryBadge').innerHTML")
    check("🇨🇳" in b2 and "중국" in b2 and "수동 선택" in b2, "manual CN badge wrong: " + b2)
    check("cn" in q("document.getElementById('countryBadge').className"), "CN badge class wrong")
    pk2 = q("document.getElementById('appPicker').innerHTML")
    check("fixed-app" in pk2 and "amap" in pk2 and "고덕지도" in pk2, "CN picker should be fixed Amap")
    check(q("document.getElementById('btnGoLabel').textContent") == "고덕지도 길찾기", "CN go label wrong")
    check(q("document.getElementById('appNote').textContent") == I18N["ko"]["noteCN"], "CN note wrong")
    check(q("document.getElementById('altApps').innerHTML") == "", "CN should not show alt apps")
    check(q("window.__sn.activeApp()") == "amap", "CN activeApp should be amap")
    q("__dispatchClick({'data-action':'region','data-region':'OTHER'})")
    check(q("window.__sn.activeApp()") == "google", "OTHER activeApp should be google")
    check(q("document.getElementById('btnGoLabel').textContent") == "구글지도 길찾기", "OTHER go label wrong")
    check(q("document.getElementById('appNote').textContent") == I18N["ko"]["noteOTHER"], "OTHER note wrong")
    check("fixed-app" in q("document.getElementById('appPicker').innerHTML"), "OTHER picker should be fixed Google")
    q("__dispatchClick({'data-action':'region','data-region':'auto'})")
    check(q("window.__sn.state.regionOverride") is None, "auto should clear override")
    check("smartnav.region" not in json.loads(ctx.eval("JSON.stringify(Object.keys(__store))")), "auto should remove stored region")
    check(q("window.__sn.effectiveRegion()") == "KR", "auto + denied should fall back to KR")

    # ============ 4. geolocation path (no bridge) — Seoul KR ============
    ctx2 = make_ctx(geo={"ok": True, "lat": 37.5665, "lon": 126.978, "acc": 18})
    q2 = lambda js: ctx2.eval(js)
    check(q2("window.__sn.state.geo.status") == "ok" and q2("window.__sn.state.geo.country") == "KR", "Seoul geolocation should be KR")
    check(q2("window.__sn.state.geo.acc") == 18, "accuracy not stored")
    check(q2("__geoOpts.enableHighAccuracy") is True and q2("__geoOpts.timeout") == 10000, "geolocation options wrong")
    check("37.56650" in q2("document.getElementById('locCoords').textContent"), "Seoul coords missing")
    q2("__dispatchInput('searchInput', '경복궁')")
    q2("__dispatchClick({'data-action':'go'})")
    check(q2("__openedUrl") == "https://www.google.com/maps/dir/?api=1&destination=" + enc("경복궁") + "&travelmode=transit&origin=37.566500,126.978000",
          "browser google url wrong: %s" % q2("__openedUrl"))
    check(q2("location.href") == "file:///android_asset/index.html", "browser google should use window.open, not location.href")

    # denied geolocation (code 1) and timeout (code 3) / unavailable (code 2)
    d_ctx = make_ctx(geo={"ok": False, "code": 1})
    check(d_ctx.eval("window.__sn.state.geo.status") == "denied", "geolocation code 1 → denied")
    check(d_ctx.eval("document.getElementById('locStatus').textContent") == I18N["ko"]["gpsDenied"], "denied status text wrong")
    t_ctx = make_ctx(geo={"ok": False, "code": 3})
    check(t_ctx.eval("window.__sn.state.geo.status") == "timeout", "geolocation code 3 → timeout")
    u_ctx = make_ctx(geo={"ok": False, "code": 2})
    check(u_ctx.eval("window.__sn.state.geo.status") == "unavailable", "geolocation code 2 → unavailable")
    # no geolocation API at all
    n_ctx = quickjs.Context()
    n_ctx.eval(SHIM)
    n_ctx.eval("__el('i18n-data').textContent = " + json.dumps(m.group(1)))
    n_ctx.eval(app_js)
    check(n_ctx.eval("window.__sn.state.geo.status") == "unavailable", "no geolocation API → unavailable")
    check(n_ctx.eval("document.getElementById('locStatus').textContent") == I18N["ko"]["gpsUnavailable"], "no-API text wrong")

    # manual locate button re-runs locate()
    q("__dispatchClick({'data-action':'locate'})")
    calls = qj("__bridgeCalls")
    check(sum(1 for c in calls if c[0] == "getLocation") == 2, "locate button should call bridge.getLocation again")

    # ============ 5. Shanghai → CN → Amap (Android browser fallback) ============
    ctx3 = make_ctx(geo={"ok": True, "lat": 31.2304, "lon": 121.4737})
    q3 = lambda js: ctx3.eval(js)
    check(q3("window.__sn.state.geo.country") == "CN", "Shanghai should detect CN")
    check(q3("window.__sn.activeApp()") == "amap", "CN should select amap")
    check("고덕지도" in q3("document.getElementById('btnGoLabel').textContent"), "CN go label should mention Amap")
    check("fixed-app" in q3("document.getElementById('appPicker').innerHTML"), "CN picker fixed")
    q3("__dispatchInput('searchInput', '东方明珠')")
    q3("__dispatchClick({'data-action':'go'})")
    e_zh = enc("东方明珠")
    check(q3("location.href") == "androidamap://keywordNavi?sourceApplication=smartnav&keyword=" + e_zh + "&style=2",
          "Android amap primary wrong: %s" % q3("location.href"))
    n3 = q3("__fireTimersBetween(1000, 2000)")
    check(n3 == 1, "deep link fallback timer missing")
    check(q3("__openedUrl") == "https://uri.amap.com/search?keyword=" + e_zh, "amap web fallback wrong: %s" % q3("__openedUrl"))
    # visibility guard: app opened → page hidden → fallback must be cancelled
    q3("__openedUrl = null;")
    q3("__dispatchInput('searchInput', '外滩')")
    q3("__dispatchClick({'data-action':'go'})")
    check(q3("location.href").startswith("androidamap://keywordNavi?"), "second amap deep link missing")
    q3("__setHidden(true)")
    n3b = q3("__fireTimersBetween(1000, 2000)")
    check(n3b == 0, "fallback timer should be cancelled when page becomes hidden")
    check(q3("__openedUrl") is None, "fallback must not open web when app took over")
    q3("__setHidden(false)")
    # Shanghai with bridge → openMap amap args
    b_ctx = make_ctx(bridge=True, geo={"ok": True, "lat": 31.2304, "lon": 121.4737})
    b_ctx.eval("window.onDeviceLocation(31.2304, 121.4737, '')")
    b_ctx.eval("__dispatchInput('searchInput', '外滩')")
    b_ctx.eval("__dispatchClick({'data-action':'go'})")
    calls = json.loads(b_ctx.eval("JSON.stringify(__bridgeCalls)"))
    om = [c for c in calls if c[0] == "openMap"]
    check(len(om) == 1 and om[0][1] == "amap", "bridge amap openMap missing")
    if om:
        c = om[-1]
        check(c[2] == "androidamap://keywordNavi?sourceApplication=smartnav&keyword=" + enc("外滩") + "&style=2", "bridge amap primary wrong: %r" % (c,))
        check(c[3] == "amapuri://route/plan/?dname=" + enc("外滩") + "&dev=0&t=1", "bridge amap fallback wrong: %r" % (c,))
        check(c[4] == "https://uri.amap.com/search?keyword=" + enc("外滩"), "bridge amap web wrong: %r" % (c,))

    # ============ 6. Tokyo → OTHER → Google ============
    ctx4 = make_ctx(geo={"ok": True, "lat": 35.6762, "lon": 139.6503})
    q4 = lambda js: ctx4.eval(js)
    check(q4("window.__sn.state.geo.country") == "OTHER", "Tokyo should detect OTHER")
    check(q4("window.__sn.activeApp()") == "google", "OTHER should select google")
    check(q4("document.getElementById('appNote').textContent") == I18N["ko"]["noteOTHER"], "OTHER note wrong")
    check(q4("document.getElementById('altApps').innerHTML") == "", "OTHER no alt apps")
    q4("__dispatchInput('searchInput', 'Tokyo Station')")
    q4("__dispatchClick({'data-action':'go'})")
    check(q4("__openedUrl") == "https://www.google.com/maps/dir/?api=1&destination=Tokyo%20Station&travelmode=transit&origin=35.676200,139.650300",
          "Tokyo google url wrong: %s" % q4("__openedUrl"))

    # ============ 7. country detection unit tests ============
    cases = [
        (37.5665, 126.9780, "KR", "서울"),
        (33.4996, 126.5312, "KR", "제주"),
        (35.1796, 129.0756, "KR", "부산"),
        (37.55, 130.90, "KR", "울릉도"),
        (37.2411, 131.8687, "KR", "독도"),
        (31.2304, 121.4737, "CN", "상하이"),
        (39.9042, 116.4074, "CN", "베이징"),
        (34.3416, 108.9398, "CN", "시안"),
        (30.5728, 104.0668, "CN", "청두"),
        (22.3193, 114.1694, "OTHER", "홍콩"),
        (22.1987, 113.5439, "OTHER", "마카오"),
        (25.0330, 121.5654, "OTHER", "타이베이"),
        (35.6762, 139.6503, "OTHER", "도쿄"),
        (48.8566, 2.3522, "OTHER", "파리"),
        (40.7128, -74.0060, "OTHER", "뉴욕"),
        (-33.8688, 151.2093, "OTHER", "시드니"),
    ]
    for lat, lon, want, name in cases:
        got = ctx.eval("window.__sn.detectCountry(%r, %r)" % (lat, lon))
        check(got == want, "detectCountry %s (%s,%s) = %s, want %s" % (name, lat, lon, got, want))
    # boundary sanity
    check(ctx.eval("window.__sn.detectCountry(38.65, 127.0)") == "KR", "KR north boundary should be KR")
    check(ctx.eval("window.__sn.detectCountry(38.66, 127.0)") == "CN", "just north of KR box falls in CN box")
    check(ctx.eval("window.__sn.detectCountry(NaN, 127)") is None, "NaN should be null")
    check(ctx.eval("window.__sn.detectCountry(91, 127)") is None, "out-of-range lat should be null")
    check(ctx.eval("window.__sn.detectCountry(0, 0)") is None, "0,0 should be null")

    # ============ 8. buildLinks unit tests + escaping ============
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    eo = enc("경복궁")
    lk = qj("__sn.buildLinks('google', '경복궁', 'transit', {lat: 37.5665, lon: 126.978}, 'android')")
    check(lk == {
        "primary": "https://www.google.com/maps/dir/?api=1&destination=" + eo + "&travelmode=transit&origin=37.566500,126.978000",
        "fallback": "",
        "web": "https://www.google.com/maps/dir/?api=1&destination=" + eo + "&travelmode=transit&origin=37.566500,126.978000",
    }, "google transit links wrong: %r" % (lk,))
    lk = qj("__sn.buildLinks('google', '경복궁', 'driving', null, 'ios')")
    check(lk["web"] == "https://www.google.com/maps/dir/?api=1&destination=" + eo + "&travelmode=driving" and "origin=" not in lk["web"],
          "google driving w/o origin wrong: %r" % (lk,))
    lk = qj("__sn.buildLinks('google', '경복궁', 'walking', {lat: 0, lon: 0}, 'web')")
    check(lk["web"].endswith("travelmode=walking"), "google walking wrong")
    lk = qj("__sn.buildLinks('google', '경복궁', 'bogus', null, 'web')")
    check(lk["web"].endswith("travelmode=transit"), "invalid mode should fall back to transit")
    lk = qj("__sn.buildLinks('google', '   ', 'transit', null, 'web')")
    check(lk is None, "empty query should return null")
    lk = qj("__sn.buildLinks('baidu', 'x', 'transit', null, 'web')")
    check(lk is None, "unknown app should return null")

    lk = qj("__sn.buildLinks('kakao', '경복궁', 'transit', null, 'android')")
    check(lk == {
        "primary": "kakaomap://search?q=" + eo,
        "fallback": "kakaomap://open",
        "web": "https://map.kakao.com/link/search/" + eo,
    }, "kakao links wrong: %r" % (lk,))

    lk = qj("__sn.buildLinks('naver', '경복궁', 'transit', null, 'android')")
    check(lk == {
        "primary": "nmap://search?query=" + eo + "&appname=com.rimfather.smartnav",
        "fallback": "",
        "web": "https://map.naver.com/p/search/" + eo,
    }, "naver links wrong: %r" % (lk,))

    for mode, tval in (("driving", 0), ("transit", 1), ("walking", 2)):
        lk = qj("__sn.buildLinks('amap', '外滩', %s, null, 'android')" % json.dumps(mode))
        check(lk == {
            "primary": "androidamap://keywordNavi?sourceApplication=smartnav&keyword=" + enc("外滩") + "&style=2",
            "fallback": "amapuri://route/plan/?dname=" + enc("外滩") + "&dev=0&t=" + str(tval),
            "web": "https://uri.amap.com/search?keyword=" + enc("外滩"),
        }, "amap android %s links wrong: %r" % (mode, lk))
        lk = qj("__sn.buildLinks('amap', '外滩', %s, null, 'ios')" % json.dumps(mode))
        check(lk == {
            "primary": "iosamap://path?sourceApplication=smartnav&dname=" + enc("外滩") + "&dev=0&t=" + str(tval),
            "fallback": "",
            "web": "https://uri.amap.com/search?keyword=" + enc("外滩"),
        }, "amap ios %s links wrong: %r" % (mode, lk))
    lk = qj("__sn.buildLinks('amap', '外滩', 'transit', null, 'web')")
    check(lk == {"primary": "", "fallback": "", "web": "https://uri.amap.com/search?keyword=" + enc("外滩")},
          "amap web links wrong: %r" % (lk,))

    # escaping: &, =, ?, #, %, spaces, quotes, Korean/Chinese
    nasty = "A&B=C?D#E 100% \"quoted\" 'x' <tag> 한글 中文"
    e_nasty = enc(nasty)
    lk = qj("__sn.buildLinks('google', %s, 'transit', null, 'web')" % json.dumps(nasty))
    dest = lk["web"].split("destination=")[1].split("&travelmode=")[0]
    check(dest == e_nasty, "escaping mismatch: %s vs %s" % (dest, e_nasty))
    check("&" not in dest and "=" not in dest and "?" not in dest and "#" not in dest, "raw delimiter leaked into destination")
    lk = qj("__sn.buildLinks('kakao', %s, 'transit', null, 'web')" % json.dumps(nasty))
    check(lk["web"] == "https://map.kakao.com/link/search/" + e_nasty, "kakao escaping wrong")
    lk = qj("__sn.buildLinks('naver', %s, 'transit', null, 'web')" % json.dumps(nasty))
    check(lk["primary"] == "nmap://search?query=" + e_nasty + "&appname=com.rimfather.smartnav", "naver escaping wrong")
    # sanitize: trims, collapses whitespace, strips control chars, caps at 200
    check(q("__sn.sanitizeQuery('  a\\n\\tb   c  ')") == "a b c", "sanitizeQuery whitespace wrong")
    check(q("__sn.sanitizeQuery('x'.repeat(250)).length") == 200, "sanitizeQuery cap wrong")
    check(q("__sn.sanitizeQuery('a\\u0000b')") == "a b", "sanitizeQuery control char wrong")
    # detectPlatform
    check(q("__sn.detectPlatform()") == "android", "platform should be android for Android UA")
    check(make_ctx(ua="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1").eval("__sn.detectPlatform()") == "ios", "platform should be ios for iPhone UA")
    check(make_ctx(ua="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120").eval("__sn.detectPlatform()") == "web", "platform should be web for desktop UA")

    # ============ 9. search / recent (bridge ctx) ============
    ctx = make_ctx(bridge=True)
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    q("window.onDeviceLocation(37.5665, 126.978, '')")
    # empty query → toast, no openMap
    q("__dispatchClick({'data-action':'go'})")
    check(q("document.getElementById('toast').textContent") == I18N["ko"]["emptyQuery"], "empty query toast wrong")
    check(len([c for c in qj("__bridgeCalls") if c[0] == "openMap"]) == 0, "empty query must not open map")
    # Enter key triggers search
    q("__dispatchInput('searchInput', '남산타워')")
    check(q("window.__sn.state.query") == "남산타워", "input event should track query")
    q("__dispatchKey('searchInput', 'Enter')")
    om = [c for c in qj("__bridgeCalls") if c[0] == "openMap"]
    check(len(om) == 1 and om[0][1] == "google" and ("destination=" + enc("남산타워")) in om[0][4], "Enter search did not open map")
    check(qj("window.__sn.state.recent") == ["남산타워"], "recent after Enter wrong")
    # duplicate moves to front
    q("__dispatchInput('searchInput', '남산타워')")
    q("__dispatchClick({'data-action':'go'})")
    check(qj("window.__sn.state.recent") == ["남산타워"], "duplicate recent not deduped")
    # max 20
    for i in range(22):
        q("__dispatchInput('searchInput', '장소%d')" % i)
        q("__dispatchClick({'data-action':'go'})")
    rec = qj("window.__sn.state.recent")
    check(len(rec) == 20, "recent should cap at 20, got %d" % len(rec))
    check(rec[0] == "장소21" and rec[-1] == "장소2", "recent order/eviction wrong: %s ... %s" % (rec[0], rec[-1]))
    check("남산타워" not in rec, "oldest recent should be evicted")
    rl = q("document.getElementById('recentList').innerHTML")
    check(rl.count('data-action="recent"') == 20 and rl.count('data-action="recent-del"') == 20, "recent list html count wrong")
    check(q("document.getElementById('btnClearRecent').classList.contains('hidden')") is False, "clear-recent should be visible")
    # tap recent → fills input + toast
    q("__dispatchClick({'data-action':'recent','data-q':'장소7'})")
    check(q("window.__sn.state.query") == "장소7" and q("document.getElementById('searchInput').value") == "장소7", "recent tap should fill input")
    check(q("document.getElementById('toast').textContent") == I18N["ko"]["recentPicked"], "recent tap toast wrong")
    check(q("__focused") == "searchInput", "recent tap should focus search input")
    # delete one
    q("__dispatchClick({'data-action':'recent-del','data-q':'장소7'})")
    check("장소7" not in qj("window.__sn.state.recent"), "recent-del did not remove item")
    check(len(qj("window.__sn.state.recent")) == 19, "recent count after delete wrong")
    # clear all
    q("__dispatchClick({'data-action':'clear-recent'})")
    check(qj("window.__sn.state.recent") == [], "clear-recent failed")
    check("smartnav.recent" not in json.loads(q("JSON.stringify(Object.keys(__store))")), "clear-recent should remove storage key")
    check(I18N["ko"]["recentEmpty"] in q("document.getElementById('recentList').innerHTML"), "recent empty after clear missing")
    check(q("document.getElementById('btnClearRecent').classList.contains('hidden')") is True, "clear-recent should hide when empty")
    # clear button
    q("__dispatchInput('searchInput', 'abc')")
    q("__dispatchClick({'data-action':'clear'})")
    check(q("window.__sn.state.query") == "" and q("document.getElementById('searchInput').value") == "", "clear button failed")

    # preload recent from storage (persistence + sanitization)
    ctx_p = make_ctx(preload={"smartnav.recent": json.dumps(["  제주공항  ", "", "제주공항", "x" * 300, 123, "부산역"])})
    check(json.loads(ctx_p.eval("JSON.stringify(window.__sn.state.recent)")) == ["제주공항", "x" * 200, "123", "부산역"],
          "recent preload parse wrong: %s" % ctx_p.eval("JSON.stringify(window.__sn.state.recent)"))

    # ============ 10. mode + KO app selection persists ============
    ctx = make_ctx(bridge=True, geo={"ok": True, "lat": 37.5665, "lon": 126.978})
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    q("window.onDeviceLocation(37.5665, 126.978, '')")
    q("__dispatchClick({'data-action':'mode','data-mode':'driving'})")
    check(q("window.__sn.state.mode") == "driving" and q("__store['smartnav.mode']") == "driving", "mode driving not set/persisted")
    q("__dispatchInput('searchInput', '경복궁')")
    q("__dispatchClick({'data-action':'go'})")
    c = [x for x in qj("__bridgeCalls") if x[0] == "openMap"][-1]
    check(c[1] == "google" and "travelmode=driving" in c[4] and "origin=37.566500,126.978000" in c[4], "driving google link wrong: %r" % (c,))
    q("__dispatchClick({'data-action':'mode','data-mode':'walking'})")
    q("__dispatchClick({'data-action':'go'})")
    c = [x for x in qj("__bridgeCalls") if x[0] == "openMap"][-1]
    check("travelmode=walking" in c[4], "walking google link wrong")
    q("__dispatchClick({'data-action':'mode','data-mode':'transit'})")
    # select kakao
    q("__dispatchClick({'data-action':'ko-app','data-app':'kakao'})")
    check(q("window.__sn.state.koApp") == "kakao" and q("__store['smartnav.koApp']") == "kakao", "koApp kakao not set/persisted")
    check(q("document.getElementById('btnGoLabel').textContent") == "카카오맵 길찾기", "kakao go label wrong")
    pk = q("document.getElementById('appPicker').innerHTML")
    check('seg-btn active" data-action="ko-app" data-app="kakao"' in pk, "kakao picker not active")
    alt = q("document.getElementById('altApps').innerHTML")
    check(alt.count('data-action="alt-app"') == 2 and 'data-app="google"' in alt and 'data-app="naver"' in alt and 'data-app="kakao"' not in alt,
          "alt apps should be google+naver when kakao selected")
    q("__dispatchClick({'data-action':'go'})")
    c = [x for x in qj("__bridgeCalls") if x[0] == "openMap"][-1]
    check(c[1] == "kakao" and c[2] == "kakaomap://search?q=" + enc("경복궁") and c[3] == "kakaomap://open"
          and c[4] == "https://map.kakao.com/link/search/" + enc("경복궁"), "kakao bridge args wrong: %r" % (c,))
    # alt app google opens google without changing selected app
    q("__dispatchClick({'data-action':'alt-app','data-app':'google'})")
    c = [x for x in qj("__bridgeCalls") if x[0] == "openMap"][-1]
    check(c[1] == "google" and q("window.__sn.state.koApp") == "kakao", "alt-app should open google and keep koApp=kakao")
    # select naver
    q("__dispatchClick({'data-action':'ko-app','data-app':'naver'})")
    q("__dispatchClick({'data-action':'go'})")
    c = [x for x in qj("__bridgeCalls") if x[0] == "openMap"][-1]
    check(c[1] == "naver" and c[2] == "nmap://search?query=" + enc("경복궁") + "&appname=com.rimfather.smartnav"
          and c[3] == "" and c[4] == "https://map.naver.com/p/search/" + enc("경복궁"), "naver bridge args wrong: %r" % (c,))
    check(q("document.getElementById('btnGoLabel').textContent") == "네이버지도 길찾기", "naver go label wrong")
    # alt-app invalid ignored
    n_calls = len(qj("__bridgeCalls"))
    q("__dispatchClick({'data-action':'alt-app','data-app':'amap'})")
    check(len(qj("__bridgeCalls")) == n_calls, "alt-app amap should be ignored in KR")

    # ============ 11. PWA (iPhone) launch flows ============
    iphone_ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1"
    c_ios = make_ctx(ua=iphone_ua, protocol="https:", hostname="rimfather.github.io",
                     geo={"ok": True, "lat": 33.4996, "lon": 126.5312})
    qi = lambda js: c_ios.eval(js)
    check(qi("window.__sn.detectPlatform()") == "ios", "iPhone platform wrong")
    qi("__dispatchClick({'data-action':'ko-app','data-app':'kakao'})")
    qi("__dispatchInput('searchInput', '한라산')")
    qi("__dispatchClick({'data-action':'go'})")
    check(qi("location.href") == "kakaomap://search?q=" + enc("한라산"), "iPhone kakao deep link wrong: %s" % qi("location.href"))
    check(qi("__fireTimersBetween(1000, 2000)") == 1, "iPhone fallback timer missing")
    check(qi("__openedUrl") == "https://map.kakao.com/link/search/" + enc("한라산"), "iPhone kakao web fallback wrong: %s" % qi("__openedUrl"))
    # iPhone + CN by manual override → iosamap://path
    qi("__openedUrl = null;")
    qi("__dispatchClick({'data-action':'region','data-region':'CN'})")
    qi("__dispatchInput('searchInput', '外滩')")
    qi("__dispatchClick({'data-action':'go'})")
    check(qi("location.href") == "iosamap://path?sourceApplication=smartnav&dname=" + enc("外滩") + "&dev=0&t=1",
          "iPhone amap deep link wrong: %s" % qi("location.href"))
    qi("__fireTimersBetween(1000, 2000)")
    check(qi("__openedUrl") == "https://uri.amap.com/search?keyword=" + enc("外滩"), "iPhone amap web fallback wrong")
    # service worker not registered on file:// (Android WebView)
    check(c_ios.eval("JSON.stringify(__winListeners['load'] || [])") == "[]", "load listener should not be registered without https/localhost")

    # ============ 12. copy / paste ============
    ctx = make_ctx(bridge=True, geo={"ok": True, "lat": 37.5665, "lon": 126.978})
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))
    q("__dispatchClick({'data-action':'copy'})")
    check(q("document.getElementById('toast').textContent") == I18N["ko"]["copyEmpty"], "copy empty toast wrong")
    q("__dispatchInput('searchInput', ' 부산역 ')")
    q("__dispatchClick({'data-action':'copy'})")
    calls = qj("__bridgeCalls")
    check(calls[-1] == ["copyText", "부산역"], "bridge copyText arg wrong: %r" % (calls[-1],))
    check(q("document.getElementById('toast').textContent") == I18N["ko"]["copyDone"], "copy done toast wrong")
    # bridge clipboard paste
    q("__deviceClipboard = '  해운대해수욕장 '")
    q("__dispatchClick({'data-action':'paste'})")
    check(q("document.getElementById('searchInput').value") == "해운대해수욕장" and q("window.__sn.state.query") == "해운대해수욕장", "bridge paste failed")
    check(q("document.getElementById('toast').textContent") == I18N["ko"]["pasteDone"], "paste done toast wrong")
    q("__deviceClipboard = ''")
    q("__dispatchClick({'data-action':'paste'})")
    check(q("document.getElementById('toast').textContent") == I18N["ko"]["pasteEmpty"], "paste empty toast wrong")
    # clipboard paste on PWA (no bridge, navigator.clipboard fake)
    ctx_c = make_ctx(clipboard="fake", geo={"ok": True, "lat": 37.5665, "lon": 126.978})
    qc = lambda js: ctx_c.eval(js)
    qc("__dispatchInput('searchInput', '제주시청')")
    qc("__dispatchClick({'data-action':'copy'})")
    check(qc("__clipboardText") == "제주시청", "navigator.clipboard.writeText not called")
    check(qc("document.getElementById('toast').textContent") == I18N["ko"]["copyDone"], "PWA copy toast wrong")
    qc("__deviceClipboard = '우도'")
    qc("__dispatchClick({'data-action':'paste'})")
    check(qc("document.getElementById('searchInput').value") == "우도", "PWA clipboard paste failed")
    # clipboard read rejected
    ctx_r = make_ctx(clipboard="reject")
    ctx_r.eval("__dispatchClick({'data-action':'paste'})")
    check(ctx_r.eval("document.getElementById('toast').textContent") == I18N["ko"]["pasteDenied"], "paste denied toast wrong")
    # no clipboard API at all
    ctx_n = make_ctx(clipboard="none")
    ctx_n.eval("__dispatchClick({'data-action':'paste'})")
    check(ctx_n.eval("document.getElementById('toast').textContent") == I18N["ko"]["pasteDenied"], "no clipboard API should toast pasteDenied")
    ctx_n.eval("__dispatchInput('searchInput', '제주')")
    check(ctx_n.eval("__sn.copyAddress()") is True, "copyAddress should fall back to legacy copy")

    # ============ 13. language switching + persistence ============
    ctx = make_ctx(bridge=True, geo={"ok": True, "lat": 37.5665, "lon": 126.978})
    q = lambda js: ctx.eval(js)
    q("window.onDeviceLocation(37.5665, 126.978, '')")
    q("__dispatchInput('searchInput', '경복궁')")
    q("__dispatchClick({'data-action':'go'})")
    q("__dispatchClick({'data-action':'lang','data-lang':'en'})")
    check(q("document.title") == "Smart Navigator", "en title wrong")
    check(q("document.documentElement.lang") == "en", "en html lang wrong")
    check(q("document.getElementById('appTitle').textContent") == "Smart Navigator", "en appTitle wrong")
    check(q("document.getElementById('locStatus').textContent") == I18N["en"]["gpsOk"], "en locStatus wrong")
    check(q("document.getElementById('searchInput').placeholder") == "Enter a place or address", "en placeholder wrong")
    check(q("document.getElementById('btnGoLabel').textContent") == "Directions with Google Maps", "en go label wrong")
    check(q("document.getElementById('appNote').textContent") == I18N["en"]["noteKR"], "en note wrong")
    check(q("document.getElementById('footerNote').textContent") == I18N["en"]["footer"], "en footer wrong")
    check(q("__store['smartnav.lang']") == "en", "lang not persisted")
    check(q("__langBtns[1].classList.contains('active')") is True and q("__langBtns[0].classList.contains('active')") is False, "lang button active state wrong")
    check(q("document.getElementById('modeChips').innerHTML").count("Transit") == 1, "en mode labels missing")
    check(q("document.getElementById('appPicker').innerHTML").count("KakaoMap") == 1, "en app label missing")
    check(q("document.getElementById('regionChips').innerHTML").count("South Korea") == 1, "en region label missing")
    # result toast language
    q("window.onMapOpenResult('kakao', 'deeplink')")
    check(q("document.getElementById('toast').textContent") == "Opened in KakaoMap", "en opened toast wrong")
    q("window.onMapOpenResult('kakao', 'failed')")
    check(q("document.getElementById('toast').textContent") == "Couldn't open a map app", "en failed toast wrong")
    # ja
    q("__dispatchClick({'data-action':'lang','data-lang':'ja'})")
    check(q("document.title") == "スマートナビ", "ja title wrong")
    check(q("document.getElementById('btnGoLabel').textContent") == "Googleマップでルート検索", "ja go label wrong")
    check(q("document.getElementById('searchInput').placeholder") == "地名や住所を入力してください", "ja placeholder wrong")
    check(q("document.getElementById('locStatus').textContent") == I18N["ja"]["gpsOk"], "ja locStatus wrong")
    # zh
    q("__dispatchClick({'data-action':'lang','data-lang':'zh'})")
    check(q("document.title") == "智能导航", "zh title wrong")
    check(q("document.getElementById('btnGoLabel').textContent") == "用谷歌地图导航", "zh go label wrong")
    check(q("document.getElementById('searchInput').placeholder") == "请输入地名或地址", "zh placeholder wrong")
    check(q("document.getElementById('locStatus').textContent") == I18N["zh"]["gpsOk"], "zh locStatus wrong")
    check(q("__store['smartnav.lang']") == "zh", "zh lang not persisted")
    # back to ko
    q("__dispatchClick({'data-action':'lang','data-lang':'ko'})")
    check(q("document.title") == "스마트길찾기", "ko title restore wrong")
    # preload persisted lang/mode/app
    ctx_l = make_ctx(preload={"smartnav.lang": "zh", "smartnav.mode": "driving", "smartnav.koApp": "naver",
                              "smartnav.region": "OTHER"})
    check(ctx_l.eval("document.title") == "智能导航", "preloaded zh title wrong")
    check(ctx_l.eval("window.__sn.state.mode") == "driving", "preloaded mode wrong")
    check(ctx_l.eval("window.__sn.state.koApp") == "naver", "preloaded koApp wrong")
    check(ctx_l.eval("window.__sn.effectiveRegion()") == "OTHER", "preloaded region wrong")
    check(ctx_l.eval("window.__sn.activeApp()") == "google", "preloaded OTHER should be google")
    # invalid stored values fall back to defaults
    ctx_bad = make_ctx(preload={"smartnav.lang": "fr", "smartnav.mode": "boat", "smartnav.koApp": "baidu",
                                "smartnav.region": "US", "smartnav.recent": "not-json"})
    check(ctx_bad.eval("window.__sn.state.lang") == "ko", "invalid lang should fall back to ko")
    check(ctx_bad.eval("window.__sn.state.mode") == "transit", "invalid mode should fall back to transit")
    check(ctx_bad.eval("window.__sn.state.koApp") == "google", "invalid koApp should fall back to google")
    check(ctx_bad.eval("window.__sn.state.regionOverride") is None, "invalid region should fall back to auto")
    check(ctx_bad.eval("window.__sn.state.recent.length") == 0, "invalid recent should be empty")

    # ============ 14. i18n parity ============
    keys_ko = set(I18N["ko"].keys())
    check(len(keys_ko) == 52, "expected 52 i18n keys, got %d" % len(keys_ko))
    for lang in LANGS:
        check(set(I18N[lang].keys()) == keys_ko, "i18n keys mismatch for " + lang)
        for k, v in I18N[lang].items():
            check(isinstance(v, str) and v.strip() != "", "empty i18n %s/%s" % (lang, k))
    for key in ("appTitle", "searchPlaceholder", "btnLocate", "footer", "btnGoFmt", "toastOpenedAppFmt"):
        vals = [I18N[l][key] for l in LANGS]
        check(len(set(vals)) == 4, "i18n %s should differ across 4 languages: %r" % (key, vals))
    # template hook counts
    check(q("Object.keys(window.__sn.I18N).length") == 4, "runtime I18N lang count wrong")
    for l in LANGS:
        check(q("window.__sn.I18N['%s']['appTitle']" % l) == I18N[l]["appTitle"], "runtime I18N mismatch " + l)

    if errors:
        print("\n%d ERROR(S)" % len(errors))
        sys.exit(1)
    print("\nALL JS FUNCTIONAL TESTS PASSED (%d checks groups)" % 14)


if __name__ == "__main__":
    main()
