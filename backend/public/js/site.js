(function () {
  var L = document.body.dataset.lang || "tr";
  var menu = document.querySelector("[data-menu]"), links = document.querySelector("[data-links]");
  if (menu && links) menu.addEventListener("click", function () { var o = links.classList.toggle("open"); menu.setAttribute("aria-expanded", o ? "true" : "false"); });
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-copy]");
    if (!b) return;
    navigator.clipboard && navigator.clipboard.writeText(b.dataset.copy).then(function () {
      b.classList.add("done"); var t = b.textContent; b.textContent = L === "tr" ? "Kopyalandı" : "Copied";
      setTimeout(function () { b.classList.remove("done"); b.textContent = t; }, 1600);
    });
  });
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (es) { es.forEach(function (x) { if (x.isIntersecting) { x.target.classList.add("in"); io.unobserve(x.target); } }); }, { rootMargin: "0px 0px -8% 0px" });
    document.querySelectorAll(".reveal").forEach(function (el) { io.observe(el); });
  } else document.querySelectorAll(".reveal").forEach(function (el) { el.classList.add("in"); });
  // signed-in nav
  try {
    if (localStorage.getItem("qjc_token")) {
      var a = document.querySelector("[data-auth-link]");
      if (a) { a.textContent = L === "tr" ? "Hesabım" : "Account"; a.href = L === "tr" ? "/hesap" : "/account"; }
    }
  } catch (e) {}
  // skills filter
  var grid = document.querySelector("[data-skill-grid]");
  if (grid) {
    var input = document.querySelector("[data-skill-search]"), chips = document.querySelector("[data-chips]"), empty = document.querySelector("[data-skill-empty]");
    var cat = "", items = Array.prototype.slice.call(grid.children);
    var q0 = new URLSearchParams(location.search).get("q"); if (q0 && input) input.value = q0;
    function apply() {
      var q = (input.value || "").toLowerCase().trim().split(/\s+/).filter(Boolean), n = 0;
      items.forEach(function (it) {
        var ok = (!cat || it.dataset.cat === cat) && q.every(function (t) { return it.dataset.text.indexOf(t) >= 0; });
        it.classList.toggle("hidden", !ok); if (ok) n++;
      });
      empty.classList.toggle("hidden", n > 0);
    }
    input.addEventListener("input", apply);
    chips.addEventListener("click", function (e) {
      var b = e.target.closest("button"); if (!b) return;
      chips.querySelectorAll("button").forEach(function (x) { x.classList.remove("on"); }); b.classList.add("on"); cat = b.dataset.cat; apply();
    });
    apply();
  }
  // copy buttons inside prose code blocks
  document.querySelectorAll(".prose pre").forEach(function (pre) {
    var b = document.createElement("button"); b.className = "copy"; b.type = "button"; b.textContent = "Copy";
    b.style.cssText = "position:absolute;top:10px;right:10px"; b.dataset.copy = pre.innerText; pre.appendChild(b);
  });
})();
