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
  // featured figures: fetched once a mouse (not a finger) reaches the map, and shown only for mouse or keyboard
  let pointer = "mouse", warmed = false;
  svg.addEventListener("pointerover", (e) => {
    pointer = e.pointerType;
    if (warmed || pointer === "touch") return;
    warmed = true;
    svg.querySelectorAll(".dot").forEach((dot) => { const i = JSON.parse(dot.dataset.tip).i; if (i) new Image().src = i; });
  });
  const place = (dot) => {
    const c = dot.querySelector("circle").getBoundingClientRect();
    const f = fig.getBoundingClientRect();
    let left = c.left - f.left + c.width / 2 - tip.offsetWidth / 2;
    left = Math.max(0, Math.min(left, f.width - tip.offsetWidth));
    const above = c.top - tip.offsetHeight - 12 > 8;   // flip below when the viewport has no room above
    tip.style.left = left + "px";
    tip.style.top = (above ? c.top - f.top - tip.offsetHeight - 10 : c.bottom - f.top + 10) + "px";
  };
  const show = (dot) => {
    const d = JSON.parse(dot.dataset.tip);
    tip.innerHTML = "";
    const withImg = Boolean(d.i) && pointer !== "touch";
    tip.classList.toggle("has-img", withImg);
    if (withImg) {
      const img = document.createElement("img");
      img.src = d.i; img.alt = ""; img.decoding = "async";
      img.addEventListener("load", () => { if (!tip.hidden) place(dot); });
      tip.append(img);
    }
    const b = document.createElement("b"); b.textContent = d.t;
    const s = document.createElement("span"); s.textContent = [d.v, d.r].filter(Boolean).join(" · ");
    tip.append(b, s);
    tip.hidden = false;
    place(dot);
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
