"use client";

import { gsap } from "gsap";
import { useEffect, useRef } from "react";

/** A number that rolls up to its value instead of appearing at once. */
export default function CountUp({ value }: { value: number }) {
  const node = useRef<HTMLElement>(null);
  const shown = useRef(0);

  useEffect(() => {
    const el = node.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      el.textContent = String(value);
      shown.current = value;
      return;
    }
    const state = { n: shown.current };
    const tween = gsap.to(state, {
      n: value,
      duration: 0.9,
      ease: "power3.out",
      onUpdate: () => {
        shown.current = Math.round(state.n);
        el.textContent = String(shown.current);
      },
    });
    return () => {
      tween.kill();
    };
  }, [value]);

  return <strong ref={node}>0</strong>;
}
