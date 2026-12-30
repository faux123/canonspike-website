// Settings page: one emulator at a time. Plain script, after the apps region inside .tool.
(() => {
  const root = document.documentElement;
  const store = {
    get: (k) => { try { return localStorage.getItem(k) || ""; } catch { return ""; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window: works for this visit */ } }
  };
  const chip = () => root.dataset.gpu || "";
  const has = (el, g) => !g || (el.dataset.gpu || "").split(" ").includes(g);
  const emus = [...document.querySelectorAll(".emu")];
  const links = [...document.querySelectorAll(".rail a")];
  const chipBox = document.querySelector(".mychip");

  // Pale links: a screen reader hears the same sentence that the panel shows.
  const describe = () => {
    for (const a of links) { if (chip() && !has(a, chip())) a.setAttribute("aria-description", document.querySelector(a.hash + " .nochip")?.textContent ?? ""); else a.removeAttribute("aria-description"); }
  };
  describe();

  // the visitor chose an emulator themselves (hash or click): never swap it away
  let byVisitor = !!emus.some((e) => "#" + e.id === location.hash);
  const show = (id) => {
    const emu = emus.find((e) => e.id === id);
    if (!emu) return;
    for (const e of emus) e.classList.toggle("now", e === emu);
    for (const a of links) {
      const on = a.hash === "#" + emu.id;
      if (on) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
    }
    // scroll only the rail, never the page
    const rail = emu.closest(".tool")?.querySelector(".rail");
    const a = links.find((x) => x.hash === "#" + emu.id);
    if (rail && a && rail.scrollWidth > rail.clientWidth) {
      const l = a.offsetLeft - rail.offsetLeft;
      if (l < rail.scrollLeft || l + a.offsetWidth > rail.scrollLeft + rail.clientWidth) rail.scrollLeft = l - 16;
    }
  };

  // a chosen emulator starts in view, also when the page was scrolled down
  const inView = () => { const e = document.querySelector(".emu.now"), h = document.querySelector("header"); if (e && e.getBoundingClientRect().top < (h?.offsetHeight ?? 0)) scrollTo({ top: 0, behavior: "instant" }); };

  // choose: hash, else stored, else first link with the chip, else first.
  // Without a visitor choice, an emulator that lacks the chip is replaced by the first one that has it.
  const fromHash = emus.find((e) => "#" + e.id === location.hash);
  let id = fromHash?.id || store.get("emu");
  const target = emus.find((e) => e.id === id);
  if (!target || (!byVisitor && chip() && !has(target, chip()))) {
    id = (links.find((a) => has(a, chip())) ?? links[0])?.hash.slice(1);
  }
  if (id) show(id);

  for (const a of links) a.addEventListener("click", (e) => {
    e.preventDefault();
    byVisitor = true;
    show(a.hash.slice(1));
    inView();
    history.replaceState(null, "", a.hash);
    store.set("emu", a.hash.slice(1));
  });
  addEventListener("hashchange", () => { if (emus.some((e) => "#" + e.id === location.hash)) { show(location.hash.slice(1)); inView(); } });

  // chip picks in .menu and .ask
  const pressed = () => {
    for (const b of document.querySelectorAll("[data-pick]")) b.setAttribute("aria-pressed", String(b.dataset.pick === chip()));
  };
  pressed();
  for (const b of document.querySelectorAll("[data-pick]")) b.addEventListener("click", () => {
    root.dataset.gpu = b.dataset.pick;
    store.set("gpu", b.dataset.pick);
    const u = new URL(location.href);
    if (u.searchParams.has("gpu")) { u.searchParams.set("gpu", b.dataset.pick); history.replaceState(null, "", u); }
    pressed();
    describe();
    // a chip pick is not an emulator choice: swap a shown emulator that lacks the chip
    const now = emus.find((e) => e.classList.contains("now"));
    if (!byVisitor && now && !has(now, chip())) {
      const first = links.find((a) => has(a, chip()));
      if (first) { id = first.hash.slice(1); show(id); history.replaceState(null, "", first.hash); store.set("emu", id); }
    }
    if (chipBox) chipBox.open = false;
    if (b.closest(".menu")) chipBox?.querySelector("summary")?.focus();
    else {
      const h = document.querySelector(".emu.now h3");
      if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
    }
  });

  // chip menu: outside click + Escape close it
  document.addEventListener("click", (e) => { if (chipBox?.open && !chipBox.contains(e.target)) chipBox.open = false; });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && chipBox?.open) chipBox.open = false; });

  // symptom buttons: one answer open at a time
  for (const b of document.querySelectorAll(".fix button")) {
    const ans = document.getElementById(b.getAttribute("aria-controls"));
    if (ans) ans.hidden = true;
    b.addEventListener("click", () => {
      const was = b.getAttribute("aria-expanded") === "true";
      for (const x of document.querySelectorAll(".fix button")) {
        x.setAttribute("aria-expanded", "false");
        const a = document.getElementById(x.getAttribute("aria-controls"));
        if (a) a.hidden = true;
      }
      if (!was && ans) { b.setAttribute("aria-expanded", "true"); ans.hidden = false; ans.scrollIntoView({ block: "nearest" }); }
    });
  }
})();
