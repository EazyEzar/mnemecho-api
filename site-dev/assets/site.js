// mnemecho.com: carry a short link's source, remember the language a visitor picks, and run the status check.
(function () {
  "use strict";

  // Phase 223: a visit from a post's short link (mnemecho.com/ig lands on /en/?s=ig)
  // carries s and c on to the app, the account site and this site's own pages, so a
  // sign up after a look at Pricing still knows where it came from. Nothing is stored.
  var keep = [];
  var query = new URLSearchParams(location.search);
  ["s", "c", "utm_source", "utm_campaign"].forEach(function (key) {
    var value = query.get(key);
    if (value && /^[A-Za-z0-9_-]{1,40}$/.test(value)) keep.push([key, value]);
  });
  if (keep.length) {
    document.querySelectorAll("a[href]").forEach(function (link) {
      var url;
      try { url = new URL(link.getAttribute("href"), location.href); } catch (e) { return; }
      var ours = url.hostname === location.hostname || url.hostname === "mnemecho.com" ||
        /\.mnemecho\.com$/.test(url.hostname);
      if (!ours || !/^https?:$/.test(url.protocol)) return;
      if (url.hostname === location.hostname && url.pathname === location.pathname && url.hash) return;
      keep.forEach(function (pair) {
        if (!url.searchParams.has(pair[0])) url.searchParams.set(pair[0], pair[1]);
      });
      link.setAttribute("href", url.toString());
    });
  }

  document.querySelectorAll("a[data-lang]").forEach(function (link) {
    link.addEventListener("click", function () {
      try { localStorage.setItem("lang", link.getAttribute("data-lang")); } catch (e) {}
    });
  });

  var box = document.querySelector("[data-status-url]");
  if (!box) return;
  var dot = box.querySelector(".dot");
  var text = box.querySelector("[data-status-text]");
  var when = document.querySelector("[data-status-when]");
  var words = {
    up: box.getAttribute("data-up"),
    down: box.getAttribute("data-down"),
  };

  function show(state) {
    dot.className = "dot " + state;
    text.textContent = words[state];
    if (when) when.textContent = new Date().toLocaleTimeString(document.documentElement.lang);
  }

  function check() {
    var ctl = "AbortController" in window ? new AbortController() : null;
    var timer = setTimeout(function () { if (ctl) ctl.abort(); }, 8000);
    fetch(box.getAttribute("data-status-url"), { cache: "no-store", signal: ctl ? ctl.signal : undefined })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (body) { show(body && body.ok ? "up" : "down"); })
      .catch(function () { show("down"); })
      .finally(function () { clearTimeout(timer); });
  }

  check();
  setInterval(check, 60000);
})();

// The home page's native clips: one plays at a time, a second press stops it, and the
// line on the drawing follows the whole phrase. No learner audio anywhere on this site.
(function () {
  "use strict";
  var buttons = document.querySelectorAll("[data-play]");
  if (!buttons.length) return;
  var audio = new Audio();
  var active = null;
  var card = document.querySelector(".app-card");
  var head = document.querySelector(".wave-head");
  var failed = document.documentElement.lang === "nl" ?
    "De opname laadde niet. Controleer je verbinding en druk nog een keer." :
    "The recording did not load. Check your connection and press again.";

  // One quiet line per clip group, there from the start so a screen reader announces it.
  document.querySelectorAll(".card-say, .strip, .piece-mark").forEach(function (group) {
    var note = document.createElement(group.tagName === "P" ? "span" : "p");
    note.className = "clip-note";
    note.setAttribute("role", "status");
    if (group.className === "card-say") group.after(note); else group.append(note);
  });
  function noteOf(button) {
    var say = button.closest(".card-say");
    return say ? say.nextElementSibling : button.closest(".strip, .piece-mark").querySelector(".clip-note");
  }

  function stop() {
    audio.pause();
    if (active) {
      active.classList.remove("on");
      active.setAttribute("aria-pressed", "false");
    }
    if (card) card.classList.remove("playing");
    active = null;
  }

  function follow() {
    if (!active || !active.hasAttribute("data-wave") || !head) return;
    var at = Math.max(340, Math.min(1860, audio.currentTime * 1000));
    head.setAttribute("x1", at);
    head.setAttribute("x2", at);
    requestAnimationFrame(follow);
  }

  audio.addEventListener("ended", stop);
  audio.addEventListener("playing", follow);
  buttons.forEach(function (button) {
    button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", function () {
      var again = active === button;
      stop();
      if (again) return;
      active = button;
      button.classList.add("on");
      button.setAttribute("aria-pressed", "true");
      button.classList.remove("failed");
      noteOf(button).textContent = "";
      if (card && button.hasAttribute("data-wave")) card.classList.add("playing");
      audio.src = button.getAttribute("data-play");
      audio.play().catch(function () {
        if (active !== button) return; // stopped by another press, not a failure
        stop();
        button.classList.add("failed");
        noteOf(button).textContent = failed;
      });
    });
  });
})();
