// "Scroll for more" sticker. build.py adds this script to every page.
//
// Several sections are scroll-linked (pinned panels that animate as you scroll), so a visitor can
// land on a still frame and think that's the whole page. The sticker shows at the bottom of the
// screen when someone stops scrolling with more page still below them, and hides as soon as they
// scroll again. It stops for good near the bottom of the page. Tapping it scrolls one screen down.
(function () {
  "use strict";

  var FIRST_DELAY = 3500; // ms before the first nudge if the visitor hasn't scrolled yet
  var IDLE_DELAY = 6000;  // ms of no scrolling before it comes back
  var END_MARGIN = 1.15;  // stop for good once within this many screens of the bottom

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var css =
    ".hs-cue{position:fixed;left:50%;bottom:22px;z-index:2147483000;display:flex;align-items:center;gap:8px;" +
    "padding:9px 16px 7px;border:2.5px solid #171513;border-radius:999px;background:#faf6ee;color:#171513;" +
    "box-shadow:3px 3px 0 #171513;font:400 15px/1 \"Lilita One\",\"LO Fallback\",Impact,sans-serif;" +
    "letter-spacing:.02em;text-transform:uppercase;cursor:pointer;opacity:0;pointer-events:none;" +
    "transform:translate(-50%,14px);transition:opacity .35s ease,transform .35s ease;-webkit-tap-highlight-color:transparent}" +
    ".hs-cue.on{opacity:1;pointer-events:auto;transform:translate(-50%,0)}" +
    ".hs-cue svg{width:15px;height:15px;flex:none;fill:none;stroke:currentColor;stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}" +
    ".hs-cue.on.bob svg{animation:hsCueBob 1.4s ease-in-out infinite}" +
    "@keyframes hsCueBob{0%,100%{transform:translateY(-2px)}50%{transform:translateY(3px)}}" +
    "@media (max-width:600px){.hs-cue{bottom:16px;font-size:14px;padding:8px 14px 6px}}" +
    "@media print{.hs-cue{display:none}}";

  var cue, timer, done = false, lastY = 0;

  function screens() { return window.innerHeight || document.documentElement.clientHeight; }
  function left() {
    var doc = document.documentElement;
    return Math.max(doc.scrollHeight, document.body.scrollHeight) - (window.scrollY + screens());
  }
  function nearEnd() { return left() < screens() * END_MARGIN; }

  // Don't cover a form someone is typing into.
  function typing() {
    var a = document.activeElement;
    return a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName);
  }

  // Never sit on top of something clickable (the homepage's Send button sits right where the sticker goes).
  function blocksSomething() {
    var r = cue.getBoundingClientRect();
    var pts = [[r.left + 4, r.top + r.height / 2], [r.left + r.width / 2, r.top + r.height / 2],
               [r.right - 4, r.top + r.height / 2], [r.left + r.width / 2, r.top + 3], [r.left + r.width / 2, r.bottom - 3]];
    for (var i = 0; i < pts.length; i++) {
      var els = document.elementsFromPoint ? document.elementsFromPoint(pts[i][0], pts[i][1]) : [];
      for (var j = 0; j < els.length; j++) {
        if (els[j] === cue || cue.contains(els[j])) continue;
        if (els[j].closest && els[j].closest("a[href],button,input,textarea,select,[role=button]")) return true;
      }
    }
    return false;
  }

  function show() {
    if (done || nearEnd() || typing() || document.hidden) return;
    if (blocksSomething()) { schedule(IDLE_DELAY); return; }
    cue.classList.add("on");
  }
  function hide() { cue.classList.remove("on"); }

  function schedule(ms) {
    clearTimeout(timer);
    timer = setTimeout(show, ms);
  }

  function onScroll() {
    var y = window.scrollY;
    if (Math.abs(y - lastY) < 4) return;
    lastY = y;
    hide();
    if (nearEnd()) { done = true; clearTimeout(timer); return; }
    schedule(IDLE_DELAY);
  }

  function track(name) {
    try { if (window.gtag) window.gtag("event", name, { page_path: location.pathname }); } catch (e) { /* analytics blocked */ }
    try { if (window.clarity) window.clarity("event", name); } catch (e) { /* analytics blocked */ }
  }

  function start() {
    if (!document.body || nearEnd()) return; // short page: nothing to nudge towards
    var style = document.createElement("style");
    style.textContent = css;
    document.head.appendChild(style);

    cue = document.createElement("button");
    cue.type = "button";
    cue.className = "hs-cue" + (reduceMotion ? "" : " bob");
    cue.setAttribute("aria-label", "Scroll down for more");
    cue.innerHTML = "Scroll for more" +
      '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.5v10M3.5 8.5 8 13l4.5-4.5"/></svg>';
    cue.addEventListener("click", function () {
      track("scroll_cue_click");
      hide();
      window.scrollBy({ top: Math.round(screens() * 0.85), behavior: reduceMotion ? "auto" : "smooth" });
    });
    document.body.appendChild(cue);

    lastY = window.scrollY;
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("focusin", function () { if (typing()) hide(); });
    schedule(FIRST_DELAY);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
