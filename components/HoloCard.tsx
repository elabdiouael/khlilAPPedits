"use client";

import { useEffect, useRef } from "react";
import type { CardScene } from "../lib/cardScene";
import { useT } from "../lib/i18n";
import AnimatedWords from "./AnimatedWords";
import Guilloche from "./Guilloche";

/** The empty state: a blank passport data page that reacts to the pointer. */
export default function HoloCard({
  active,
  loading,
  onPick,
}: {
  active: boolean;
  loading: boolean;
  onPick: () => void;
}) {
  const { t, lang } = useT();
  const card = useRef<HTMLButtonElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<CardScene | null>(null);
  const rtl = useRef(lang === "ar");
  rtl.current = lang === "ar";

  useEffect(() => {
    const host = card.current;
    const view = canvas.current;
    if (!host || !view) return;
    let cancelled = false;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // three.js loads only in the browser, after the page is already usable.
    import("../lib/cardScene")
      .then(({ createCardScene }) => {
        if (cancelled) return;
        scene.current = createCardScene(host, view, { rtl: rtl.current, reduced });
        host.dataset.gl = "true";
      })
      .catch(() => {
        // No WebGL: the SVG rosette stays.
      });
    return () => {
      cancelled = true;
      scene.current?.dispose();
      scene.current = null;
      delete host.dataset.gl;
    };
  }, []); // built once; direction changes are passed to it below

  useEffect(() => scene.current?.direction(lang === "ar"), [lang]);
  useEffect(() => scene.current?.active(active), [active]);

  const locate = (e: React.PointerEvent) => {
    const box = card.current!.getBoundingClientRect();
    return { u: (e.clientX - box.left) / box.width, v: (e.clientY - box.top) / box.height };
  };

  // Tilt and glare go through CSS variables: no React render per pointer move.
  const tilt = (u: number, v: number) => {
    const style = card.current!.style;
    style.setProperty("--rx", `${(u - 0.5) * 10}deg`);
    style.setProperty("--ry", `${(0.5 - v) * 8}deg`);
    style.setProperty("--mx", `${u * 100}%`);
    style.setProperty("--my", `${v * 100}%`);
  };

  return (
    <button
      ref={card}
      type="button"
      className="page"
      data-active={active || loading}
      disabled={loading}
      onClick={onPick}
      onPointerEnter={() => scene.current?.hover(true)}
      onPointerMove={(e) => {
        const { u, v } = locate(e);
        tilt(u, v);
        scene.current?.point(u, v);
      }}
      onPointerDown={(e) => {
        const { u, v } = locate(e);
        scene.current?.ripple(u, v);
      }}
      onPointerLeave={() => {
        tilt(0.5, 0.5);
        scene.current?.hover(false);
      }}
    >
      <Guilloche />
      <canvas ref={canvas} className="gl" aria-hidden="true" />
      <span className="glare" aria-hidden="true" />
      <span className="portrait" aria-hidden="true" />
      <span className="invite" key={lang}>
        <strong>{loading ? t.cardLoading : <AnimatedWords words={t.cardWords} />}</strong>
        <span className="invite-hint">{t.cardHint}</span>
      </span>
      <span className="mrz" aria-hidden="true" dir="ltr">
        <span>{"P<".padEnd(44, "<")}</span>
        <span>{"<".repeat(44)}</span>
      </span>
    </button>
  );
}
