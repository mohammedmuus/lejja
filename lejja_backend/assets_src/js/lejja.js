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
  var bar = $(".mbar");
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
  window.LJ.save = function (ops, done) {
    send(ops, function (body) {
      var bad = (body.results || []).filter(function (r) { return !r.ok; });
      if (bad.length) { toast(bad[0].error, "error"); return; }
      done(body);
    }, function (msg, status) {
      if (status === 0) {
        var q = queued();
        store(QUEUE, JSON.stringify(q.concat(ops)));
        toast(word("No internet. Saved here and will send when online."));
        done({ results: [], offline: true });
      } else { toast(msg, "error"); }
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

    function priceOf(p) { return channel === "wholesale" ? p.wholesale_price : p.retail_price; }
    function show() {
      var q = (search && search.value || "").toLowerCase();
      $$(".tile", sell).forEach(function (t) {
        var p = byId[t.getAttribute("data-id")];
        var fits = (channel === "wholesale" ? p.sells_wholesale : p.sells_retail);
        var match = !q || p.name.toLowerCase().indexOf(q) >= 0 || (p.barcode && p.barcode === q);
        var inCat = cat === "all" || p.category === cat;
        t.style.display = fits && match && inCat ? "" : "none";
        $("strong", t).textContent = money(priceOf(p));
        $(".unit", t).textContent = channel === "wholesale" && p.kind === "pack" ? p.pack_name : p.unit_name;
      });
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
    $$(".tile", sell).forEach(function (t) {
      on(t, "click", function () {
        var id = t.getAttribute("data-id"), p = byId[id];
        var mode = channel === "wholesale" && p.kind === "pack" ? "pack" : "unit";
        if (!cart[id]) { cart[id] = { qty: 0, price: priceOf(p), mode: mode }; order.push(id); }
        cart[id].qty = Math.round((cart[id].qty + 1) * 1000) / 1000;
        draw();
      });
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
    $$('input[name="method"]', sell).forEach(function (r) {
      on(r, "change", function () { $("#customerbox").style.display = r.value === "credit" && r.checked ? "" : "none"; });
    });
    on($("#clear"), "click", function () { cart = {}; order = []; draw(); });
    on($("#save"), "click", function () {
      var method = ($('input[name="method"]:checked', sell) || {}).value || "cash";
      var customer = ($("#customer") || {}).value || null;
      if (method === "credit" && !customer) { toast(word("Pick the customer for a sale on credit."), "error"); return; }
      var lines = order.filter(function (id) { return cart[id]; }).map(function (id) { return { product: id, mode: cart[id].mode, qty: String(cart[id].qty), price: cart[id].price }; });
      var op = { id: uuid(), kind: "sale", data: { lines: lines, channel: channel, method: method, customer: method === "credit" ? customer : null,
        discount: parseInt(($("#discount") || {}).value || "0", 10) || 0, at: new Date().toISOString() } };
      $("#save").disabled = true;
      window.LJ.save([op], function (body) {
        var r = (body.results || [])[0];
        cart = {}; order = [];
        draw();
        if (body.offline) { return; }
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
  var deliver = document.getElementById("deliver");
  if (deliver) {
    var tpl = document.getElementById("rowtpl");
    function sum() {
      var t = 0;
      $$(".drow", deliver).forEach(function (r) {
        var sel = $("select", r), opt = sel.options[sel.selectedIndex];
        var size = parseFloat(opt && opt.getAttribute("data-size") || "1") || 1;
        var packs = parseFloat($(".packs", r).value || "0") || 0, units = parseFloat($(".units", r).value || "0") || 0;
        var cost = parseFloat($(".cost", r).value || "0") || 0;
        var amount = Math.round(cost * (packs + units / size));
        $(".amount", r).textContent = money(amount);
        t += amount;
      });
      $("#dtotal").textContent = money(t);
    }
    function wire(r) {
      on($("select", r), "change", function () {
        var opt = this.options[this.selectedIndex];
        $(".cost", r).value = opt.getAttribute("data-cost") || "";
        $(".packlabel", r).textContent = opt.getAttribute("data-pack") || "";
        sum();
      });
      $$("input", r).forEach(function (i) { on(i, "input", sum); });
      on($(".drop", r), "click", function () { if ($$(".drow", deliver).length > 1) { r.parentNode.removeChild(r); sum(); } });
    }
    $$(".drow", deliver).forEach(wire);
    on($("#addrow"), "click", function () {
      var r = tpl.content.firstElementChild.cloneNode(true);
      $("#drows").appendChild(r);
      wire(r);
    });
    on(deliver, "submit", function (e) {
      e.preventDefault();
      var lines = [];
      $$(".drow", deliver).forEach(function (r) {
        var p = $("select", r).value;
        if (!p) { return; }
        lines.push({ product: p, packs: $(".packs", r).value || "0", units: $(".units", r).value || "0", cost_pack: $(".cost", r).value || "0" });
      });
      if (!lines.length) { toast(word("Add at least one product."), "error"); return; }
      var op = { id: uuid(), kind: "delivery", data: { lines: lines, supplier: deliver.supplier.value, paid_by: deliver.paid_by.value, note: deliver.note.value, at: new Date().toISOString() } };
      window.LJ.save([op], function (body) {
        if (body.offline) { return; }
        window.location.href = deliver.getAttribute("data-after") + "?received=" + encodeURIComponent((body.results[0] || {}).label || "");
      });
    });
    sum();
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
})();
