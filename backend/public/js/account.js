(function () {
  var L = document.body.dataset.lang || "tr";
  var tr = L === "tr";
  var P = { account: tr ? "/hesap" : "/account", login: tr ? "/giris" : "/login" };
  var msgEl = document.querySelector("[data-msg]");
  function tok() { try { return localStorage.getItem("qjc_token"); } catch (e) { return null; } }
  function setTok(t) { try { t ? localStorage.setItem("qjc_token", t) : localStorage.removeItem("qjc_token"); } catch (e) {} }
  function msg(text, ok) { if (!msgEl) return alert(text); msgEl.textContent = text; msgEl.className = "msg show " + (ok ? "ok" : "err"); msgEl.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
  function api(method, path, body) {
    var h = { "Content-Type": "application/json" }; var t = tok(); if (t) h.Authorization = "Bearer " + t;
    return fetch("/api" + path, { method: method, headers: h, body: body ? JSON.stringify(body) : undefined }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) { var e = new Error((j.error && j.error.message) || ("HTTP " + r.status)); e.code = j.error && j.error.code; e.status = r.status; throw e; }
        return j;
      });
    });
  }
  var ERR = {
    invalid_credentials: tr ? "E-posta veya şifre hatalı." : "Email or password is incorrect.",
    totp_required: tr ? "Doğrulama kodunu gir." : "Enter your verification code.",
    invalid_totp: tr ? "Doğrulama kodu hatalı." : "The verification code is incorrect.",
    email_taken: tr ? "Bu e-posta ile zaten bir hesap var." : "An account with this email already exists.",
    weak_password: tr ? "Şifre en az 8 karakter olmalı." : "Password must be at least 8 characters.",
    invalid_email: tr ? "Geçerli bir e-posta gir." : "Enter a valid email.",
    rate_limited: tr ? "Çok fazla deneme. Biraz bekle." : "Too many attempts. Please wait.",
    invalid_pin: tr ? "Terminal ID veya PIN hatalı / süresi dolmuş." : "Terminal ID or PIN is invalid / expired.",
    qr_invalid: tr ? "QR kodu geçersiz veya süresi dolmuş." : "QR code is invalid or expired.",
    invalid_code: tr ? "Kod hatalı veya süresi dolmuş." : "Code is invalid or expired."
  };
  function emsg(e) { return ERR[e.code] || e.message; }
  function data(form) { var o = {}; new FormData(form).forEach(function (v, k) { o[k] = String(v).trim(); }); return o; }
  function busy(form, on) { var b = form.querySelector("button[type=submit]"); if (b) b.disabled = on; }
  function bind(name, fn) { var f = document.querySelector('[data-form="' + name + '"]'); if (!f) return; f.addEventListener("submit", function (ev) { ev.preventDefault(); busy(f, true); Promise.resolve(fn(data(f), f)).catch(function (e) { msg(emsg(e)); }).then(function () { busy(f, false); }); }); }

  // ---- login
  bind("login", function (d, f) {
    var body = { email: d.email, password: d.password, client: "web", device_name: "Web" };
    if (d.totp) body.totp = d.totp;
    return api("POST", "/auth/login", body).then(function (r) { setTok(r.token); location.href = P.account + location.search; })
      .catch(function (e) { if (e.code === "totp_required") { f.querySelector("[data-totp]").classList.remove("hidden"); f.querySelector("#totp").focus(); } throw e; });
  });
  bind("signup", function (d) {
    return api("POST", "/auth/signup", { name: d.name, email: d.email, password: d.password, client: "web", device_name: "Web", lang: L })
      .then(function (r) { setTok(r.token); location.href = P.account; });
  });
  var resetEmail = "";
  bind("reset-request", function (d, f) {
    resetEmail = d.email;
    return api("POST", "/auth/reset/request", { email: d.email }).then(function () {
      msg(tr ? "Hesap varsa, 6 haneli kod oturum açık cihazlarına bildirim olarak gönderildi." : "If the account exists, a 6-digit code was sent to your signed-in devices as a notification.", true);
      f.classList.add("hidden"); document.querySelector('[data-form="reset-confirm"]').classList.remove("hidden");
    });
  });
  bind("reset-confirm", function (d) {
    return api("POST", "/auth/reset/confirm", { email: resetEmail, code: d.code, new_password: d.new_password }).then(function () {
      msg(tr ? "Şifren değişti. Şimdi giriş yapabilirsin." : "Password changed. You can sign in now.", true);
      setTimeout(function () { location.href = P.login; }, 1400);
    });
  });

  // ---- account
  var acc = document.querySelector("[data-account]");
  if (!acc) return;
  if (!tok()) { location.replace(P.login + location.search); return; }
  var me = null;
  function fmt(iso) { if (!iso) return "—"; try { return new Date(iso).toLocaleString(tr ? "tr-TR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }); } catch (e) { return iso; } }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  var ICON = { cli: '<path d="m4 17 6-6-6-6"/><path d="M12 19h8"/>', mobile: '<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M11 18h2"/>', web: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>' };
  function render() {
    acc.querySelectorAll("[data-u]").forEach(function (el) { el.textContent = me[el.dataset.u] || ""; });
    document.getElementById("pname").value = me.name; document.getElementById("plang").value = (me.prefs && me.prefs.lang) || "tr";
    document.querySelector("[data-2fa-on]").classList.toggle("hidden", !me.totp_enabled);
    document.querySelector("[data-2fa-off]").classList.toggle("hidden", !!me.totp_enabled);
    document.querySelector("[data-2fa-setupbox]").classList.add("hidden");
  }
  function loadDevices() {
    return api("GET", "/devices").then(function (list) {
      var box = document.querySelector("[data-devices]");
      if (!list.length) { box.innerHTML = '<p class="muted">—</p>'; return; }
      box.innerHTML = list.map(function (d) {
        return '<div class="dev"><div class="di"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">' + (ICON[d.client] || ICON.web) + '</svg></div><div class="dn"><b>' + esc(d.device_name) + (d.current ? ' <span class="pill o">' + (tr ? "bu cihaz" : "this device") + "</span>" : "") + (d.owner === "paired" ? ' <span class="pill">' + esc(d.terminal_id || "paired") + "</span>" : "") + '</b><small><span class="on-dot' + (d.online ? " on" : "") + '"></span>' + (d.online ? (tr ? "Çevrimiçi" : "Online") : (tr ? "Son görülme: " : "Last seen: ") + fmt(d.last_seen)) + " · " + esc(d.client) + (d.cwd ? " · " + esc(d.cwd) : "") + "</small></div>" + (d.owner === "self" && !d.current ? '<button class="btn btn-danger btn-sm" data-revoke="' + esc(d.id) + '">' + (tr ? "Kaldır" : "Remove") + "</button>" : "") + "</div>";
      }).join("");
    });
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-revoke]");
    if (b) { if (!confirm(tr ? "Bu cihazın oturumu kapatılsın mı?" : "Sign this device out?")) return; api("DELETE", "/devices/" + b.dataset.revoke).then(loadDevices).catch(function (er) { msg(emsg(er)); }); }
  });
  api("GET", "/me").then(function (r) {
    me = r.user; render(); loadDevices();
    var qr = new URLSearchParams(location.search).get("qr");
    if (qr) { document.getElementById("qrc").value = qr; document.getElementById("qrc").scrollIntoView({ block: "center" }); }
  }).catch(function (e) { if (e.status === 401) { setTok(null); location.replace(P.login); } else msg(emsg(e)); });
  setInterval(function () { if (me) loadDevices().catch(function () {}); }, 20000);

  document.querySelector("[data-logout]").addEventListener("click", function () { api("POST", "/auth/logout").catch(function () {}).then(function () { setTok(null); location.href = P.login; }); });
  bind("profile", function (d) { return api("PATCH", "/me", { name: d.name, prefs: { lang: d.lang } }).then(function (r) { me = r.user; render(); msg(tr ? "Profil kaydedildi." : "Profile saved.", true); }); });
  bind("qr-approve", function (d, f) { return api("POST", "/auth/qr/approve", { code: d.code }).then(function (r) { f.reset(); msg((tr ? "Terminal girişi onaylandı: " : "Terminal sign-in approved: ") + r.device_name, true); loadDevices(); }); });
  bind("pair", function (d, f) { return api("POST", "/devices/pair/confirm", { terminal_id: d.terminal_id, pin: d.pin }).then(function (r) { f.reset(); msg((tr ? "Eşleştirildi: " : "Paired: ") + r.terminal.name + " (" + r.terminal.terminal_id + ")", true); loadDevices(); }); });
  document.querySelector("[data-2fa-setup]").addEventListener("click", function () {
    api("POST", "/auth/totp/setup").then(function (r) {
      document.querySelector("[data-2fa-qr]").innerHTML = r.qr_svg; document.querySelector("[data-2fa-secret]").textContent = r.secret;
      document.querySelector("[data-2fa-off]").classList.add("hidden"); document.querySelector("[data-2fa-setupbox]").classList.remove("hidden");
    }).catch(function (e) { msg(emsg(e)); });
  });
  bind("2fa-enable", function (d) { return api("POST", "/auth/totp/enable", { code: d.code }).then(function () { me.totp_enabled = true; render(); msg(tr ? "2FA açıldı." : "2FA enabled.", true); }); });
  bind("2fa-disable", function (d, f) { return api("POST", "/auth/totp/disable", { code: d.code }).then(function () { f.reset(); me.totp_enabled = false; render(); msg(tr ? "2FA kapatıldı." : "2FA disabled.", true); }); });
  bind("password", function (d, f) { return api("POST", "/auth/password/change", { current_password: d.current_password, new_password: d.new_password }).then(function () { f.reset(); msg(tr ? "Şifre değişti. Diğer cihazların oturumu kapatıldı." : "Password changed. Other devices were signed out.", true); loadDevices(); }); });
  bind("delete", function (d) {
    if (!confirm(tr ? "Hesabın ve tüm verilerin kalıcı olarak silinecek. Emin misin?" : "Your account and all data will be permanently deleted. Are you sure?")) return;
    return api("DELETE", "/account", { password: d.password }).then(function () { setTok(null); location.href = tr ? "/" : "/en"; });
  });
})();
