// GLightbox supplies the gallery, captions and focus management.
for (const img of document.querySelectorAll(".glightbox img")) {
  img.closest(".glightbox").dataset.alt = img.alt;
}

document.addEventListener("DOMContentLoaded", () => {
  if (typeof lightbox === "undefined") return;
  const chinese = document.documentElement.lang.startsWith("zh");
  const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
  let scale, x, y, controls, less, more, reset;
  const pointers = new Map();
  let dragged = false;
  const media = () => lightbox.getActiveSlide()?.querySelector(".gslide-image");

  function paint() {
    const frame = media();
    const img = frame?.querySelector("img");
    if (!img?.naturalWidth || !controls) return;
    const w = frame.clientWidth, h = frame.clientHeight;
    const fit = Math.min(w / img.naturalWidth, h / img.naturalHeight);
    const extentX = Math.max(0, (img.naturalWidth * fit * scale - w) / 2);
    const extentY = Math.max(0, (img.naturalHeight * fit * scale - h) / 2);
    x = clamp(x, -extentX, extentX);
    y = clamp(y, -extentY, extentY);
    img.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
    frame.classList.toggle("magnified", scale > 1);
    reset.textContent = Math.round(scale * 100) + "%";
    less.disabled = scale === 1;
    more.disabled = scale === 8;
  }

  function fitImage() {
    scale = 1;
    x = y = 0;
    pointers.clear();
    paint();
  }

  function zoom(factor, clientX, clientY) {
    const frame = media();
    if (!frame) return;
    const bounds = frame.getBoundingClientRect();
    const anchorX = clientX == null ? 0 : clientX - bounds.left - bounds.width / 2;
    const anchorY = clientY == null ? 0 : clientY - bounds.top - bounds.height / 2;
    const next = clamp(scale * factor, 1, 8);
    x = anchorX - (anchorX - x) * next / scale;
    y = anchorY - (anchorY - y) * next / scale;
    scale = next;
    paint();
  }

  function button(label, symbol, action) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = symbol;
    btn.title = label;
    btn.setAttribute("aria-label", label);
    btn.addEventListener("click", action);
    controls.append(btn);
    return btn;
  }

  lightbox.on("open", () => {
    const overlay = document.querySelector(".glightbox-container");
    controls = document.createElement("div");
    controls.className = "diagram-zoom";
    controls.setAttribute("role", "group");
    controls.setAttribute("aria-label", chinese ? "图片缩放" : "Image zoom");
    less = button(chinese ? "缩小" : "Zoom out", "−", () => zoom(1 / 1.5));
    reset = button(chinese ? "适应窗口" : "Fit to window", "100%", fitImage);
    more = button(chinese ? "放大" : "Zoom in", "+", () => zoom(1.5));
    overlay.querySelector(".gcontainer").append(controls);
    fitImage();

    overlay.addEventListener("wheel", event => {
      if (!event.target.closest(".gslide-image")) return;
      event.preventDefault();
      zoom(event.deltaY < 0 ? 1.2 : 1 / 1.2, event.clientX, event.clientY);
    }, {passive: false});

    overlay.addEventListener("pointerdown", event => {
      const frame = event.target.closest(".gslide-image");
      if (!frame || event.button !== 0) return;
      event.preventDefault();
      frame.setPointerCapture(event.pointerId);
      pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
      dragged = pointers.size > 1;
    });
    overlay.addEventListener("pointermove", event => {
      const previous = pointers.get(event.pointerId);
      if (!previous) return;
      const dx = event.clientX - previous.x, dy = event.clientY - previous.y;
      if (!dragged && Math.hypot(dx, dy) < 4) return;
      dragged = true;
      pointers.delete(event.pointerId);
      const other = pointers.values().next().value;
      if (other) {
        const before = Math.hypot(previous.x - other.x, previous.y - other.y);
        const after = Math.hypot(event.clientX - other.x, event.clientY - other.y);
        x += dx / 2;
        y += dy / 2;
        if (before > 0) zoom(after / before, (event.clientX + other.x) / 2, (event.clientY + other.y) / 2);
      } else {
        x += dx;
        y += dy;
        paint();
      }
      pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
    });
    overlay.addEventListener("pointerup", event => {
      if (pointers.delete(event.pointerId) && !dragged) zoom(1.5, event.clientX, event.clientY);
    });
    overlay.addEventListener("pointercancel", event => pointers.delete(event.pointerId));
    window.addEventListener("resize", paint);
  });
  lightbox.on("slide_after_load", paint);
  lightbox.on("slide_changed", fitImage);
  lightbox.on("close", () => {
    controls = null;
    pointers.clear();
    window.removeEventListener("resize", paint);
  });
});
