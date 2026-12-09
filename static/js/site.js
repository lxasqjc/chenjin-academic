// Research map: a hover/focus card for each dot (the SVG <title> is the no-JS fallback).
(() => {
  const svg = document.querySelector(".journey-svg");
  const tip = document.querySelector(".tip");
  if (!svg || !tip) return;
  const fig = tip.parentElement;
  // on narrow screens the map scrolls: open it at the recent end
  const scroller = svg.parentElement;
  if (scroller.scrollWidth > scroller.clientWidth) scroller.scrollLeft = scroller.scrollWidth;
  fig.style.position = "relative";
  const show = (dot) => {
    const d = JSON.parse(dot.dataset.tip);
    tip.innerHTML = "";
    const b = document.createElement("b"); b.textContent = d.t;
    const s = document.createElement("span"); s.textContent = [d.v, d.r].filter(Boolean).join(" · ");
    tip.append(b, s);
    tip.hidden = false;
    const c = dot.querySelector("circle").getBoundingClientRect();
    const f = fig.getBoundingClientRect();
    let left = c.left - f.left + c.width / 2 - tip.offsetWidth / 2;
    left = Math.max(0, Math.min(left, f.width - tip.offsetWidth));
    tip.style.left = left + "px";
    tip.style.top = (c.top - f.top - tip.offsetHeight - 10) + "px";
    dot.classList.add("on");
  };
  const hide = (dot) => { tip.hidden = true; dot.classList.remove("on"); };
  svg.querySelectorAll(".dot").forEach((dot) => {
    const t = dot.querySelector("title");  // keep its text as the accessible name, drop the native tooltip
    if (t) { dot.setAttribute("aria-label", t.textContent); t.remove(); }
    dot.addEventListener("mouseenter", () => show(dot));
    dot.addEventListener("mouseleave", () => hide(dot));
    dot.addEventListener("focus", () => show(dot));
    dot.addEventListener("blur", () => hide(dot));
  });
})();
