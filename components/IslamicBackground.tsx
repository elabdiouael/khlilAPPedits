"use client";

import { useEffect, useRef } from "react";

/** Fixed zellige pattern behind the whole page. Loads after the page is usable. */
export default function IslamicBackground() {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const view = canvas.current;
    if (!view) return;
    let dispose: (() => void) | null = null;
    let cancelled = false;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    import("../lib/patternScene")
      .then(({ createPatternScene }) => {
        if (cancelled) return;
        dispose = createPatternScene(view, { reduced });
        view.dataset.ready = "true";
      })
      .catch(() => {
        // No WebGL: the plain background colour stays.
      });
    return () => {
      cancelled = true;
      dispose?.();
    };
  }, []);

  return <canvas ref={canvas} className="pattern" aria-hidden="true" />;
}
