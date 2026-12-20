"use client";

import { useEffect, useRef } from "react";

/**
 * A manuscript-style frame for a panel: a fine inner rule that draws itself in and four
 * corner ornaments (a quarter rosette with an eight-pointed star). It starts when the
 * panel scrolls into view. The parent needs position: relative.
 */
export default function Frame({ tone = "light" }: { tone?: "light" | "dark" }) {
  const node = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const el = node.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          el.dataset.in = "true";
          io.disconnect();
        }
      },
      { rootMargin: "0px 0px -40px 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <span ref={node} className="frame" data-tone={tone} aria-hidden="true">
      {(["tl", "tr", "br", "bl"] as const).map((c) => (
        <svg key={c} className={`frame-corner ${c}`} viewBox="0 0 40 40">
          <path className="draw" pathLength={1} d="M2 38 V14 A12 12 0 0 1 14 2 H38" />
          <path className="draw thin" pathLength={1} d="M8 38 V18 A10 10 0 0 1 18 8 H38" />
          <path
            className="star"
            d="M14 5.5 L15.6 10.2 L20.2 8.6 L18.4 13.1 L22.9 14.9 L18.4 16.6 L20.2 21.2 L15.6 19.6 L14 24.2 L12.4 19.6 L7.8 21.2 L9.6 16.6 L5.1 14.9 L9.6 13.1 L7.8 8.6 L12.4 10.2 Z"
            transform="translate(0.9 0.9) scale(0.94)"
          />
        </svg>
      ))}
    </span>
  );
}
