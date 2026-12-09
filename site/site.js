const root = document.documentElement;
const theme = document.querySelector("[data-theme-button]");
const system = window.matchMedia("(prefers-color-scheme: dark)");

function updateTheme() {
  const dark = (root.dataset.theme ?? (system.matches ? "dark" : "light")) === "dark";
  theme?.setAttribute("aria-pressed", String(dark));
}
try {
  const saved = localStorage.getItem("ghost-guard-theme");
  if (saved === "light" || saved === "dark") root.dataset.theme = saved;
} catch {}
updateTheme();
system.addEventListener("change", updateTheme);
theme?.addEventListener("click", () => {
  root.dataset.theme = theme.getAttribute("aria-pressed") === "true" ? "light" : "dark";
  try { localStorage.setItem("ghost-guard-theme", root.dataset.theme); } catch {}
  updateTheme();
});

const search = document.querySelector("[data-search]");
const guides = [...document.querySelectorAll("[data-guide]")];
const count = document.querySelector("[data-count]");
const textKey = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
if (search) {
  search.disabled = false;
  search.addEventListener("input", () => {
    const term = textKey(search.value.trim());
    let visible = 0;
    for (const guide of guides) {
      guide.hidden = !textKey(guide.textContent).includes(term);
      if (!guide.hidden) visible += 1;
    }
    if (count) count.textContent = term ? String(visible) + " " + search.dataset.unit : "";
  });
}
