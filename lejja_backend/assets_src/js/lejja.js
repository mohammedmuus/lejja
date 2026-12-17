/* Lejja screens. Plain ES5 so the build step can minify it. */
(function () {
  "use strict";

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function on(el, ev, fn) { if (el) { el.addEventListener(ev, fn); } }
  function store(key, value) {
    try {
      if (value === undefined) { return window.localStorage.getItem(key); }
      if (value === null) { window.localStorage.removeItem(key); } else { window.localStorage.setItem(key, value); }
    } catch (e) { return null; }
    return null;
  }
  function money(n) {
    n = Math.round(Number(n) || 0);
    return n.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }
  function uuid() {
    var b = new Uint8Array(16), i, h = [];
    window.crypto.getRandomValues(b);
    b[6] = (b[6] & 15) | 64;
    b[8] = (b[8] & 63) | 128;
    for (i = 0; i < 16; i++) { h.push((b[i] + 256).toString(16).slice(1)); }
    return h.slice(0, 4).join("") + "-" + h.slice(4, 6).join("") + "-" + h.slice(6, 8).join("") + "-" + h.slice(8, 10).join("") + "-" + h.slice(10).join("");
  }
  function csrf() { var m = $('meta[name="csrf"]'); return m ? m.getAttribute("content") : ""; }
  function word(key) { var el = document.getElementById("words"); if (!el) { return key; } try { return JSON.parse(el.textContent)[key] || key; } catch (e) { return key; } }

  /* Shows a long set of items a few at a time, with arrows under them. update() takes the items that match the search
     and filter; the rest are hidden. A new search goes back to the first page. */
  function pager(host, size) {
    var nav = document.createElement("nav"), state = { page: 0, items: [] };
    nav.className = "pg";
    nav.setAttribute("aria-label", word("Pages"));
    nav.innerHTML = '<button type="button" class="btn sm ghost" data-step="-1" aria-label="' + word("Back") + '">&lsaquo;</button><span class="small muted"></span><button type="button" class="btn sm ghost" data-step="1" aria-label="' + word("Next") + '">&rsaquo;</button>';
    host.parentNode.insertBefore(nav, host.nextSibling);
    function paint() {
      var pages = Math.max(1, Math.ceil(state.items.length / size));
      state.page = Math.min(Math.max(state.page, 0), pages - 1);
      state.items.forEach(function (el, i) { el.hidden = Math.floor(i / size) !== state.page; });
      nav.hidden = pages < 2;
      $("span", nav).textContent = (state.page + 1) + " / " + pages;
      $('[data-step="-1"]', nav).disabled = state.page === 0;
      $('[data-step="1"]', nav).disabled = state.page >= pages - 1;
    }
    $$("button", nav).forEach(function (b) {
      on(b, "click", function () { state.page += Number(b.getAttribute("data-step")); paint(); });
    });
    return {
      update: function (items, keep) { state.items = items; if (!keep) { state.page = 0; } paint(); },
      showItem: function (el) { var i = state.items.indexOf(el); if (i >= 0) { state.page = Math.floor(i / size); paint(); } }
    };
  }

  /* A list with a search box and filter chips: data-list="4" on the box, data-row on each row with data-text and data-tag. */
  function listBoxes() {
    $$("[data-list]").forEach(function (box) {
      var rows = $$("[data-row]", box), find = $("[data-list-find]", box), tag = "all";
      var body = rows.length ? rows[0].parentNode : null;
      if (!body) { return; }
      var none = $("[data-list-none]", box);
      var pg = pager(body.closest("table") || body, Number(box.getAttribute("data-list")) || 4);
      function show() {
        var q = (find && find.value || "").toLowerCase().trim();
        var hits = rows.filter(function (r) {
          var okTag = tag === "all" || (" " + (r.getAttribute("data-tag") || "") + " ").indexOf(" " + tag + " ") >= 0;
          return okTag && (!q || (r.getAttribute("data-text") || r.textContent).toLowerCase().indexOf(q) >= 0);
        });
        rows.forEach(function (r) { r.hidden = true; });
        if (none) { none.hidden = hits.length > 0; }
        pg.update(hits);
      }
      on(find, "input", show);
      $$("[data-list-tag]", box).forEach(function (b) {
        on(b, "click", function () {
          tag = b.getAttribute("data-list-tag");
          $$("[data-list-tag]", box).forEach(function (x) { x.classList.toggle("on", x === b); x.classList.toggle("dark", x === b); });
          show();
        });
      });
      show();
    });
  }

  function toast(text, kind) {
    var box = $(".toasts");
    if (!box) { box = document.createElement("div"); box.className = "toasts"; document.body.appendChild(box); }
    var t = document.createElement("div");
    t.className = "toast " + (kind || "success");
    t.setAttribute("role", "status");
    t.textContent = text;
    box.appendChild(t);
    setTimeout(function () { t.className += " gone"; setTimeout(function () { if (t.parentNode) { t.parentNode.removeChild(t); } }, 600); }, 4200);
  }
  window.LJ = { toast: toast, money: money, uuid: uuid };

  /* Messages from the server fade after a few seconds */
  $$(".toast").forEach(function (t) {
    setTimeout(function () { t.className += " gone"; setTimeout(function () { if (t.parentNode) { t.parentNode.removeChild(t); } }, 600); }, 5200);
  });

  /* Sidebar folds on computers and remembers it */
  var shell = $(".shell");
  if (shell && store("lj_fold") === "1") { shell.className += " folded"; }
  /* On phones the same button slides the sidebar in and out instead: in the shop app below 760px,
     on the website below 900px */
  var root = $(".drawer");
  var phoneMenu = function () {
    return !!root && window.innerWidth <= (root.classList.contains("site-drawer") ? 900 : 760);
  };
  var drawer = function (open) {
    root.classList.toggle("open", open);
    document.documentElement.classList.toggle("locked", open);
    $$("[data-fold]").forEach(function (b) { b.setAttribute("aria-expanded", open ? "true" : "false"); });
  };
  if (root) {
    var scrim = $("[data-scrim]");
    if (scrim) { on(scrim, "click", function () { drawer(false); }); }
    on(document, "keydown", function (e) { if (e.key === "Escape" && root.classList.contains("open")) { drawer(false); } });
    var side = $(".side", root), startX = null;
    if (side) {
      on(side, "touchstart", function (e) { startX = e.touches[0].clientX; });
      on(side, "touchend", function (e) {
        if (startX !== null && e.changedTouches[0].clientX - startX < -60) { drawer(false); }
        startX = null;
      });
      // A link to a part of this page closes the menu, then the page glides there.
      $$("a[href*='#']", side).forEach(function (a) { on(a, "click", function () { if (phoneMenu()) { drawer(false); } }); });
    }
  }
  $$("[data-fold]").forEach(function (b) {
    on(b, "click", function () {
      if (phoneMenu()) { drawer(!root.classList.contains("open")); return; }
      if (!shell) { return; }
      var folded = shell.className.indexOf("folded") >= 0;
      shell.className = folded ? shell.className.replace(" folded", "").replace("folded", "") : shell.className + " folded";
      store("lj_fold", folded ? "0" : "1");
    });
  });

  /* Phone bottom bar: the bubble and red dot glide to the chosen item */
  var bar = $("nav.mbar");
  function place(link, now) {
    if (!bar || !link) { return; }
    var bub = $(".bub", bar), dot = $(".pdot", bar);
    var left = link.offsetLeft + link.offsetWidth / 2;
    if (now) { bub.style.transition = "none"; dot.style.transition = "none"; }
    bub.style.left = left + "px";
    dot.style.left = left + "px";
    if (now) { bub.offsetWidth; bub.style.transition = ""; dot.style.transition = ""; }
  }
  if (bar) {
    var current = $("a.on", bar);
    place(current || $("a", bar), true);
    if (!current) { $(".bub", bar).style.opacity = "0"; $(".pdot", bar).style.opacity = "0"; }
    $$("a", bar).forEach(function (a) {
      on(a, "click", function (e) {
        if (a.className.indexOf("on") >= 0) { return; }
        e.preventDefault();
        $$("a", bar).forEach(function (x) { x.className = x.className.replace(" on", ""); });
        a.className += " on";
        $(".bub", bar).style.opacity = "1";
        $(".pdot", bar).style.opacity = "1";
        place(a, false);
        setTimeout(function () { window.location.href = a.getAttribute("href"); }, 380);
      });
    });
    on(window, "resize", function () { place($("a.on", bar), true); });
  }

  /* Dialogs: data-open="id" opens, data-close closes. Data on the button fills the dialog's form. */
  $$("[data-open]").forEach(function (b) {
    on(b, "click", function (e) {
      var d = document.getElementById(b.getAttribute("data-open"));
      if (!d) { return; }
      e.preventDefault();
      var form = $("form", d);
      if (form && b.getAttribute("data-action")) { form.setAttribute("action", b.getAttribute("data-action")); }
      $$("[data-fill]", d).forEach(function (el) {
        var v = b.getAttribute("data-" + el.getAttribute("data-fill"));
        if (v === null) { return; }
        if (el.tagName === "INPUT" || el.tagName === "SELECT" || el.tagName === "TEXTAREA") { el.value = v; } else { el.textContent = v; }
      });
      d.showModal();
      var first = $("input:not([type=hidden]),select,textarea", d);
      if (first) { first.focus(); }
    });
  });
  $$("[data-close]").forEach(function (b) { on(b, "click", function (e) { e.preventDefault(); var d = b.closest("dialog"); if (d) { d.close(); } }); });
  $$("dialog").forEach(function (d) { on(d, "click", function (e) { if (e.target === d) { d.close(); } }); });

  /* Forms that submit on change, such as filters */
  $$("[data-autosubmit]").forEach(function (f) {
    $$("select,input[type=radio],input[type=date]", f).forEach(function (el) { on(el, "change", function () { f.submit(); }); });
  });

  /* One click buttons stop a second submit */
  $$("form").forEach(function (f) {
    on(f, "submit", function () {
      $$("button[type=submit],button:not([type])", f).forEach(function (b) { setTimeout(function () { b.disabled = true; }, 10); setTimeout(function () { b.disabled = false; }, 6000); });
    });
  });

  /* Resend code waits */
  $$("[data-countdown]").forEach(function (b) {
    var left = parseInt(b.getAttribute("data-countdown"), 10) || 0;
    var label = b.textContent;
    function tick() {
      if (left <= 0) { b.disabled = false; b.textContent = label; return; }
      b.disabled = true;
      b.textContent = label + " (" + left + ")";
      left -= 1;
      setTimeout(tick, 1000);
    }
    tick();
  });
  /* A form that saves something goes to the server once. A second tap or Enter while the
     first is on its way would cancel it in the browser and send stale data instead. The
     guard lifts after a few seconds in case the page stays, such as after a download. */
  var sendOnce = function (f) {
    if (f.getAttribute("data-sending") === "1") { return false; }
    f.setAttribute("data-sending", "1");
    setTimeout(function () {
      $$("button[type=submit], button:not([type])", f).forEach(function (b) { b.disabled = true; });
    }, 0);
    setTimeout(function () {
      f.removeAttribute("data-sending");
      $$("button", f).forEach(function (b) { b.disabled = false; });
    }, 8000);
    return true;
  };
  $$("form[method=post], form[method=POST]").forEach(function (f) {
    on(f, "submit", function (e) {
      if (f.hasAttribute("data-confirm") && f.getAttribute("data-asked") !== "1") { return; }
      if (f.getAttribute("data-sending") === "1") { e.preventDefault(); } else { sendOnce(f); }
    });
  });
  $$(".code-input").forEach(function (i) {
    on(i, "input", function () {
      i.value = i.value.replace(/\D/g, "").slice(0, 6);
      if (i.value.length === 6 && i.form && !i.form.querySelector("input[type=password]") && sendOnce(i.form)) { i.form.submit(); }
    });
  });

  /* Landing page: blocks marked data-reveal fade up when they scroll into view, one after another within a group */
  var revealing = $$("[data-reveal]");
  if (revealing.length && "IntersectionObserver" in window) {
    revealing.forEach(function (el) {
      var group = el.parentNode ? $$("[data-reveal]", el.parentNode) : [el];
      var i = group.indexOf(el);
      el.style.transitionDelay = (i > 0 ? i * 0.25 : 0) + "s";
      el.className += " reveal";
    });
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.className += " in";
          seen.unobserve(entry.target);
        }
      });
    }, { threshold: 0.15, rootMargin: "0px 0px -40px 0px" });
    revealing.forEach(function (el) { seen.observe(el); });
  }

  /* Print */
  $$("[data-print]").forEach(function (b) { on(b, "click", function () { window.print(); }); });

  /* Records sent from the computer screens go through the same path as the phone. They wait in the browser when offline. */
  var QUEUE = "lj_queue";
  function queued() { try { return JSON.parse(store(QUEUE) || "[]"); } catch (e) { return []; } }
  function send(ops, done, fail) {
    var url = document.body.getAttribute("data-ops");
    if (!url) { return; }
    var x = new XMLHttpRequest();
    x.open("POST", url, true);
    x.setRequestHeader("Content-Type", "application/json");
    x.setRequestHeader("X-CSRFToken", csrf());
    x.onload = function () {
      var body = {};
      try { body = JSON.parse(x.responseText); } catch (e) { body = {}; }
      if (x.status >= 200 && x.status < 300) { done(body); } else { fail(body.error || word("Could not save. Try again."), x.status); }
    };
    x.onerror = function () { fail(null, 0); };
    x.send(JSON.stringify({ ops: ops }));
  }
  function flush() {
    var ops = queued();
    if (!ops.length || !navigator.onLine) { return; }
    send(ops, function () { store(QUEUE, null); toast(word("Saved records sent to the server.")); }, function () {});
  }
  /* A button that is saving shows a turning ring and cannot be pressed twice; it comes back if the save fails. */
  function busy(list, on) {
    list.forEach(function (b) {
      if (!b) { return; }
      b.disabled = on;
      b.classList.toggle("busy", on);
      if (on) { b.setAttribute("aria-busy", "true"); } else { b.removeAttribute("aria-busy"); }
    });
  }
  window.LJ.busy = busy;

  window.LJ.save = function (ops, done, failed) {
    send(ops, function (body) {
      var bad = (body.results || []).filter(function (r) { return !r.ok; });
      if (bad.length) { toast(bad[0].error, "error"); if (failed) { failed(); } return; }
      done(body);
    }, function (msg, status) {
      if (status === 0) {
        var q = queued();
        store(QUEUE, JSON.stringify(q.concat(ops)));
        toast(word("No internet. Saved here and will send when online."));
        done({ results: [], offline: true });
      } else {
        toast(msg, "error");
        if (failed) { failed(); }
      }
    });
  };
  on(window, "online", flush);
  flush();

  /* Sell screen */
  var sell = document.getElementById("sell");
  if (sell) {
    var products = JSON.parse(document.getElementById("products").textContent);
    var byId = {};
    products.forEach(function (p) { byId[p.id] = p; });
    var cart = {}, order = [];
    var channel = sell.getAttribute("data-channel") || "retail";
    var search = $("#find"), cat = "all";

    var tileBox = $(".tiles", sell), tilePages = tileBox ? pager(tileBox, 6) : null;
    function priceOf(p) { return channel === "wholesale" ? p.wholesale_price : p.retail_price; }
    function show(keep) {
      var q = (search && search.value || "").toLowerCase(), hits = [];
      $$(".tile", sell).forEach(function (t) {
        var p = byId[t.getAttribute("data-id")];
        var fits = (channel === "wholesale" ? p.sells_wholesale : p.sells_retail);
        var match = !q || p.name.toLowerCase().indexOf(q) >= 0 || (p.barcode && p.barcode === q);
        var inCat = cat === "all" || p.category === cat;
        t.style.display = fits && match && inCat ? "" : "none";
        t.hidden = true;
        if (fits && match && inCat) { hits.push(t); }
        $("strong", t).textContent = money(priceOf(p));
        $(".unit", t).textContent = channel === "wholesale" && p.kind === "pack" ? p.pack_name : p.unit_name;
      });
      if (tilePages) { tilePages.update(hits, keep === true); }
    }
    function draw() {
      var box = $("#lines"), total = 0, count = 0;
      box.innerHTML = "";
      order.forEach(function (id) {
        var line = cart[id], p = byId[id];
        if (!line) { return; }
        var amount = Math.round(line.qty * line.price);
        total += amount;
        count += 1;
        var row = document.createElement("div");
        row.className = "line";
        row.innerHTML = '<b></b><span class="num nowrap"></span><span class="qty"><button type="button" data-d="-1" aria-label="-">-</button><input inputmode="decimal" aria-label="qty"><button type="button" data-d="1" aria-label="+">+</button></span><span class="muted small num"></span>';
        $("b", row).textContent = p.name;
        $("span.num", row).textContent = money(amount);
        $("input", row).value = line.qty;
        $(".small", row).textContent = money(line.price) + " / " + (line.mode === "pack" ? p.pack_name : p.unit_name);
        $$("button", row).forEach(function (b) {
          on(b, "click", function () { line.qty = Math.max(0, Math.round((line.qty + Number(b.getAttribute("data-d"))) * 1000) / 1000); if (!line.qty) { delete cart[id]; } draw(); });
        });
        on($("input", row), "change", function (e) { var v = parseFloat(e.target.value.replace(",", ".")); line.qty = v > 0 ? v : 0; if (!line.qty) { delete cart[id]; } draw(); });
        box.appendChild(row);
      });
      var disc = Math.min(Math.max(parseInt(($("#discount") || {}).value || "0", 10) || 0, 0), total);
      $("#total").textContent = money(total - disc);
      $("#count").textContent = count;
      $("#save").disabled = !count;
      if ($("#hold")) { $("#hold").disabled = !count; }
      if ($("#quote")) { $("#quote").disabled = !count; }
      var mc = $("#mcart");
      if (mc) { $("#mcount", mc).textContent = count; $("#mtotal", mc).textContent = money(total - disc); mc.className = mc.className.replace(" hidden", "") + (count ? "" : " hidden"); }
      $(".empty", $("#cartbox")).style.display = count ? "none" : "";
      $$(".tile", sell).forEach(function (t) {
        var line = cart[t.getAttribute("data-id")];
        t.className = t.className.replace(" in", "") + (line ? " in" : "");
        $(".badge", t).textContent = line ? line.qty : "";
      });
    }
    function addOne(p, qty, asPack) {
      var id = p.id;
      var mode = channel === "wholesale" && p.kind === "pack" ? "pack" : "unit";
      qty = qty || 1;
      /* A whole carton said in a retail sale is sold as its single units */
      if (mode === "unit" && asPack === true && p.kind === "pack") { qty = qty * (parseFloat(p.pack_size) || 1); }
      if (!cart[id]) { cart[id] = { qty: 0, price: priceOf(p), mode: mode }; order.push(id); }
      cart[id].qty = Math.round((cart[id].qty + qty) * 1000) / 1000;
      draw();
    }
    $$(".tile", sell).forEach(function (t) {
      on(t, "click", function () { addOne(byId[t.getAttribute("data-id")], 1); });
    });
    on(search, "input", show);
    $$("[data-cat]", sell).forEach(function (b) {
      on(b, "click", function () { cat = b.getAttribute("data-cat"); $$("[data-cat]", sell).forEach(function (x) { x.className = x.className.replace(" on", ""); }); b.className += " on"; show(); });
    });
    $$("[data-channel-pick]", sell).forEach(function (b) {
      on(b, "click", function () {
        channel = b.getAttribute("data-channel-pick");
        $$("[data-channel-pick]", sell).forEach(function (x) { x.className = x.className.replace(" on", ""); });
        b.className += " on";
        cart = {}; order = [];
        show(); draw();
      });
    });
    on($("#discount"), "input", draw);
    on($("#clear"), "click", function () { cart = {}; order = []; draw(); });

    /* Hold a sale while serving the next customer. Kept in this browser only, never sent anywhere. */
    var heldKey = "lj_held_" + (sell.getAttribute("data-shop") || "");
    function heldList() { try { return JSON.parse(window.localStorage.getItem(heldKey) || "[]"); } catch (e) { return []; } }
    function heldSave(list) { try { window.localStorage.setItem(heldKey, JSON.stringify(list.slice(0, 12))); } catch (e) { toast(word("Could not save. Try again."), "error"); } }
    function heldDraw() {
      var list = heldList(), box = $("#heldlist"), wrap = $("#held");
      if (!box) { return; }
      box.innerHTML = "";
      wrap.hidden = !list.length;
      list.forEach(function (h, i) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "chip";
        b.textContent = h.label + ", " + money(h.total);
        on(b, "click", function () {
          var rest = heldList();
          var pick = rest.splice(i, 1)[0];
          heldSave(rest);
          cart = {}; order = [];
          (pick.order || []).forEach(function (id) { if (byId[id] && pick.cart[id]) { cart[id] = pick.cart[id]; order.push(id); } });
          if ($("#customer")) { $("#customer").value = pick.customer || ""; }
          draw();
          heldDraw();
        });
        box.appendChild(b);
      });
    }
    on($("#hold"), "click", function () {
      var ids = order.filter(function (id) { return cart[id]; });
      if (!ids.length) { return; }
      var total = 0;
      ids.forEach(function (id) { total += Math.round(cart[id].qty * cart[id].price); });
      var sel = $("#customer"), name = sel && sel.value ? sel.options[sel.selectedIndex].text : "";
      var list = heldList();
      var stamp = new Date();
      list.push({ label: name || (("0" + stamp.getHours()).slice(-2) + ":" + ("0" + stamp.getMinutes()).slice(-2)), total: total, order: ids, cart: cart, customer: sel ? sel.value : "" });
      heldSave(list);
      cart = {}; order = [];
      if (sel) { sel.value = ""; }
      draw();
      heldDraw();
    });
    heldDraw();

    /* F2 finds a product; Enter records the sale when no box is being typed in */
    on(document, "keydown", function (e) {
      if (e.key === "F2") { e.preventDefault(); search.focus(); return; }
      var tag = (document.activeElement && document.activeElement.tagName) || "";
      if (e.key === "Enter" && !/INPUT|TEXTAREA|SELECT|BUTTON|A/.test(tag) && !$("#save").disabled) { e.preventDefault(); $("#save").click(); }
    });
    on(search, "keydown", function (e) {
      if (e.key !== "Enter") { return; }
      e.preventDefault();
      var q = (search.value || "").trim(), hit = null;
      products.forEach(function (p) { if (p.barcode && p.barcode === q) { hit = p; } });
      if (!hit) {
        var seen = $$(".tile", sell).filter(function (t) { return t.style.display !== "none"; });
        if (seen.length === 1) { hit = byId[seen[0].getAttribute("data-id")]; }
      }
      if (hit) { addOne(hit, 1); search.value = ""; show(); }
    });

    /* Say the item: "chupa tatu za soda", "sugar two kilos" */
    var sellWords = document.getElementById("voicewords");
    if (sellWords && $("#sspeak")) {
      var sellReader = voiceReader(JSON.parse(sellWords.textContent), products);
      on($("#sspeak"), "click", function () {
        listenOnce($("#sspeak"), sell.getAttribute("data-lang"), $("#sheard"), function (list) {
          var got = [];
          for (var i = 0; i < list.length && !got.length; i++) { got = sellReader.read(list[i]); }
          if (!got.length) { toast(word("No product matched what you said. Try again or tap the product."), "error"); return; }
          var names = [];
          got.forEach(function (h) { addOne(h.p, h.qty, h.pack); names.push(h.qty + " " + h.p.name); });
          toast(names.join(", "), "success");
        }, word("Say it like: chupa tatu za soda"));
      });
    }
    on($("#save"), "click", function () {
      var method = ($('input[name="method"]:checked', sell) || {}).value || "cash";
      var customer = ($("#customer") || {}).value || null;
      if (method === "credit" && !customer) { toast(word("Pick the customer for a sale on credit."), "error"); return; }
      var lines = order.filter(function (id) { return cart[id]; }).map(function (id) { return { product: id, mode: cart[id].mode, qty: String(cart[id].qty), price: cart[id].price }; });
      var op = { id: uuid(), kind: "sale", data: { lines: lines, channel: channel, method: method, customer: customer,
        discount: parseInt(($("#discount") || {}).value || "0", 10) || 0, at: new Date().toISOString() } };
      busy([$("#save")], true);
      window.LJ.save([op], function (body) {
        var r = (body.results || [])[0];
        cart = {}; order = [];
        draw();
        if (body.offline) { busy([$("#save")], false); draw(); return; }
        var go = sell.getAttribute("data-after") + "?sold=" + (r && r.number ? r.number : "");
        window.location.href = go;
      });
    });
    var quoteBtn = $("#quote");
    if (quoteBtn) {
      on(quoteBtn, "click", function () {
        var lines = order.filter(function (id) { return cart[id]; }).map(function (id) { return { product: id, mode: cart[id].mode, qty: String(cart[id].qty), price: cart[id].price }; });
        var op = { id: uuid(), kind: "quote", data: { lines: lines, channel: channel, name: $("#qname").value, phone: $("#qphone").value,
          discount: parseInt(($("#discount") || {}).value || "0", 10) || 0, at: new Date().toISOString() } };
        quoteBtn.disabled = true;
        window.LJ.save([op], function (body) {
          if (body.offline) { quoteBtn.disabled = false; return; }
          cart = {}; order = [];
          draw();
          window.location.href = quoteBtn.getAttribute("data-after") + op.id + "/";
        });
      });
    }
    show();
    draw();
  }

  /* Open your shop: more than one shop on the same form, up to ten */
  var shopForm = $("[data-shops]");
  if (shopForm) {
    var rowsBox = $("[data-shop-rows]", shopForm), shopTpl = $("[data-shop-template]", shopForm), addShop = $("[data-shop-add]", shopForm);
    var renumber = function () {
      $$(".shoprow", rowsBox).forEach(function (row, i) { var n = $("[data-shop-n]", row); if (n) { n.textContent = String(i + 1); } });
      addShop.hidden = $$(".shoprow", rowsBox).length >= 10;
    };
    on(addShop, "click", function () {
      var row = shopTpl.content.firstElementChild.cloneNode(true);
      rowsBox.appendChild(row);
      renumber();
      var first = $("input", row);
      if (first) { first.focus(); }
    });
    on(rowsBox, "click", function (e) {
      var b = e.target.closest("[data-shop-remove]");
      if (b) { b.closest(".shoprow").remove(); renumber(); }
    });
    renumber();
  }

  /* Staff form: picking a role ticks that role's usual menus, which the owner can still change */
  var staffForm = $("[data-staff-form]");
  if (staffForm) {
    var roleDefaults = {};
    try { roleDefaults = JSON.parse(staffForm.getAttribute("data-defaults") || "{}"); } catch (err) { roleDefaults = {}; }
    on($("[data-role]", staffForm), "change", function (e) {
      var picked = roleDefaults[e.target.value] || [];
      $$("input[name=rights]", staffForm).forEach(function (box) { box.checked = picked.indexOf(box.value) !== -1; });
    });
  }

  /* A form that asks once more on the page before it is sent */
  $$("form[data-confirm]").forEach(function (f) {
    on(f, "submit", function (e) {
      if (f.getAttribute("data-asked") === "1") { return; }
      e.preventDefault();
      f.setAttribute("data-asked", "1");
      var b = $("button", f);
      if (b) { b.textContent = f.getAttribute("data-confirm"); }
    });
  });

  /* First screen picker: one group of products at a time */
  var picker = $("[data-picker]");
  if (picker) {
    var tabs = $$("[data-pick-tab]", picker), panels = $$("[data-pick-panel]", picker);
    var showGroup = function (i) {
      tabs.forEach(function (t) { t.classList.toggle("on", t.getAttribute("data-pick-tab") === String(i)); t.setAttribute("aria-selected", t.getAttribute("data-pick-tab") === String(i) ? "true" : "false"); });
      panels.forEach(function (p) { p.hidden = p.getAttribute("data-pick-panel") !== String(i); });
    };
    var counts = function () {
      panels.forEach(function (p, i) {
        var n = $$("input:checked", p).length;
        $("[data-pick-count]", tabs[i]).textContent = n ? String(n) : "";
      });
    };
    $(".picktabs", picker).hidden = false;
    picker.classList.add("tabbed");
    tabs.forEach(function (t) { on(t, "click", function () { showGroup(t.getAttribute("data-pick-tab")); }); });
    on(picker, "change", counts);
    showGroup(0);
  }

  /* Quotations and receipts: share the PDF where the phone allows it */
  $$("[data-share-pdf]").forEach(function (b) {
    if (!navigator.share) { b.style.display = "none"; return; }
    on(b, "click", function () {
      var url = b.getAttribute("data-share-pdf"), name = b.getAttribute("data-name") || "lejja.pdf";
      fetch(url, { credentials: "same-origin" }).then(function (r) { return r.blob(); }).then(function (blob) {
        var file = new File([blob], name, { type: "application/pdf" });
        if (navigator.canShare && navigator.canShare({ files: [file] })) { return navigator.share({ files: [file], title: name }); }
        return navigator.share({ title: name, url: window.location.href });
      }).catch(function () {});
    });
  });

  /* Stock in: rows of products with packs, loose units and price */
  /* Reads spoken text into products, numbers, units and prices. Only the text from the browser's speech
     recognition is read; nothing is recorded or kept. Used by Sell and Stock in. */
  function voiceReader(dWords, dProducts) {
    function packed(p) { return p.kind === "pack"; }
    function norm(t) { return " " + (t || "").toLowerCase().replace(/[.,!?;:]/g, " ").replace(/\s+/g, " ").trim() + " "; }
    function numberWords() {
      var list = [];
      Object.keys(dWords.numbers || {}).forEach(function (v) { (dWords.numbers[v] || []).forEach(function (w) { if (w !== "a" && w !== "an") { list.push([w, Number(v)]); } }); });
      Object.keys(dWords.fractions || {}).forEach(function (v) { (dWords.fractions[v] || []).forEach(function (w) { list.push([w, Number(v)]); }); });
      return list.sort(function (a, b) { return b[0].length - a[0].length; });
    }
    var NUMS = numberWords();
    /* Kiswahili counts take the noun's prefix: mifuko mitano, magunia matatu */
    [["miwili", 2], ["mitatu", 3], ["minne", 4], ["mitano", 5], ["minane", 8], ["mawili", 2], ["matatu", 3], ["manne", 4], ["matano", 5], ["manane", 8],
      ["mbili", 2], ["vipande", 0]].forEach(function (x) { if (x[1] && !NUMS.some(function (n) { return n[0] === x[0]; })) { NUMS.push(x); } });
    NUMS.sort(function (a, b) { return b[0].length - a[0].length; });
    var JOIN = (dWords.joiners || ["na", "and"]);
    function numAt(tokens, i) {
      if (i >= tokens.length) { return null; }
      if (/^\d+([.,]\d+)?$/.test(tokens[i])) { return { value: parseFloat(tokens[i].replace(",", ".")), len: 1 }; }
      for (var k = 0; k < NUMS.length; k++) {
        var parts = NUMS[k][0].split(" ");
        if (tokens.slice(i, i + parts.length).join(" ") === NUMS[k][0]) { return { value: NUMS[k][1], len: parts.length }; }
      }
      return null;
    }
    /* Tens and units: "ishirini na tano", "twenty five", "25"; stops before "na mia" or "na elfu" */
    function readSmall(tokens, i) {
      var first = numAt(tokens, i);
      if (!first || first.value >= 100) { return null; }
      var value = first.value, j = i + first.len;
      while (j < tokens.length) {
        var k = JOIN.indexOf(tokens[j]) >= 0 ? j + 1 : j;
        var n = numAt(tokens, k);
        if (!n || n.value >= 100 || n.value >= value || value % 10 !== 0) { break; }
        value += n.value;
        j = k + n.len;
      }
      return { value: value, used: j - i };
    }
    /* Reads numbers such as "ishirini na tano", "mia mbili", "elfu tisa na mia tano", "twenty five thousand" or "25" */
    function readNumber(tokens) {
      var total = 0, current = 0, i = 0, found = false;
      while (i < tokens.length) {
        if (found && JOIN.indexOf(tokens[i]) >= 0 && numAt(tokens, i + 1)) { i += 1; continue; }
        var n = numAt(tokens, i);
        if (!n) { break; }
        found = true;
        if (n.value === 100 || n.value >= 1000) {
          var mult = current;
          var used = n.len;
          if (!mult) {
            var after = readSmall(tokens, i + n.len);
            mult = after ? after.value : 1;
            used += after ? after.used : 0;
          }
          if (n.value === 100) { current = mult * 100; } else { total += mult * n.value; current = 0; }
          i += used;
          continue;
        }
        if (current && current % 10 === 0 && n.value < 10) { current += n.value; i += n.len; continue; }
        if (current && n.value < current) { current += n.value; i += n.len; continue; }
        if (current) { break; }
        var small = readSmall(tokens, i);
        current = small ? small.value : n.value;
        i += small ? small.used : n.len;
      }
      return found ? { value: total + current, used: i } : null;
    }
    var PACK_UNITS = ["carton", "bag", "crate", "bale", "tray", "jerrycan", "packet", "dozen", "roll", "tin"];
    function unitOf(tk) {
      var units = dWords.units || {};
      for (var key in units) { if (units.hasOwnProperty(key) && (units[key] || []).indexOf(tk) >= 0) { return key; } }
      return null;
    }
    /* Names a shop product can be heard by: its own name and the dictionary's words for it */
    function sayings(p) {
      var name = p.name.toLowerCase(), list = [name];
      name.replace(/[()]/g, " ").split(/\s+/).forEach(function (w) { if (w.length > 3) { list.push(w); } });
      (dWords.products || []).forEach(function (d) {
        var en = (d.en || "").toLowerCase(), sw = (d.sw || "").toLowerCase();
        if ((en && name.indexOf(en) >= 0) || (sw && name.indexOf(sw) >= 0)) {
          list = list.concat(d.say || []);
          sw.split(/\s+/).forEach(function (w) { if (w.length > 3 && ["kwa", "ya", "wa", "la", "za"].indexOf(w) < 0) { list.push(w); } });
        }
      });
      return list.filter(function (w, i) { return w && list.indexOf(w) === i; }).sort(function (a, b) { return b.length - a.length; });
    }
    var SAY = dProducts.map(function (p) { return { p: p, words: sayings(p) }; });
    function isPriceWord(w) { return w === "bei" || w === "price" || w === "at" || w === "@" || w === "kwa"; }
    /* Finds each product said, with its number, unit and price. Each number belongs to the nearest product,
       before it ("katoni ishirini za maji") or after it ("maji katoni tano"). */
    function read(text) {
      var tokens = norm(text).trim().split(" ").filter(Boolean), hits = [], taken = [];
      SAY.forEach(function (s) {
        for (var w = 0; w < s.words.length; w++) {
          var parts = s.words[w].split(" ");
          for (var i = 0; i + parts.length <= tokens.length; i++) {
            if (tokens.slice(i, i + parts.length).join(" ") !== s.words[w]) { continue; }
            var clash = false;
            for (var k = i; k < i + parts.length; k++) { if (taken[k]) { clash = true; } }
            if (clash) { continue; }
            for (var m = i; m < i + parts.length; m++) { taken[m] = true; }
            hits.push({ p: s.p, start: i, end: i + parts.length });
            w = s.words.length;
            break;
          }
        }
      });
      hits.sort(function (a, b) { return a.start - b.start; });
      var found = [], used = 0;
      function scan(from, to) {
        var qty = null, unit = null, cost = 0, last = from;
        for (var i = from; i < to; i++) {
          if (unitOf(tokens[i]) && !unit) { unit = unitOf(tokens[i]); last = i + 1; continue; }
          if (isPriceWord(tokens[i])) {
            var pr = readNumber(tokens.slice(i + 1, to));
            if (pr) { cost = Math.round(pr.value); last = i + 1 + pr.used; break; }
            continue;
          }
          if (qty === null) {
            var r = readNumber(tokens.slice(i, to));
            if (r) { qty = r.value; i += r.used - 1; last = i + 1; }
          }
        }
        return { qty: qty, unit: unit, cost: cost, last: last };
      }
      hits.forEach(function (h, n) {
        var next = n + 1 < hits.length ? hits[n + 1].start : tokens.length;
        var got = scan(used, h.start);
        var tail = scan(h.end, next);
        if (got.qty === null) {
          got = tail;
          used = tail.last;
        } else {
          if (!got.unit && tail.unit) { got.unit = tail.unit; }
          if (!got.cost && tail.cost) { got.cost = tail.cost; used = tail.last; } else { used = h.end; }
        }
        found.push({ p: h.p, qty: got.qty === null ? 1 : got.qty, unit: got.unit, cost: got.cost, pack: got.unit ? PACK_UNITS.indexOf(got.unit) >= 0 : null });
      });
      return found;
    }
    return { read: read, packUnits: PACK_UNITS };
  }

  /* Listens once: tap to start, tap again to stop. A card shows that the microphone is open, rings that move
     with the voice and the words as they are heard. Only the text is read; nothing is recorded or kept. */
  function listenPanel() {
    var panel = document.getElementById("listenpanel");
    if (panel) { return panel; }
    panel = document.createElement("div");
    panel.id = "listenpanel";
    panel.className = "listenpanel";
    panel.setAttribute("role", "status");
    panel.setAttribute("aria-live", "polite");
    panel.innerHTML = '<span class="lp-mic"><i></i><i></i><b></b></span><span class="lp-text"><strong><em></em></strong><small></small></span><button type="button" class="btn sm"></button>';
    $("strong", panel).appendChild(document.createTextNode(word("Listening")));
    $("button", panel).textContent = word("Tap to stop");
    document.body.appendChild(panel);
    return panel;
  }
  function listenOnce(button, lang, status, done, hint) {
    var Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (button.listening) { button.listening.stop(); return; }
    if (!Recognition) { toast(word("This browser cannot listen. Use Chrome, or tap the products."), "error"); return; }
    var rec = new Recognition(), panel = listenPanel(), said = $("small", panel), label = $("span", button);
    var idle = label ? label.textContent : "";
    rec.lang = lang === "sw" ? "sw-TZ" : "en-GB";
    rec.interimResults = true;
    rec.maxAlternatives = 3;
    $("button", panel).onclick = function () { rec.stop(); };
    rec.onstart = function () {
      button.listening = rec;
      button.classList.add("on");
      button.setAttribute("aria-pressed", "true");
      if (label) { label.textContent = word("Tap to stop"); }
      said.textContent = hint || word("Listening. Say the product and the number.");
      said.className = "hint";
      panel.classList.add("show");
    };
    rec.onend = function () {
      button.listening = null;
      button.classList.remove("on");
      button.setAttribute("aria-pressed", "false");
      if (label) { label.textContent = idle; }
      panel.classList.remove("show");
    };
    rec.onerror = function (e) { if (e.error === "not-allowed") { toast(word("Allow the microphone to speak the products."), "error"); } };
    rec.onresult = function (e) {
      var res = e.results[e.results.length - 1], list = [];
      said.textContent = res[0].transcript;
      said.className = "";
      panel.classList.add("loud");
      setTimeout(function () { panel.classList.remove("loud"); }, 250);
      if (!res.isFinal) { return; }
      for (var a = 0; a < res.length; a++) { list.push(res[a].transcript); }
      if (status) { status.textContent = (list[0] || "").trim() ? word("Heard") + ": " + list[0] : ""; }
      done(list);
    };
    rec.start();
  }

  /* Stock in: tap, scan or speak the products that came in, check the lines, pay the supplier */
  var deliver = document.getElementById("deliver");
  if (deliver) {
    var dProducts = JSON.parse(document.getElementById("products").textContent);
    var dWords = JSON.parse(document.getElementById("voicewords").textContent);
    var dById = {}, dLines = {}, dOrder = [], dMode = "pack", dCat = "all";
    dProducts.forEach(function (p) { dById[p.id] = p; });
    var dFind = $("#dfind");

    function packed(p) { return p.kind === "pack"; }
    function sizeOf(p) { return packed(p) ? (parseFloat(p.pack_size) || 1) : 1; }
    function lineAmount(l, p) { return Math.round((Number(l.cost) || 0) * ((Number(l.packs) || 0) + (Number(l.units) || 0) / sizeOf(p))); }
    function lineText(l, p) {
      var parts = [];
      if (Number(l.packs)) { parts.push(l.packs + " " + (p.pack_name || "pack")); }
      if (Number(l.units)) { parts.push(l.units + " " + p.unit_name); }
      return (parts.join(" + ") || "0") + " " + word("at") + " " + money(Number(l.cost) || 0);
    }
    function add(id, packs, units, cost) {
      var p = dById[id];
      if (!p) { return; }
      var l = dLines[id];
      if (!l) { l = dLines[id] = { packs: 0, units: 0, cost: p.buy_price || 0 }; dOrder.push(id); }
      if (!packed(p)) { units = (units || 0) + (packs || 0); packs = 0; }
      l.packs = Math.max(0, Math.round(((Number(l.packs) || 0) + (packs || 0)) * 1000) / 1000);
      l.units = Math.max(0, Math.round(((Number(l.units) || 0) + (units || 0)) * 1000) / 1000);
      if (cost) { l.cost = cost; }
      if (!l.packs && !l.units) { delete dLines[id]; dOrder = dOrder.filter(function (x) { return x !== id; }); }
      draw();
    }
    function tap(id, sign) {
      var p = dById[id];
      if (dMode === "pack" && packed(p)) { add(id, sign, 0); } else { add(id, 0, sign); }
    }
    function draw() {
      var box = $("#drows"), total = 0, count = 0;
      var open = {};
      $$(".line.open", box).forEach(function (r) { open[r.getAttribute("data-id")] = true; });
      box.innerHTML = "";
      dOrder.forEach(function (id) {
        var l = dLines[id], p = dById[id];
        if (!l) { return; }
        var amount = lineAmount(l, p);
        total += amount;
        count += 1;
        var row = document.createElement("div");
        row.className = "line" + (open[id] ? " open" : "");
        row.setAttribute("data-id", id);
        row.innerHTML = '<div><b></b><div class="small muted"></div></div><span class="num nowrap"></span>' +
          '<div class="edit"><label><span></span><input class="packs" inputmode="numeric"></label><label><span></span><input class="units" inputmode="decimal"></label>' +
          '<label><span></span><input class="cost" inputmode="numeric"></label><button type="button" class="btn sm ghost drop"></button></div>';
        $("b", row).textContent = p.name;
        $(".small", row).textContent = lineText(l, p);
        $("span.num", row).textContent = money(amount);
        var spans = $$(".edit label span", row);
        spans[0].textContent = word("Packs");
        spans[1].textContent = word("Loose units");
        spans[2].textContent = word("Price per pack");
        $(".drop", row).textContent = word("Remove");
        var packsIn = $(".packs", row), unitsIn = $(".units", row), costIn = $(".cost", row);
        packsIn.value = l.packs || "";
        unitsIn.value = l.units || "";
        costIn.value = l.cost || "";
        if (!packed(p)) { packsIn.parentNode.style.display = "none"; }
        function edited() {
          l.packs = parseFloat((packsIn.value || "0").replace(",", ".")) || 0;
          l.units = parseFloat((unitsIn.value || "0").replace(",", ".")) || 0;
          l.cost = parseInt((costIn.value || "0").replace(/\D/g, ""), 10) || 0;
          $(".small", row).textContent = lineText(l, p);
          $("span.num", row).textContent = money(lineAmount(l, p));
          totals();
          tiles(true);
        }
        [packsIn, unitsIn, costIn].forEach(function (i) { on(i, "input", edited); on(i, "click", function (e) { e.stopPropagation(); }); });
        on($(".drop", row), "click", function (e) { e.stopPropagation(); delete dLines[id]; dOrder = dOrder.filter(function (x) { return x !== id; }); draw(); });
        on(row, "click", function () { row.classList.toggle("open"); });
        box.appendChild(row);
      });
      $("#dempty").style.display = count ? "none" : "";
      totals();
      tiles(true);
    }
    function totals() {
      var total = 0, count = 0, packs = 0;
      dOrder.forEach(function (id) { var l = dLines[id]; if (l) { total += lineAmount(l, dById[id]); count += 1; packs += Number(l.packs) || 0; } });
      var label = count + " " + word("products") + (packs ? ", " + packs + " " + word("Packs").toLowerCase() : "");
      $("#dtotal").textContent = money(total);
      $("#dbartotal").textContent = money(total);
      $("#dsum").textContent = label;
      $("#dbarsum").textContent = label;
      $("#dlines").textContent = count;
      $("#dsave").disabled = !count;
      $("#dbarsave").disabled = !count;
    }
    var dPages = $(".intiles", deliver) ? pager($(".intiles", deliver), 6) : null;
    function tiles(keep) {
      var q = (dFind.value || "").toLowerCase().trim();
      var shown = 0, hits = [];
      $$(".intile", deliver).forEach(function (t) {
        var id = t.getAttribute("data-id"), p = dById[id], l = dLines[id];
        var match = (!q || p.name.toLowerCase().indexOf(q) >= 0 || (p.barcode && p.barcode === q)) && (dCat === "all" || p.category === dCat);
        t.style.display = match ? "" : "none";
        t.hidden = true;
        if (match) { shown += 1; hits.push(t); }
        var badge = $(".badge", t);
        if (l) {
          t.classList.add("in");
          badge.textContent = "+" + (packed(p) && Number(l.packs) ? l.packs : (Number(l.units) || 0));
        } else { t.classList.remove("in"); }
      });
      $("#dcount").textContent = shown + " / " + dProducts.length;
      if (dPages) { dPages.update(hits, keep === true); }
    }
    $$(".intile", deliver).forEach(function (t) {
      var id = t.getAttribute("data-id");
      on(t, "click", function () { tap(id, 1); });
      on(t, "keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tap(id, 1); } });
      on($(".minus", t), "click", function (e) { e.stopPropagation(); tap(id, -1); });
    });
    $$("[data-mode]", deliver).forEach(function (b) {
      on(b, "click", function () {
        dMode = b.getAttribute("data-mode");
        $$("[data-mode]", deliver).forEach(function (x) { x.classList.toggle("on", x === b); });
      });
    });
    $$("[data-cat]", deliver).forEach(function (b) {
      on(b, "click", function () {
        dCat = b.getAttribute("data-cat");
        $$("[data-cat]", deliver).forEach(function (x) { x.classList.toggle("on", x === b); x.classList.toggle("dark", x === b); });
        tiles();
      });
    });
    function byBarcode(code) {
      code = (code || "").trim();
      for (var i = 0; i < dProducts.length; i++) { if (dProducts[i].barcode && dProducts[i].barcode === code) { return dProducts[i]; } }
      return null;
    }
    on(dFind, "input", tiles);
    on(dFind, "keydown", function (e) {
      if (e.key !== "Enter") { return; }
      e.preventDefault();
      var p = byBarcode(dFind.value);
      if (!p) {
        var seen = $$(".intile", deliver).filter(function (t) { return t.style.display !== "none"; });
        if (seen.length === 1) { p = dById[seen[0].getAttribute("data-id")]; }
      }
      if (p) { tap(p.id, 1); dFind.value = ""; tiles(); } else if (/^\d{6,}$/.test(dFind.value.trim())) { toast(word("No product has this barcode."), "error"); }
    });
    on(document, "keydown", function (e) { if (e.key === "F2") { e.preventDefault(); dFind.focus(); } });

    /* Scan with the camera where the browser can read barcodes */
    var scanBox = document.getElementById("dscanbox"), scanStream = null, scanTimer = null;
    function stopScan() {
      if (scanTimer) { clearInterval(scanTimer); scanTimer = null; }
      if (scanStream) { scanStream.getTracks().forEach(function (t) { t.stop(); }); scanStream = null; }
      if (scanBox.open) { scanBox.close(); }
    }
    on($("[data-close]", scanBox), "click", stopScan);
    on(scanBox, "close", stopScan);
    on($("#dscan"), "click", function () {
      if (!("BarcodeDetector" in window) || !navigator.mediaDevices) { toast(word("This browser cannot scan with the camera. Use a barcode reader or search."), "error"); dFind.focus(); return; }
      var detector = new window.BarcodeDetector();
      navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }).then(function (stream) {
        scanStream = stream;
        var video = $("video", scanBox);
        video.srcObject = stream;
        video.play();
        scanBox.showModal();
        scanTimer = setInterval(function () {
          detector.detect(video).then(function (codes) {
            if (!codes.length) { return; }
            var p = byBarcode(codes[0].rawValue);
            stopScan();
            if (p) { tap(p.id, 1); toast(p.name, "success"); } else { toast(word("No product has this barcode."), "error"); }
          }).catch(function () {});
        }, 350);
      }).catch(function () { toast(word("The camera could not open."), "error"); });
    });

    /* Speak: only the text from the browser's speech recognition is read; nothing is recorded or kept */
    var reader = voiceReader(dWords, dProducts);
    var speakBtn = $("#dspeak"), heard = $("#dheard");
    function understand(text) {
      var added = [];
      reader.read(text).forEach(function (h) {
        var p = h.p, asPack = packed(p) && (h.pack === null ? dMode === "pack" : h.pack);
        add(p.id, asPack ? h.qty : 0, asPack ? 0 : h.qty, h.cost);
        added.push(h.qty + " " + (asPack ? (p.pack_name || "pack") : p.unit_name) + " " + p.name);
      });
      return added;
    }
    on(speakBtn, "click", function () {
      listenOnce(speakBtn, deliver.getAttribute("data-lang"), heard, function (list) {
        var done = [];
        for (var i = 0; i < list.length && !done.length; i++) { done = understand(list[i]); }
        if (done.length) { toast(done.join(", "), "success"); } else { toast(word("No product matched what you said. Try again or tap the product."), "error"); }
      }, word("Say it like: katoni ishirini za maji"));
    });

    function save(e) {
      if (e) { e.preventDefault(); }
      var lines = dOrder.filter(function (id) { return dLines[id]; }).map(function (id) {
        var l = dLines[id];
        return { product: id, packs: String(l.packs || 0), units: String(l.units || 0), cost_pack: String(l.cost || 0) };
      });
      if (!lines.length) { toast(word("Add at least one product."), "error"); return; }
      var paid = $("input[name=paid_by]:checked", deliver);
      var op = { id: uuid(), kind: "delivery", data: { lines: lines, supplier: deliver.supplier.value, paid_by: paid ? paid.value : "cash", note: deliver.note.value, at: new Date().toISOString() } };
      var btns = [$("#dsave"), $("#dbarsave")];
      busy(btns, true);
      window.LJ.save([op], function (body) {
        if (body.offline) {
          dLines = {}; dOrder = [];
          busy(btns, false);
          draw();
          return;
        }
        window.location.href = deliver.getAttribute("data-after") + "?received=" + encodeURIComponent((body.results[0] || {}).label || "");
      }, function () { busy(btns, false); });
    }
    on(deliver, "submit", save);
    on($("#dbarsave"), "click", save);
    draw();
  }

  /* New product: the tiles update as the name, units and prices are typed */
  var pv = $("[data-preview]");
  var pform = document.getElementById("productform");
  if (pv && pform) {
    var drawPreview = function () {
      var name = (pform.name.value || "").trim();
      $$("[data-pv-name]", pv).forEach(function (el) { if (name) { el.textContent = name; } });
      $("[data-pv-unit]", pv).textContent = pform.unit_name ? pform.unit_name.value : "";
      $("[data-pv-pack]", pv).textContent = pform.pack_name ? pform.pack_name.value : "";
      $("[data-pv-retail]", pv).textContent = money(parseInt((pform.retail_price.value || "0").replace(/\D/g, ""), 10) || 0);
      $("[data-pv-whole]", pv).textContent = money(parseInt((pform.wholesale_price.value || "0").replace(/\D/g, ""), 10) || 0);
    };
    $$("input", pform).forEach(function (i) { on(i, "input", drawPreview); });
    drawPreview();
  }

  /* Quick choices that fill a box: credit limit and days to pay back */
  $$("[data-fill-for]").forEach(function (group) {
    var box = group.parentNode.querySelector('input[name="' + group.getAttribute("data-fill-for") + '"]');
    if (!box) { return; }
    var mark = function () { $$("[data-set]", group).forEach(function (b) { b.classList.toggle("on", b.getAttribute("data-set") === box.value.replace(/\D/g, "")); b.classList.toggle("dark", b.getAttribute("data-set") === box.value.replace(/\D/g, "")); }); };
    $$("[data-set]", group).forEach(function (b) {
      on(b, "click", function () { if (box.readOnly) { return; } box.value = b.getAttribute("data-set"); mark(); });
    });
    on(box, "input", mark);
    mark();
  });

  /* Plus and minus beside each note count */
  $$(".stepper").forEach(function (box) {
    var input = $("input", box);
    $$("[data-step]", box).forEach(function (b) {
      on(b, "click", function () {
        var v = Math.max(0, (parseInt(input.value || "0", 10) || 0) + Number(b.getAttribute("data-step")));
        input.value = v ? String(v) : "";
        input.dispatchEvent(new Event("input", { bubbles: true }));
      });
    });
  });

  /* Download a report: the period moves by day, week or month with the arrows */
  var dl = $("[data-download]");
  if (dl) {
    var size = "month", from = new Date(dl.from.value + "T00:00:00");
    var iso = function (d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); };
    var range = function () {
      var a = new Date(from), b;
      if (size === "day") { b = new Date(a); }
      else if (size === "week") { a.setDate(a.getDate() - ((a.getDay() + 6) % 7)); b = new Date(a); b.setDate(a.getDate() + 6); }
      else { a = new Date(a.getFullYear(), a.getMonth(), 1); b = new Date(a.getFullYear(), a.getMonth() + 1, 0); }
      var today = new Date(); today.setHours(0, 0, 0, 0);
      if (b > today) { b = today; }
      return [a, b];
    };
    var paint = function () {
      var r = range(), opts = { day: "numeric", month: "short", year: "numeric" };
      var lang = document.documentElement.lang === "sw" ? "sw-TZ" : "en-GB";
      dl.from.value = iso(r[0]);
      dl.to.value = iso(r[1]);
      var label = r[0].toLocaleDateString(lang, opts) + (size === "day" ? "" : " - " + r[1].toLocaleDateString(lang, opts));
      $("[data-period-label]", dl).textContent = label;
      $("[data-out-period]", dl).textContent = label;
      var kind = ($("input[name=kind]:checked", dl) || {}).value || "summary";
      $("[data-out-title]", dl).textContent = ($("input[name=kind]:checked", dl) || {}).getAttribute("data-title") || "";
      $$("[data-for]", dl).forEach(function (li) { li.style.display = li.getAttribute("data-for").split(" ").indexOf(kind) >= 0 ? "" : "none"; });
      $("[data-shift='1']", dl).disabled = r[1] >= new Date(new Date().setHours(0, 0, 0, 0));
    };
    $$("[data-size]", dl).forEach(function (b) {
      on(b, "click", function () { size = b.getAttribute("data-size"); $$("[data-size]", dl).forEach(function (x) { x.classList.toggle("on", x === b); }); paint(); });
    });
    $$("[data-shift]", dl).forEach(function (b) {
      on(b, "click", function () {
        var n = Number(b.getAttribute("data-shift"));
        if (size === "day") { from.setDate(from.getDate() + n); } else if (size === "week") { from.setDate(from.getDate() + 7 * n); } else { from = new Date(from.getFullYear(), from.getMonth() + n, 1); }
        paint();
      });
    });
    $$("input[name=kind]", dl).forEach(function (i) { on(i, "change", paint); });
    paint();
  }

  /* Close the day: count notes and see the difference */
  var close = document.getElementById("closeday");
  if (close) {
    var expected = Number(close.getAttribute("data-expected")) || 0;
    function count() {
      var t = 0;
      $$("[data-face]", close).forEach(function (i) { t += (parseInt(i.value || "0", 10) || 0) * Number(i.getAttribute("data-face")); $(".sub", i.closest(".item")).textContent = money((parseInt(i.value || "0", 10) || 0) * Number(i.getAttribute("data-face"))); });
      t += parseInt(($("[name=coins]", close) || {}).value || "0", 10) || 0;
      $("#counted").textContent = money(t);
      var d = t - expected;
      var el = $("#diff");
      el.textContent = (d > 0 ? "+" : "") + money(d);
      el.className = d === 0 ? "green" : (Math.abs(d) >= 2000 ? "red" : "");
    }
    $$("input", close).forEach(function (i) { on(i, "input", count); });
    count();
  }

  /* Product form: pack fields and live profit */
  var pform = document.getElementById("productform");
  if (pform) {
    function kind() {
      var k = ($('input[name="kind"]:checked', pform) || {}).value || "piece";
      $$(".packonly", pform).forEach(function (el) { el.style.display = k === "pack" ? "" : "none"; });
      var size = parseFloat(pform.pack_size.value || "1") || 1;
      if (k !== "pack") { size = 1; }
      var buy = parseFloat(pform.buy_price.value || "0") || 0;
      var retail = parseFloat(pform.retail_price.value || "0") || 0;
      var whole = parseFloat(pform.wholesale_price.value || "0") || 0;
      var unitCost = buy / size;
      $("#rprofit").textContent = retail ? money(retail - unitCost) + " (" + Math.round((retail - unitCost) / retail * 100) + "%)" : "-";
      $("#wprofit").textContent = whole ? money(whole - buy) + " (" + Math.round((whole - buy) / whole * 100) + "%)" : "-";
    }
    $$("input", pform).forEach(function (i) { on(i, "input", kind); on(i, "change", kind); });
    kind();
  }

  /* Expense: a saved item fills the form in one tap */
  $$("[data-saved]").forEach(function (b) {
    on(b, "click", function () {
      var f = document.getElementById("expenseform");
      f.category.value = b.getAttribute("data-category");
      f.amount.value = b.getAttribute("data-amount");
      f.paid_from.value = b.getAttribute("data-paid");
      f.note.value = b.getAttribute("data-name");
      f.amount.focus();
    });
  });

  /* Site header: the section in view is marked in the menus, and the back-to-top button shows how far down the page is */
  var head = $("[data-head]");
  if (head) {
    var spies = $$("[data-spy]");
    var place = function () {
      $$(".spy", head).forEach(function (pill) {
        var on = $("a.on", pill.parentNode);
        if (on && on.offsetWidth) {
          pill.style.left = on.offsetLeft + "px";
          pill.style.width = on.offsetWidth + "px";
          pill.style.top = on.offsetTop + "px";
          pill.style.height = on.offsetHeight + "px";
          pill.className = "spy in";
        } else {
          pill.className = "spy";
        }
      });
    };
    var mark = function (id) {
      spies.forEach(function (a) { a.className = a.getAttribute("data-spy") === id ? "on" : ""; });
      place();
    };
    var sections = [];
    spies.forEach(function (a) {
      var el = document.getElementById(a.getAttribute("data-spy"));
      if (el && sections.indexOf(el) < 0) { sections.push(el); }
    });
    if (sections.length && "IntersectionObserver" in window) {
      var watch = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) { if (entry.isIntersecting) { mark(entry.target.id); } });
      }, {rootMargin: "-40% 0px -55% 0px"});
      sections.forEach(function (el) { watch.observe(el); });
    }
    var top = $("[data-totop]");
    var calmScroll = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var ticking = false;
    var onScroll = function () {
      var y = window.pageYOffset;
      if (y < 120) { mark(""); }
      if (top) {
        var travel = document.documentElement.scrollHeight - window.innerHeight;
        top.classList.toggle("in", y > 600);
        top.style.setProperty("--done", String(100 - Math.round(travel > 0 ? (y / travel) * 100 : 0)));
      }
      ticking = false;
    };
    window.addEventListener("scroll", function () {
      if (!ticking) { ticking = true; window.requestAnimationFrame(onScroll); }
    }, {passive: true});
    window.addEventListener("resize", place);
    if (top) {
      top.addEventListener("click", function (ev) {
        ev.preventDefault();
        window.scrollTo({top: 0, behavior: calmScroll ? "auto" : "smooth"});
      });
    }
    onScroll();
  }

  /* Sidebar search. The website looks through its own page; the shop app asks the server.
     Results are built with text nodes only, so nothing typed or stored is read as markup. */
  $$("[data-find-site], [data-find-app]").forEach(function (form) {
    var input = $("[data-find-input]", form), out = $("[data-find-out]", form);
    var url = form.getAttribute("data-find-app"), none = form.getAttribute("data-none") || "";
    var timer = null, asked = 0, picked = -1;
    var show = function (groups) {
      while (out.firstChild) { out.removeChild(out.firstChild); }
      picked = -1;
      var any = false;
      groups.forEach(function (g) {
        if (!g.items.length) { return; }
        any = true;
        var head = document.createElement("div");
        head.className = "sg";
        head.textContent = g.label;
        out.appendChild(head);
        g.items.forEach(function (item) {
          var a = document.createElement("a");
          a.href = item.url;
          var b = document.createElement("b");
          b.textContent = item.label;
          a.appendChild(b);
          if (item.note) { var sm = document.createElement("small"); sm.textContent = item.note; a.appendChild(sm); }
          on(a, "click", function () { out.hidden = true; if (phoneMenu()) { drawer(false); } });
          out.appendChild(a);
        });
      });
      if (!any) { var n = document.createElement("div"); n.className = "none"; n.textContent = none; out.appendChild(n); }
      out.hidden = false;
    };
    var siteIndex = null;
    var local = function (q) {
      if (!siteIndex) {
        siteIndex = [];
        $$("main section[id], main [id=home]").forEach(function (sec) {
          var title = $("h1, h2", sec);
          var where = title ? title.textContent.trim() : "";
          $$("h1, h2, h3, p, li, b", sec).forEach(function (el) {
            var text = el.textContent.replace(/\s+/g, " ").trim();
            if (text.length > 2) { siteIndex.push({text: text, where: where, url: "#" + sec.id}); }
          });
        });
      }
      var low = q.toLowerCase(), hits = [], seen = {};
      siteIndex.forEach(function (row) {
        var at = row.text.toLowerCase().indexOf(low);
        if (at >= 0 && hits.length < 6 && !seen[row.text]) {
          seen[row.text] = true;
          var from = Math.max(0, at - 30);
          var bit = (from ? "..." : "") + row.text.substr(from, 70) + (row.text.length > from + 70 ? "..." : "");
          hits.push({label: bit, note: row.where !== row.text ? row.where : "", url: row.url});
        }
      });
      var links = [];
      $$(".site-side nav a").forEach(function (a) {
        if (a.textContent.toLowerCase().indexOf(low) >= 0) { links.push({label: a.textContent.trim(), url: a.getAttribute("href")}); }
      });
      show([{label: form.getAttribute("data-links") || "", items: links}, {label: form.getAttribute("data-here") || "", items: hits}]);
    };
    var remote = function (q) {
      var ticket = ++asked;
      var xhr = new XMLHttpRequest();
      xhr.open("GET", url + "?q=" + encodeURIComponent(q));
      xhr.setRequestHeader("Accept", "application/json");
      xhr.onload = function () {
        if (ticket !== asked || xhr.status !== 200) { return; }
        try { show(JSON.parse(xhr.responseText).groups || []); } catch (err) { out.hidden = true; }
      };
      xhr.send();
    };
    on(input, "input", function () {
      var q = input.value.trim();
      clearTimeout(timer);
      if (q.length < 2) { out.hidden = true; return; }
      timer = setTimeout(function () { if (url) { remote(q); } else { local(q); } }, url ? 220 : 80);
    });
    on(input, "keydown", function (e) {
      var links = $$("a", out);
      if (e.key === "Escape") { out.hidden = true; input.blur(); return; }
      if (!links.length || out.hidden) { return; }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        picked = (picked + (e.key === "ArrowDown" ? 1 : links.length - 1)) % links.length;
        links.forEach(function (a, k) { a.className = k === picked ? "hl" : ""; });
      }
    });
    on(form, "submit", function (e) {
      e.preventDefault();
      var links = $$("a", out);
      var go = links[picked >= 0 ? picked : 0];
      if (go) { go.click(); window.location.href = go.href; }
    });
    on(document, "click", function (e) { if (!form.contains(e.target)) { out.hidden = true; } });
  });

  /* Estimates: while the server works the numbers out, show the working card and name each step */
  var compute = $("[data-compute]");
  if (compute) {
    compute.addEventListener("submit", function () {
      var card = $("[data-computing]"), results = $("[data-results]"), say = $("[data-steps]");
      if (!card) { return; }
      if (results) { results.style.display = "none"; }
      card.hidden = false;
      setTimeout(function () { $$("button", compute).forEach(function (b) { b.disabled = true; }); }, 0);
      var steps = (say.getAttribute("data-steps") || "").split("|"), n = 0;
      setInterval(function () {
        n = (n + 1) % steps.length;
        say.style.opacity = "0";
        setTimeout(function () { say.textContent = steps[n]; say.style.opacity = "1"; }, 300);
      }, 1100);
    });
  }

  // Sign-in drawing: the phone's total counts up once the phone has slid in, then a new sale comes in now and then.
  var calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // On phones the drawing is scaled to the width of the form.
  var fits = document.querySelectorAll("[data-fit]");
  var fit = function () {
    for (var f = 0; f < fits.length; f++) {
      if (fits[f].clientWidth) { fits[f].style.setProperty("--k", String(Math.min(fits[f].clientWidth / 590, 1))); }
    }
  };
  if (fits.length) { fit(); window.addEventListener("resize", fit); }
  var scenes = document.querySelectorAll(".scene");
  for (var sc = 0; sc < scenes.length && !calm; sc++) { liveScene(scenes[sc]); }
  function liveScene(scene) {
  var tick = scene.querySelector("[data-tick]");
  var list = tick && scene.querySelector(".phone ul");
  if (tick && list) {
    var fmt = function (n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); };
    var total = parseInt(tick.getAttribute("data-tick"), 10) || 0;
    var count = function (from, to, ms) {
      var start = null;
      var step = function (t) {
        if (start === null) { start = t; }
        var k = Math.min((t - start) / ms, 1);
        tick.textContent = fmt(Math.round((from + (to - from) * (1 - Math.pow(1 - k, 3))) / 100) * 100);
        if (k < 1) { window.requestAnimationFrame(step); } else { tick.textContent = fmt(to); }
      };
      window.requestAnimationFrame(step);
    };
    var cash = list.querySelector("em:not(.cr)");
    var credit = list.querySelector("em.cr");
    var words = {cash: cash ? cash.textContent : "", credit: credit ? credit.textContent : ""};
    var pool = [["Unga wa sembe 5kg", 9500, "cash"], ["Mafuta ya kupikia 1L", 5200, "cash"], ["Sabuni ya kipande", 1500, "cash"],
      ["Maharage 2kg", 7000, "credit"], ["Chumvi 1kg", 1000, "cash"], ["Mchele wa 2800 x 2", 5600, "cash"], ["Chai majani", 2500, "cash"],
      ["Soda 500ml x 6", 6000, "cash"], ["Unga wa ngano 2kg", 4400, "credit"], ["Sukari 1kg", 3000, "cash"]];
    var next = 0;
    var saved = scene.querySelector(".saved");
    var stotal = tick.parentNode;
    var sale = function () {
      if (document.hidden || !scene.offsetParent) { return; }
      var item = pool[next % pool.length];
      next += 1;
      var li = document.createElement("li");
      var name = document.createElement("span");
      var how = document.createElement("em");
      var amount = document.createElement("b");
      name.textContent = item[0];
      how.textContent = words[item[2]];
      if (item[2] === "credit") { how.className = "cr"; }
      amount.textContent = fmt(item[1]);
      li.appendChild(name); li.appendChild(how); li.appendChild(amount);
      li.className = "new";
      var last = list.lastElementChild;
      if (last) {
        last.className = "go";
        setTimeout(function () { if (last.parentNode) { last.parentNode.removeChild(last); } }, 450);
      }
      list.insertBefore(li, list.firstChild);
      var from = total;
      total += item[1];
      stotal.className = "stotal";
      void stotal.offsetWidth;
      stotal.className = "stotal bump";
      count(from, total, 900);
      if (saved) { saved.className = "saved"; void saved.offsetWidth; saved.className = "saved again"; }
    };
    tick.textContent = "0";
    setTimeout(function () {
      count(0, total, 1100);
      var later = function () { setTimeout(function () { sale(); later(); }, 5200 + Math.floor(Math.random() * 2600)); };
      setTimeout(later, 2600);
    }, 2000);
  }
  }
  listBoxes();
})();
