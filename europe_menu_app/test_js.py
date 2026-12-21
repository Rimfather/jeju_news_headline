#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Functional tests for 유럽메뉴학습 (europe_menu_app/web/index.html) on quickjs.

Covers: 9 country switches, 4 language switches, flashcard learn flow,
menu/word/mixed quizzes with per-country stats, dictionary search across
all 4 languages + native + reading + hangul (+ European diacritic folding),
audio bridge whitelist and path-traversal rejection, PWA install note,
back handling, i18n parity.
"""
import json
import os
import re
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
INDEX = os.path.join(REPO, "europe_menu_app", "web", "index.html")

html = open(INDEX, encoding="utf-8").read()
m = re.search(r'<script id="app-data" type="application/json">(.*?)</script>', html, re.S)
data_text = m.group(1)
scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
assert len(scripts) == 1, "expected one inline app script"
app_js = scripts[0]
data = json.loads(data_text)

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
  globalThis.addEventListener = function(){};
  globalThis.navigator = {};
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
    mkBtn({'data-action':'tab','data-tab':'learn'}),
    mkBtn({'data-action':'tab','data-tab':'quiz'}),
    mkBtn({'data-action':'tab','data-tab':'list'})
  ];

  var docListeners = {};
  globalThis.document = {
    title: '',
    documentElement: { lang: '' },
    body: new FakeEl('body'),
    getElementById: function(id){ return el(id); },
    querySelectorAll: function(sel){
      if (sel === '[data-action="lang"]') return langBtns;
      if (sel === '[data-action="tab"]') return tabBtns;
      if (sel === '[data-audio-id]') return [];
      return [];
    },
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


def make_ctx(preload=None, with_bridge=False):
    ctx = quickjs.Context()
    ctx.eval(SHIM)
    if preload:
        for k, v in preload.items():
            ctx.eval("__store[%s] = %s" % (json.dumps(k), json.dumps(v)))
    ctx.eval("globalThis.__appDataText = " + json.dumps(data_text))
    ctx.eval("__el('app-data').textContent = globalThis.__appDataText;")
    if with_bridge:
        ctx.eval(r"""
        (function(){
          globalThis.__bridgeCalls = [];
          globalThis.AndroidAudio = {
            play: function(id){ __bridgeCalls.push(['play', id]); },
            stop: function(){ __bridgeCalls.push(['stop']); },
            isPlaying: function(){ return false; }
          };
        })();
        """)
    ctx.eval(app_js)
    return ctx


def main():
    errors = []

    def check(cond, msg):
        if not cond:
            errors.append(msg)
            print("FAIL:", msg)

    ctx = make_ctx(with_bridge=True)
    q = lambda js: ctx.eval(js)
    qj = lambda js: json.loads(ctx.eval("JSON.stringify(" + js + ")"))

    codes = ["FR", "GB", "DE", "ES", "NL", "IT", "CZ", "BE", "HR"]

    # --- 1. initial render (ko / FR) ---
    check(q("document.getElementById('appTitle').textContent") == "유럽메뉴학습", "initial title wrong")
    check(q("document.getElementById('tabLearn').textContent") == "학습", "tab learn wrong")
    check(q("document.getElementById('tabQuiz').textContent") == "퀴즈", "tab quiz wrong")
    check(q("document.getElementById('tabList').textContent") == "목록·사전", "tab list wrong")
    cbar = q("document.getElementById('countryBar').innerHTML")
    check(cbar.count('data-action="country"') == 9, "country chips != 9")
    for code in codes:
        check('data-code="%s"' % code in cbar, "country chip missing " + code)
    check("🇫🇷" in cbar and "🇬🇧" in cbar and "🇭🇷" in cbar, "country flags missing")
    check(cbar.index('data-code="FR"') < cbar.index('data-code="GB"') < cbar.index('data-code="HR"'),
          "country order wrong")
    lh = q("document.getElementById('view-learn').innerHTML")
    check("flash-hz" in lh and "grillé" in lh, "initial flashcard missing grillé")
    check(">1 / 20<" in lh, "FR word progress not 1 / 20")
    check(lh.count('class="ex-row"') == 2, "FR examples != 2")
    check('data-audio-id="fr_grille"' in lh, "FR audio button missing")
    check("구운 (그릴·오븐 구이)" in lh and "/ɡʁi.je/" in lh and "그리예" in lh,
          "FR meaning/reading/hangul missing")
    check(q("document.getElementById('view-quiz').classList.contains('hidden')") is True, "quiz hidden initially")
    check(q("document.getElementById('view-list').classList.contains('hidden')") is True, "list hidden initially")
    check(q("document.getElementById('view-learn').classList.contains('hidden')") is False, "learn visible initially")
    check(len(qj("__emh.state.learn.order")) == 20, "FR order != 20")
    check(q("__store['emh_country']") is None, "country should not be saved before switching")

    # --- 2. 9 country switches ---
    for code in ["GB", "DE", "ES", "NL", "IT", "CZ", "BE", "HR", "FR"]:
        q("__dispatchClick({'data-action':'country','data-code':%s})" % json.dumps(code))
        check(q("__emh.state.country") == code, "country switch failed " + code)
        order = qj("__emh.state.learn.order")
        check(len(order) == 20, "%s word order %d != 20" % (code, len(order)))
        first = data[code]["words"][0]
        lh = q("document.getElementById('view-learn').innerHTML")
        check((first["hanzi"] in lh) and ("1 / 20" in lh), "%s first card wrong" % code)
        check(('data-audio-id="%s"' % first["id"]) in lh, "%s audio id missing" % code)
        cbar = q("document.getElementById('countryBar').innerHTML")
        check(('class="cchip active" role="tab" data-action="country" data-code="%s"' % code) in cbar,
              "%s chip not active" % code)
        check(q("__store['emh_country']") == code, "country not saved " + code)

    # --- 2b. FR pack detailed: learn / memorize / quiz / search / example audio ---
    q("__dispatchClick({'data-action':'country','data-code':'FR'})")
    lh = q("document.getElementById('view-learn').innerHTML")
    check(lh.count('class="ex-row"') == 2 and lh.count('class="ex-play"') == 2,
          "FR example play buttons missing")
    check('data-audio-id="fr_entrecote"' in lh and 'data-audio-id="ex_fr_grille_2"' in lh,
          "FR example audio ids missing")
    for w in data["FR"]["words"]:
        check(all(ex.get("audio") for ex in w["examples"]), "FR example audio missing " + w["id"])
    q("__dispatchClick({'data-action':'memorize'})")
    check(qj("__emh.state.memorized.fr_grille") is True, "FR memorize not set")
    check("암기 1 / 20" in q("document.getElementById('view-learn').innerHTML"), "FR memorized count wrong")
    q("__dispatchClick({'data-action':'memorize'})")
    check("fr_grille" not in qj("__emh.state.memorized"), "FR memorize untoggle failed")
    q("__dispatchClick({'data-action':'tab','data-tab':'quiz'})")
    q("__dispatchClick({'data-action':'quiz-type','data-qtype':'menu'})")
    cur = qj("__emh.state.quiz.current")
    fr_menus = {x["id"]: x for x in data["FR"]["menus"]}
    check(cur["kind"] == "menu" and cur["id"] in fr_menus, "FR menu quiz id wrong: " + str(cur["id"]))
    check(len(cur["options"]) == 4 and len({o["id"] for o in cur["options"]}) == 4, "FR menu quiz options wrong")
    qh = q("document.getElementById('view-quiz').innerHTML")
    check(cur["hanzi"] in qh and qh.count('data-action="answer"') == 4, "FR menu quiz html wrong")
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % cur["correctIndex"])
    qh = q("document.getElementById('view-quiz').innerHTML")
    check("정답입니다!" in qh and "quizBreakdown" in qh, "FR menu quiz feedback wrong")
    for tk in fr_menus[cur["id"]]["tokens"]:
        check(tk["h"] in qh and tk["ko"] in qh, "FR breakdown missing " + tk["h"])
    check(qj("__emh.state.quiz.allStats.FR")["score"] == 1, "FR quiz stats not updated")
    q("__dispatchClick({'data-action':'quiz-type','data-qtype':'word'})")
    curw = qj("__emh.state.quiz.current")
    fr_words = {x["id"]: x for x in data["FR"]["words"]}
    check(curw["kind"] == "word" and curw["id"] in fr_words, "FR word quiz id wrong")
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % curw["correctIndex"])
    qh = q("document.getElementById('view-quiz').innerHTML")
    check("정답입니다!" in qh and "quizBreakdown" not in qh, "FR word quiz feedback wrong")
    check(fr_words[curw["id"]]["pinyin"] in qh and fr_words[curw["id"]]["hangul"] in qh,
          "FR word feedback reading missing")
    q("__emh.playAudio('ex_fr_grille_2')")
    check(qj("__bridgeCalls")[-1] == ["play", "ex_fr_grille_2"], "FR example audio not played")
    q("__emh.playAudio('ex_fr_../evil')")
    check(qj("__bridgeCalls")[-1] == ["play", "ex_fr_grille_2"], "FR traversal id sent to bridge")
    q("__dispatchClick({'data-action':'quiz-type','data-qtype':'menu'})")
    q("__dispatchClick({'data-action':'tab','data-tab':'learn'})")

    # --- 3. learn flow (GB) ---
    q("__dispatchClick({'data-action':'country','data-code':'GB'})")
    q("__dispatchClick({'data-action':'next'})")
    check(qj("__emh.state.learn.pos") == 1, "next failed")
    check("gb_fried" == qj("__emh.state.learn.order")[1], "GB order wrong at 1")
    check(">2 / 20<" in q("document.getElementById('view-learn').innerHTML"), "progress not 2/20")
    q("__dispatchClick({'data-action':'prev'})")
    q("__dispatchClick({'data-action':'prev'})")
    check(qj("__emh.state.learn.pos") == 19, "prev wrap failed")
    q("__dispatchClick({'data-action':'next'})")
    check(qj("__emh.state.learn.pos") == 0, "next wrap failed")
    before = qj("__emh.state.learn.order")
    q("__dispatchClick({'data-action':'shuffle'})")
    after = qj("__emh.state.learn.order")
    check(sorted(after) == sorted(before) and after[0] != before[0], "shuffle wrong")
    q("__emh.state.learn.order = []; __emh.state.learn.pos = 0; __emh.render();")
    check(qj("__emh.state.learn.order") == [w["id"] for w in data["GB"]["words"]], "order restore failed")
    lh = q("document.getElementById('view-learn').innerHTML")
    check(lh.count('data-action="learn-cat"') == 6, "GB category chips != 6")
    q("__dispatchClick({'data-action':'learn-cat','data-cat':'cook'})")
    check(len(qj("__emh.state.learn.order")) == 4, "GB cook cat != 4")
    q("__dispatchClick({'data-action':'learn-cat','data-cat':'all'})")
    q("__dispatchClick({'data-action':'memorize'})")
    check(qj("__emh.state.memorized.gb_roasted") is True, "memorize not set")
    check(json.loads(q("__store['emh_memorized']")).get("gb_roasted") is True, "memorize not saved")
    check("✓ 암기됨" in q("document.getElementById('view-learn').innerHTML"), "memorized label missing")
    q("__dispatchClick({'data-action':'memorize'})")
    check("gb_roasted" not in qj("__emh.state.memorized"), "memorize untoggle failed")

    # --- 4. 4 language switches across DE ---
    q("__dispatchClick({'data-action':'country','data-code':'DE'})")
    q("__dispatchClick({'data-action':'lang','data-lang':'en'})")
    check(q("document.getElementById('appTitle').textContent") == "Europe Menu Study", "EN title wrong")
    check(q("document.getElementById('tabLearn').textContent") == "Learn", "EN tab wrong")
    check(q("document.getElementById('tabList').textContent") == "List", "EN tab list wrong")
    lh = q("document.getElementById('view-learn').innerHTML")
    check("fried / roasted" in lh and "Play pronunciation" in lh and "Popular dishes with this word" in lh,
          "EN learn text missing")
    check("게브라텐" not in lh, "Korean leaked into EN view")
    check("Germany" in q("document.getElementById('countryBar').innerHTML"), "EN country name missing")
    check(q("__store['emh_lang']") == "en" and q("document.documentElement.lang") == "en", "EN lang not stored")

    q("__dispatchClick({'data-action':'lang','data-lang':'ja'})")
    check(q("document.getElementById('appTitle').textContent") == "ヨーロッパ料理メニュー学習", "JA title wrong")
    lh = q("document.getElementById('view-learn').innerHTML")
    check("焼いた・炒めた" in lh and "発音を聞く" in lh, "JA learn text missing")
    check("ドイツ" in q("document.getElementById('countryBar').innerHTML"), "JA country name missing")
    check(q("document.getElementById('tabQuiz').textContent") == "クイズ", "JA tab wrong")

    q("__dispatchClick({'data-action':'lang','data-lang':'zh'})")
    check(q("document.getElementById('appTitle').textContent") == "欧洲菜单学习", "ZH title wrong")
    check(q("document.getElementById('tabLearn').textContent") == "学习", "ZH tab wrong")
    lh = q("document.getElementById('view-learn').innerHTML")
    check("煎烤的" in lh and "听发音" in lh, "ZH learn text missing")
    check("德国" in q("document.getElementById('countryBar').innerHTML"), "ZH country name missing")

    q("__dispatchClick({'data-action':'lang','data-lang':'ko'})")
    check(q("document.getElementById('appTitle').textContent") == "유럽메뉴학습", "KO restore failed")

    # --- 5. I18N parity (4 languages) ---
    i18n = qj("__emh.I18N")
    check(set(i18n.keys()) == {"ko", "en", "ja", "zh"}, "I18N langs wrong")

    def flat(d, prefix=""):
        out = {}
        for k, v in d.items():
            key = prefix + "." + k if prefix else k
            if isinstance(v, dict):
                out.update(flat(v, key))
            else:
                out[key] = v
        return out
    flats = {l: flat(i18n[l]) for l in ("ko", "en", "ja", "zh")}
    ks = set(flats["ko"])
    for l in ("en", "ja", "zh"):
        check(set(flats[l]) == ks, "I18N %s key set differs: %s" % (l, (ks ^ set(flats[l]))))
        empty = [k for k, v in flats[l].items() if not isinstance(v, str) or not v.strip()]
        check(not empty, "%s empty i18n keys: %s" % (l, empty))
    for l in ("ko", "en", "ja", "zh"):
        check("{a}" in flats[l]["learn.memorizedCount"] and "{n}" in flats[l]["learn.memorizedCount"],
              "placeholder missing " + l)

    # --- 6. quiz: menu (DE ko) + per-country stats ---
    q("__dispatchClick({'data-action':'tab','data-tab':'quiz'})")
    check(q("document.getElementById('view-quiz').classList.contains('hidden')") is False, "quiz not shown")
    check(q("document.getElementById('view-learn').classList.contains('hidden')") is True, "learn not hidden")
    cur = qj("__emh.state.quiz.current")
    check(cur["kind"] == "menu" and len(cur["options"]) == 4, "menu quiz options wrong")
    ids = [o["id"] for o in cur["options"]]
    check(len(set(ids)) == 4 and cur["id"] in ids, "menu options not unique")
    check(cur["correctIndex"] == ids.index(cur["id"]), "correctIndex mismatch")
    qh = q("document.getElementById('view-quiz').innerHTML")
    check(cur["hanzi"] in qh and qh.count('data-action="answer"') == 4, "quiz html wrong")
    check(('data-audio-id="%s"' % cur["id"]) in qh, "quiz audio id missing")
    check("이 메뉴는 어떤 음식일까요?" in qh, "menu prompt missing")
    de_menus = {x["id"]: x for x in data["DE"]["menus"]}
    for oid in ids:
        check(de_menus[oid]["ko"] in qh, "option text missing " + oid)
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % cur["correctIndex"])
    st = qj("__emh.state.quiz.allStats.DE")
    check(st == {"total": 1, "score": 1, "streak": 1, "bestStreak": 1}, "DE stats wrong: %s" % st)
    qh = q("document.getElementById('view-quiz').innerHTML")
    check("정답입니다!" in qh and 'class="opt correct"' in qh and "quizBreakdown" in qh, "correct feedback wrong")
    for tk in de_menus[cur["id"]]["tokens"]:
        check(tk["h"] in qh and tk["ko"] in qh, "DE breakdown missing " + tk["h"])
    saved = json.loads(q("__store['emh_quiz_stats']"))
    check(saved["DE"] == st, "DE stats not saved")
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % ((cur["correctIndex"] + 1) % 4))
    check(qj("__emh.state.quiz.allStats.DE")["total"] == 1, "double answer counted")
    q("__dispatchClick({'data-action':'quiz-next'})")
    cur2 = qj("__emh.state.quiz.current")
    check(cur2["answered"] is False and cur2["id"] != cur["id"], "next question wrong")
    wrong = (cur2["correctIndex"] + 1) % 4
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % wrong)
    st2 = qj("__emh.state.quiz.allStats.DE")
    check(st2["total"] == 2 and st2["score"] == 1 and st2["streak"] == 0 and st2["bestStreak"] == 1,
          "wrong stats wrong: %s" % st2)
    qh = q("document.getElementById('view-quiz').innerHTML")
    check("아쉬워요!" in qh and 'class="opt wrong"' in qh and 'class="opt correct"' in qh, "wrong feedback wrong")
    q("__dispatchClick({'data-action':'lang','data-lang':'zh'})")
    qh = q("document.getElementById('view-quiz').innerHTML")
    check("这是什么菜？" in qh and "猜菜名" in qh and "很可惜！" in qh, "zh quiz strings missing")
    check(de_menus[cur2["id"]]["zh"] in qh, "zh option/meaning missing")
    for tk in de_menus[cur2["id"]]["tokens"]:
        check(tk["zh"] in qh, "zh breakdown missing " + tk["h"])
    q("__dispatchClick({'data-action':'lang','data-lang':'ko'})")

    # per-country stats: switch to IT -> zero stats; answer -> IT only
    q("__dispatchClick({'data-action':'country','data-code':'IT'})")
    check(qj("__emh.state.quiz.allStats.IT") == {"total": 0, "score": 0, "streak": 0, "bestStreak": 0}, "IT stats not zero")
    check(qj("__emh.state.quiz.allStats.DE")["total"] == 2, "DE stats lost after country switch")
    curi = qj("__emh.state.quiz.current")
    check(curi["id"] in [x["id"] for x in data["IT"]["menus"]], "IT menu quiz id wrong: " + curi["id"])
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % curi["correctIndex"])
    check(qj("__emh.state.quiz.allStats.IT")["score"] == 1, "IT stats not updated")
    check(qj("__emh.state.quiz.allStats.DE")["total"] == 2, "DE stats changed on IT answer")

    # --- 7. word quiz ---
    q("__dispatchClick({'data-action':'quiz-type','data-qtype':'word'})")
    curw = qj("__emh.state.quiz.current")
    check(curw["kind"] == "word", "word quiz kind wrong")
    check(len(curw["options"]) == 4, "word quiz options != 4")
    itw = {x["id"]: x for x in data["IT"]["words"]}
    check(curw["id"] in itw, "word quiz id not IT word")
    qh = q("document.getElementById('view-quiz').innerHTML")
    check("이 단어의 뜻은 무엇일까요?" in qh, "word prompt missing")
    for o in curw["options"]:
        check(itw[o["id"]]["ko"] in qh, "word option meaning missing " + o["id"])
    q("__dispatchClick({'data-action':'answer','data-index':%d})" % curw["correctIndex"])
    qh = q("document.getElementById('view-quiz').innerHTML")
    check("정답입니다!" in qh and "quizBreakdown" not in qh, "word feedback wrong")
    check(itw[curw["id"]]["pinyin"] in qh and itw[curw["id"]]["hangul"] in qh, "word feedback reading missing")

    # --- 8. mix alternates menu/word ---
    q("__dispatchClick({'data-action':'quiz-type','data-qtype':'mix'})")
    kinds = [qj("__emh.state.quiz.current")["kind"]]
    for _ in range(5):
        q("__dispatchClick({'data-action':'quiz-next'})")
        kinds.append(qj("__emh.state.quiz.current")["kind"])
    check(set(kinds) == {"menu", "word"}, "mix kinds wrong: %s" % kinds)
    check(all(kinds[i] != kinds[i + 1] for i in range(len(kinds) - 1)), "mix not alternating: %s" % kinds)

    # --- 9. reset stats (two-step, per country) ---
    q("__dispatchClick({'data-action':'reset-stats'})")
    check(q("__emh.state.quiz.resetArmed") is True, "reset not armed")
    check("한 번 더" in q("document.getElementById('view-quiz').innerHTML"), "reset confirm text missing")
    q("__dispatchClick({'data-action':'reset-stats'})")
    check(qj("__emh.state.quiz.allStats.IT")["total"] == 0, "IT reset failed")
    check(qj("__emh.state.quiz.allStats.DE")["total"] == 2, "DE stats should survive IT reset")

    # --- 10. list/search across languages ---
    q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
    check(q("document.getElementById('view-list').classList.contains('hidden')") is False, "list not shown")
    lh = q("document.getElementById('view-list').innerHTML")
    check(lh.count('data-action="install"') == 1, "install button missing")
    check("listSearch" in lh, "search input missing")
    rr = q("document.getElementById('listResults').innerHTML")
    check(rr.count('data-action="list-word"') == 20, "IT words list != 20")

    def search(val, sub=None):
        if sub:
            q("__dispatchClick({'data-action':'list-sub','data-sub':%s})" % json.dumps(sub))
        q("__dispatchInput('listSearch', %s)" % json.dumps(val))
        return q("document.getElementById('listResults').innerHTML")

    # IT: native / hangul / reading(IPA) / ko / en / zh
    r = search("tiramisù", "menus")
    check("Tiramisù" in r, "search IT native 'tiramisù' failed")
    r = search("tiramisu", "menus")
    check("Tiramisù" in r, "search IT folded 'tiramisu' failed")
    r = search("돌체", "words")
    check("dolce" in r, "search hangul '돌체' failed")
    r = search("espresso coffee", "words")
    check("caffè" in r, "search en 'espresso coffee' failed")
    r = search("매운", "words")
    check("piccante" in r, "search ko '매운' failed")
    r = search("奶油般浓醇", "words")
    check("cremoso" in r, "search zh failed")
    r = search("zzzzzz-nomatch", "menus")
    check("listEmpty" in r and "검색 결과가 없습니다" in r, "no results state wrong")

    # FR: folded ligature search (boeuf -> bœuf), multi-term, IPA
    q("__dispatchClick({'data-action':'country','data-code':'FR'})")
    q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
    r = search("boeuf", "words")
    check("bœuf" in r, "FR folded 'boeuf' search failed")
    r = search("fromage", "words")
    check("fromage" in r, "FR native word search failed")
    r = search("onion soup", "menus")
    check("oignon" in r and "data-audio-id=\"fr_soupe_oignon\"" in r, "FR multi-term menu search failed")
    r = search("양파 수프", "menus")
    check("data-audio-id=\"fr_soupe_oignon\"" in r, "FR ko menu search failed")
    r = search("수프 아 로뇽", "menus")
    check("data-audio-id=\"fr_soupe_oignon\"" in r, "FR hangul menu search failed")
    r = search("ɡʁi.je", "words")
    check("grillé" in r, "FR IPA reading search failed")
    r = search("zzzz-fr-nomatch", "menus")
    check("listEmpty" in r, "FR nonsense menu search should be empty")

    # CZ: diacritic folding
    q("__dispatchClick({'data-action':'country','data-code':'CZ'})")
    q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
    r = search("svickova", "menus")
    check("Svíčková na smetaně" in r, "CZ folded 'svickova' menu search failed")
    r = search("rizek", "menus")
    check("Smažený řízek" in r, "CZ folded 'rizek' menu search failed")
    r = search("cesnecka", "menus")
    check("Česnečka" in r, "CZ folded 'cesnecka' menu search failed")
    r = search("knedliky", "menus")
    check("Ovocné knedlíky" in r, "CZ folded 'knedliky' menu search failed")
    r = search("pivo", "words")
    check("pivo" in r, "CZ word search failed")

    # HR: diacritic folding
    q("__dispatchClick({'data-action':'country','data-code':'HR'})")
    q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
    r = search("cevapi", "menus")
    check("Ćevapi" in r, "HR folded 'cevapi' menu search failed")
    r = search("skampi", "menus")
    check("Škampi na buzaru" in r, "HR folded 'skampi' menu search failed")
    r = search("strukli", "menus")
    check("Štrukli" in r, "HR folded 'strukli' menu search failed")
    r = search("rozata", "menus")
    check("Rožata" in r, "HR folded 'rozata' menu search failed")

    # DE: umlaut + eszett folding
    q("__dispatchClick({'data-action':'country','data-code':'DE'})")
    q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
    r = search("suss", "words")
    check("süß" in r, "DE folded 'suss' word search failed")
    r = search("süß", "words")
    check("süß" in r, "DE native 'süß' word search failed")
    r = search("kasespatzle", "menus")
    check("Käsespätzle" in r, "DE folded 'kasespatzle' menu search failed")
    r = search("zzzz-de-nomatch", "menus")
    check("listEmpty" in r, "DE nonsense menu search should be empty")

    # list tap -> jump to learn + play audio ; tap menu -> play audio
    q("__dispatchClick({'data-action':'country','data-code':'ES'})")
    q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
    q("__emh.setListSub('words'); __emh.setListQuery('to'); __emh.setListQuery('tomate')")
    q("__dispatchClick({'data-action':'list-word','data-id':'es_tomate'})")
    check(q("__emh.state.tab") == "learn", "jump to learn failed")
    check(q("__emh.state.country") == "ES" and
          qj("__emh.state.learn.order")[qj("__emh.state.learn.pos")] == "es_tomate", "jump word wrong")
    check(["play", "es_tomate"] in qj("__bridgeCalls"), "jump did not play audio")
    lh = q("document.getElementById('view-learn').innerHTML")
    check("토마테" in lh and "토마토" in lh, "ES flashcard content wrong")
    q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
    q("__dispatchClick({'data-action':'list-menu','data-id':'es_paella'})")
    check(["play", "es_paella"] in qj("__bridgeCalls"), "list menu tap did not play")

    # --- 11. audio bridge whitelist + path traversal ---
    q("__emh.state.audio.playingId = null;")
    n0 = qj("__bridgeCalls.length")
    for bad in ["../secret", "fr_grille/../../x", "FR_GRILLE", "fr grille", "a.b", "", "a" * 65,
                "fr_grille.mp4", "한글"]:
        q("__emh.playAudio(%s)" % json.dumps(bad))
    calls = qj("__bridgeCalls")
    check(len(calls) == n0, "invalid audio ids reached the bridge: %s" % calls[n0:])
    check(q("__emh.state.audio.playingId") is None, "playingId should stay null for invalid id")
    q("__emh.playAudio('fr_grille')")
    check(qj("__bridgeCalls")[-1] == ["play", "fr_grille"], "valid id not sent to bridge")
    q("window.onAudioState('ended', 'fr_grille')")
    check(q("__emh.state.audio.playingId") is None, "onAudioState ended did not clear")
    q("__emh.playAudio('bad_id_traversal_../../')")
    check(qj("__bridgeCalls")[-1] == ["play", "fr_grille"], "traversal id sent to bridge")

    # --- 12. PWA install note in 4 languages ---
    q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
    q("__dispatchClick({'data-action':'install'})")
    check(q("__emh.state.ui.showInstall") is True, "install note not shown")
    lh = q("document.getElementById('view-list').innerHTML")
    check("홈 화면에 추가" in lh and "아이폰(iPhone)" in lh and "안드로이드(Chrome)" in lh, "ko install note missing")
    for lang, must in (("en", "Add to home screen"), ("ja", "ホーム画面に追加"), ("zh", "添加到主屏幕")):
        q("__emh.setLang(%s)" % json.dumps(lang))
        q("__dispatchClick({'data-action':'tab','data-tab':'list'})")
        lh = q("document.getElementById('view-list').innerHTML")
        check(must in lh and "installNote" in lh, "%s install note missing" % lang)
    q("__emh.setLang('ko')")
    q("__dispatchClick({'data-action':'install-close'})")
    check(q("__emh.state.ui.showInstall") is False, "install note not closed")

    # --- 13. back handling + bridge stop ---
    q("__dispatchClick({'data-action':'tab','data-tab':'quiz'})")
    check(q("window.handleBack()") is True and q("__emh.state.tab") == "learn", "back from quiz failed")
    q("__emh.playAudio('fr_grille')")
    check(q("window.handleBack()") is False, "back from learn should exit")
    check(qj("__bridgeCalls")[-1] == ["stop"], "stop not sent to bridge on exit")

    # --- 14. persistence across reload ---
    ctx2 = make_ctx(preload={"emh_lang": "ja", "emh_country": "CZ",
                             "emh_memorized": json.dumps({"cz_pivo": True}),
                             "emh_quiz_stats": json.dumps({"CZ": {"total": 5, "score": 4, "streak": 2, "bestStreak": 3}})},
                    with_bridge=False)
    q2 = lambda js: ctx2.eval(js)
    check(q2("document.getElementById('appTitle').textContent") == "ヨーロッパ料理メニュー学習", "reload lang not restored")
    check(q2("__emh.state.country") == "CZ", "reload country not restored")
    check(q2("__emh.state.memorized.cz_pivo") is True, "reload memorized not restored")
    lh2 = q2("document.getElementById('view-learn').innerHTML")
    check("grilovaný" in lh2 and "覚えた 1 / 20" in lh2, "reload flashcard wrong")
    q2("__emh.jumpToWord('cz_pivo')")
    lh2 = q2("document.getElementById('view-learn').innerHTML")
    check("pivo" in lh2 and "✓ 覚えた" in lh2, "reload memorized card wrong")
    q2("__emh.setListQuery('')")
    q2("__emh.setTab('learn'); __emh.playAudio('cz_pivo')")
    check(q2("__played[__played.length-1]") == "audio/cz_pivo.mp4", "web audio fallback src wrong")
    q2("__emh.playAudio('../evil')")
    check(q2("__played[__played.length-1]") == "audio/cz_pivo.mp4", "web audio fallback loaded invalid id")

    if errors:
        print("\n%d TEST FAILURE(S)" % len(errors))
        sys.exit(1)
    print("ALL JS TESTS PASSED")


if __name__ == "__main__":
    main()
