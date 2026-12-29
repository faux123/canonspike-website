// GPU chooser on /drivers/settings/. Loaded in the head without defer, so a remembered choice is set before the first paint.
const root = document.documentElement;
const KEY = "gpu";
const KNOWN = /^(mali-v(7|9|10)|adreno-[678])$/;
const read = () => { try { return localStorage.getItem(KEY) || ""; } catch { return ""; } };
const show = (gpu) => { if (KNOWN.test(gpu)) root.dataset.gpu = gpu; else delete root.dataset.gpu; };
root.classList.add("js");
show(new URLSearchParams(location.search).get("gpu") ?? read());
addEventListener("DOMContentLoaded", () => {
  const box = document.querySelector(".chipbox");
  if (!box) return;
  const now = box.querySelector(`input[value="${root.dataset.gpu || ""}"]`);
  if (now) now.checked = true; else show("");
  box.addEventListener("change", (e) => {
    show(e.target.value);
    try { localStorage.setItem(KEY, e.target.value); } catch { /* private window: works for this visit */ }
  });
});