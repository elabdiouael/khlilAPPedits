"use client";

import { useEffect, useRef } from "react";

const TEXT = "made by elabdiouail";

/** Small corner badge: the signature as dots that scatter under the pointer. */
export default function Signature() {
  const host = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const el = host.current;
    const view = canvas.current;
    if (!el || !view) return;
    let dispose: (() => void) | null = null;
    let cancelled = false;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    // Wait for the web font, so the dots trace the real letters.
    Promise.all([document.fonts.ready, import("../lib/signatureScene")])
      .then(([, { createSignature }]) => {
        if (cancelled) return;
        const family = getComputedStyle(document.body).fontFamily;
        dispose = createSignature(el, view, { text: TEXT, font: `700 19px ${family}`, reduced });
        el.dataset.ready = "true";
      })
      .catch(() => {
        // No WebGL: the plain text underneath stays visible.
      });
    return () => {
      cancelled = true;
      dispose?.();
    };
  }, []);

  return (
    <div ref={host} className="signature" dir="ltr">
      <span className="signature-text">{TEXT}</span>
      <canvas ref={canvas} aria-hidden="true" />
    </div>
  );
}
