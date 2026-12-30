// Sets html.js and the remembered chip before the first paint; the rest is in settings-app.js.
const root = document.documentElement;
const KEY = "gpu";
const KNOWN = /^(mali-v(7|9|10)|adreno-[678])$/;
const read = () => { try { return localStorage.getItem(KEY) || ""; } catch { return ""; } };
const show = (gpu) => { if (KNOWN.test(gpu)) root.dataset.gpu = gpu; else delete root.dataset.gpu; };
root.classList.add("js");
show(new URLSearchParams(location.search).get("gpu") ?? read());
