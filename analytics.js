// Site analytics: Google Analytics 4 (visitors, where they came from, clicks, audit requests)
// and Microsoft Clarity (click heatmaps, scroll maps, session recordings). build.py adds this
// script to every page. It only runs on hanisiraj.com, so local previews send nothing.
//
// Leave your own visits out: open https://hanisiraj.com/?notrack once on each browser and phone
// you use. https://hanisiraj.com/?track switches that browser back on.
//
// Personal links: https://hanisiraj.com/?ref=canva shows in GA4 as source "canva", medium
// "ref-link" (Reports > Acquisition > Traffic acquisition), and in Clarity as the tag ref = canva.
(function () {
  "use strict";

  var GA_ID = "G-MDDBT61GXT";
  var CLARITY_ID = "zx22hcjow5";
  var HOSTS = ["hanisiraj.com", "www.hanisiraj.com"];
  var OPT_OUT_KEY = "hs-notrack";
  var REF_KEY = "hs-ref";

  var params = new URLSearchParams(location.search);

  function read(store, key) { try { return window[store].getItem(key); } catch (e) { return null; } }
  function write(store, key, value) {
    try {
      if (value === null) window[store].removeItem(key); else window[store].setItem(key, value);
    } catch (e) { /* storage blocked: tracking still works, the setting just isn't remembered */ }
  }

  function notice(text) {
    var style = document.createElement("style");
    style.textContent = ".hs-an-note{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:2147483647;" +
      "background:#1d1d1f;color:#fff;font:600 14px/1.3 system-ui,sans-serif;padding:10px 16px;border-radius:999px;" +
      "box-shadow:0 6px 24px rgba(0,0,0,.25)}";
    var note = document.createElement("div");
    note.className = "hs-an-note";
    note.textContent = text;
    function show() {
      document.head.appendChild(style);
      document.body.appendChild(note);
      setTimeout(function () { note.remove(); style.remove(); }, 4000);
    }
    if (document.body) show(); else document.addEventListener("DOMContentLoaded", show);
  }

  if (params.has("notrack")) { write("localStorage", OPT_OUT_KEY, "1"); notice("Analytics off for this browser"); }
  if (params.has("track")) { write("localStorage", OPT_OUT_KEY, null); notice("Analytics back on for this browser"); }
  if (read("localStorage", OPT_OUT_KEY) || HOSTS.indexOf(location.hostname) === -1) return;

  // ---- where the visit came from ----------------------------------------------------------
  var refInUrl = (params.get("ref") || "").toLowerCase().replace(/[^a-z0-9_-]/g, "").slice(0, 40);
  if (refInUrl) write("sessionStorage", REF_KEY, refInUrl);
  var ref = refInUrl || read("sessionStorage", REF_KEY) || "";

  // A ?ref= link becomes a campaign GA4 understands, unless the link already carries UTM tags.
  var landing = null;
  if (refInUrl && !params.has("utm_source")) {
    var tagged = new URL(location.href);
    tagged.searchParams.set("utm_source", refInUrl);
    tagged.searchParams.set("utm_medium", "ref-link");
    tagged.searchParams.set("utm_campaign", "personal-link");
    landing = tagged.href;
  }

  // ---- what page this is -----------------------------------------------------------------
  var path = location.pathname.replace(/index\.html$/, "");
  var caseMatch = path.match(/\/case-studies\/([^/]+)/);
  var pageType = caseMatch ? "case_study" : /^\/emails/.test(path) ? "emails" : /^\/ai/.test(path) ? "ai" : "home";
  var caseStudy = caseMatch ? caseMatch[1] : "";

  // ---- load Google Analytics 4 -----------------------------------------------------------
  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  window.gtag = window.gtag || gtag;
  gtag("js", new Date());
  if (ref) gtag("set", "user_properties", { ref: ref });
  var config = { page_type: pageType };
  if (caseStudy) config.case_study = caseStudy;
  if (landing) config.page_location = landing;
  gtag("config", GA_ID, config);

  function load(src) {
    var s = document.createElement("script");
    s.async = true;
    s.src = src;
    document.head.appendChild(s);
  }
  load("https://www.googletagmanager.com/gtag/js?id=" + GA_ID);

  // ---- load Microsoft Clarity ------------------------------------------------------------
  window.clarity = window.clarity || function () { (window.clarity.q = window.clarity.q || []).push(arguments); };
  load("https://www.clarity.ms/tag/" + CLARITY_ID);
  window.clarity("set", "page_type", pageType);
  if (ref) window.clarity("set", "ref", ref);

  // ---- events -----------------------------------------------------------------------------
  function track(name, data) {
    data = data || {};
    data.page_type = pageType;
    if (caseStudy && !data.case_study) data.case_study = caseStudy;
    gtag("event", name, data);
    window.clarity("event", name);
  }

  // Where on the page something sits, in plain names (top nav, opener, case studies, ...).
  // Homepage sections by id; case-study sections by their heading id (h-res, h-pb, ...).
  var SECTIONS = {
    s1: "opener", s2: "brands", s3: "acoustik_attak_video", s4: "ai", s5: "emails",
    s7: "blk_grn_video", s8: "case_studies", audit: "audit_form",
    "h-res": "result", "h-pb": "playbooks", "h-me": "contact"
  };
  function placeOf(el) {
    var box = el.closest("header, footer, section, .lbx");
    if (!box) return "page";
    if (box.classList.contains("lbx")) return "email_reader";
    if (box.tagName === "HEADER") return "top_nav";
    if (box.tagName === "FOOTER") return "footer";
    var key = box.id || box.getAttribute("aria-labelledby") || box.className.split(" ")[0] || "section";
    return SECTIONS[key] || key.replace(/^h-/, "");
  }
  function textOf(el) {
    return (el.getAttribute("aria-label") || el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 100);
  }

  function linkClick(a) {
    var href = a.getAttribute("href") || "";
    var where = placeOf(a);
    if (/^mailto:/i.test(href)) return track("email_click", { link_location: where });
    if (/linkedin\.com/i.test(href)) return track("linkedin_click", { link_location: where });
    if (/\.pdf(\?|#|$)/i.test(href)) return track("cv_open", { link_location: where });
    if (/#audit$/.test(href)) return track("audit_cta_click", { link_location: where });
    var url;
    try { url = new URL(a.href); } catch (e) { return; }
    if (url.hostname !== location.hostname) {
      return track("outbound_click", { link_location: where, link_url: url.href, link_text: textOf(a) });
    }
    var target = url.pathname.match(/\/case-studies\/([^/]+)/);
    if (target && target[1] !== caseStudy) {
      return track("case_study_click", { link_location: where, case_study: target[1] });
    }
    if (url.pathname !== location.pathname) {
      track("nav_click", { link_location: where, link_url: url.pathname, link_text: textOf(a) });
    }
  }

  function buttonClick(b) {
    if (b.id === "send") return track("opener_send");
    if (b.id === "play" || b.id === "play2" || b.classList.contains("btplay")) {
      return track("video_play", { video: textOf(b), link_location: placeOf(b) });
    }
    if (b.classList.contains("ebtn")) return track("email_open", { email: textOf(b), link_location: placeOf(b) });
  }

  // Capture phase, so a click is counted even when the page's own handler stops it.
  document.addEventListener("click", function (e) {
    var el = e.target;
    if (!el || !el.closest) return;
    var a = el.closest("a[href]");
    if (a) return linkClick(a);
    var b = el.closest("button");
    if (b) return buttonClick(b);
    var shot = el.closest(".eml .shot");
    if (shot) {
      var fig = shot.closest(".eml");
      track("email_open", { email: fig.getAttribute("data-b") || "", link_location: placeOf(fig) });
    }
  }, true);

  function whenReady(fn) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn); else fn();
  }

  whenReady(function () {
    // The free audit form: started, failed (and why), sent.
    var form = document.getElementById("auditForm");
    var status = document.getElementById("auditStatus");
    if (form) {
      var started = false;
      form.addEventListener("focusin", function () {
        if (started) return;
        started = true;
        track("audit_form_start");
      });
    }
    if (status && window.MutationObserver) {
      var lastState = "";
      new MutationObserver(function () {
        var cls = status.className, text = status.textContent || "", state = "";
        if (/\bok\b/.test(cls)) state = "sent";
        else if (/\berr\b/.test(cls)) {
          state = /store URL/i.test(text) ? "missing_store_url" : /work email/i.test(text) ? "bad_email" : "send_failed";
        }
        if (!state || state === lastState) return;
        lastState = state;
        if (state === "sent") track("generate_lead", { form: "free_audit" });
        else track("audit_form_error", { reason: state });
      }).observe(status, { attributes: true, childList: true, characterData: true, subtree: true });
    }

    // Which sections people actually reach (a section counts once its top passes mid-screen).
    if ("IntersectionObserver" in window) {
      var seen = {};
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (!en.isIntersecting) return;
          var name = placeOf(en.target);
          io.unobserve(en.target);
          if (seen[name]) return;
          seen[name] = true;
          track("section_view", { section: name });
        });
      }, { rootMargin: "0px 0px -50% 0px" });
      [].forEach.call(document.querySelectorAll("section[id], section[aria-labelledby]"), function (s) { io.observe(s); });
    }

    // How far down each page people scroll.
    var marks = [25, 50, 75, 100], hit = {}, ticking = false;
    function checkDepth() {
      ticking = false;
      var doc = document.documentElement;
      var max = doc.scrollHeight - window.innerHeight;
      var pct = max > 0 ? (window.scrollY / max) * 100 : 100;
      marks.forEach(function (m) {
        if (pct >= m - 1 && !hit[m]) { hit[m] = true; track("scroll_depth", { percent: m }); }
      });
    }
    window.addEventListener("scroll", function () {
      if (!ticking) { ticking = true; requestAnimationFrame(checkDepth); }
    }, { passive: true });
  });
})();
