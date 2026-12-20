"use client";

import { gsap } from "gsap";
import { useEffect } from "react";

/**
 * One listener for the whole page gives every button and link the same feel:
 * a magnetic pull toward the pointer, a light that follows it, a squeeze on
 * press and an ink ripple on click. Elements that move in their own way
 * (the 3D card, the crop corners) are left alone.
 */
const TARGET = "button:not(.page):not(.corner):not(:disabled), a.download, summary";

type Movers = { x: gsap.QuickToFunc; y: gsap.QuickToFunc };

export default function HoverFx() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (window.matchMedia("(pointer: coarse)").matches) return; // no hover on touch screens
    const movers = new WeakMap<Element, Movers>();
    let current: HTMLElement | null = null;

    const moversFor = (el: HTMLElement) => {
      let m = movers.get(el);
      if (!m) {
        m = {
          x: gsap.quickTo(el, "x", { duration: 0.45, ease: "power3.out" }),
          y: gsap.quickTo(el, "y", { duration: 0.45, ease: "power3.out" }),
        };
        movers.set(el, m);
      }
      return m;
    };

    const release = (el: HTMLElement) => {
      gsap.to(el, { x: 0, y: 0, scale: 1, duration: 0.9, ease: "elastic.out(1, 0.35)", overwrite: "auto" });
      el.classList.remove("fx-on");
    };

    const over = (e: PointerEvent) => {
      const el = (e.target as Element).closest<HTMLElement>(TARGET);
      if (el === current) return;
      if (current) release(current);
      current = el;
      if (!el) return;
      el.classList.add("fx", "fx-on");
      gsap.to(el, { scale: 1.035, duration: 0.35, ease: "back.out(3)", overwrite: "auto" });
    };

    const move = (e: PointerEvent) => {
      if (!current) return;
      const box = current.getBoundingClientRect();
      const dx = e.clientX - (box.left + box.width / 2);
      const dy = e.clientY - (box.top + box.height / 2);
      // Wide buttons pull less, so they never slide out from under the pointer.
      const strength = Math.min(0.3, 26 / Math.max(box.width, 1));
      const m = moversFor(current);
      m.x(dx * strength);
      m.y(dy * strength * 1.4);
      current.style.setProperty("--hx", `${e.clientX - box.left}px`);
      current.style.setProperty("--hy", `${e.clientY - box.top}px`);
    };

    const out = (e: PointerEvent) => {
      if (!current) return;
      const to = e.relatedTarget as Element | null;
      if (to && current.contains(to)) return;
      release(current);
      current = null;
    };

    const down = (e: PointerEvent) => {
      const el = (e.target as Element).closest<HTMLElement>(TARGET);
      if (!el) return;
      gsap.to(el, { scale: 0.94, duration: 0.12, ease: "power2.out", overwrite: "auto" });
      const box = el.getBoundingClientRect();
      const size = Math.hypot(box.width, box.height) * 2;
      const ripple = document.createElement("span");
      ripple.className = "fx-ripple";
      ripple.style.left = `${e.clientX - box.left}px`;
      ripple.style.top = `${e.clientY - box.top}px`;
      ripple.style.width = ripple.style.height = `${size}px`;
      el.appendChild(ripple);
      gsap.fromTo(
        ripple,
        { scale: 0, opacity: 0.45 },
        { scale: 1, opacity: 0, duration: 0.75, ease: "power2.out", onComplete: () => ripple.remove() },
      );
    };

    const up = () => {
      if (current) gsap.to(current, { scale: 1.035, duration: 0.5, ease: "elastic.out(1.2, 0.4)", overwrite: "auto" });
    };

    document.addEventListener("pointerover", over, { passive: true });
    document.addEventListener("pointermove", move, { passive: true });
    document.addEventListener("pointerout", out, { passive: true });
    document.addEventListener("pointerdown", down, { passive: true });
    document.addEventListener("pointerup", up, { passive: true });
    return () => {
      document.removeEventListener("pointerover", over);
      document.removeEventListener("pointermove", move);
      document.removeEventListener("pointerout", out);
      document.removeEventListener("pointerdown", down);
      document.removeEventListener("pointerup", up);
    };
  }, []);

  return null;
}
