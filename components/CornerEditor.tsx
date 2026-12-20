"use client";

import { useEffect, useRef } from "react";
import { useT } from "../lib/i18n";
import { isUsableQuad, type Point, type Quad } from "../lib/image";

const ARROWS: Record<string, [number, number]> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};
const clamp = (n: number) => Math.min(1, Math.max(0, n));

export default function CornerEditor({
  canvas,
  quad,
  onChange,
}: {
  canvas: HTMLCanvasElement;
  quad: Quad;
  onChange: (quad: Quad) => void;
}) {
  const { t } = useT();
  const frame = useRef<HTMLDivElement>(null);
  const view = useRef<HTMLCanvasElement>(null);
  const grab = useRef<Point | null>(null);

  useEffect(() => {
    const target = view.current!;
    const scale = Math.min(1, 1600 / Math.max(canvas.width, canvas.height));
    target.width = Math.round(canvas.width * scale);
    target.height = Math.round(canvas.height * scale);
    const ctx = target.getContext("2d")!;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(canvas, 0, 0, target.width, target.height);
  }, [canvas]);

  const move = (index: number, point: Point) => {
    const next = quad.map((p, i) =>
      i === index ? { x: clamp(point.x), y: clamp(point.y) } : p,
    ) as Quad;
    if (isUsableQuad(next)) onChange(next);
  };

  const at = (event: React.PointerEvent): Point => {
    const box = frame.current!.getBoundingClientRect();
    return { x: (event.clientX - box.left) / box.width, y: (event.clientY - box.top) / box.height };
  };

  const outline = quad.map((p) => `${p.x * 100},${p.y * 100}`).join(" ");
  const ratio = canvas.width / canvas.height;

  return (
    <div
      ref={frame}
      className="editor"
      dir="ltr"
      style={{ aspectRatio: ratio, width: `min(100%, calc(68vh * ${ratio}))` }}
    >
      <canvas ref={view} role="img" aria-label={t.originalImage} />
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <path className="outside" fillRule="evenodd" d={`M0 0H100V100H0Z M${outline.replaceAll(" ", "L")}Z`} />
        <polygon className="outline" points={outline} />
      </svg>
      {quad.map((p, i) => (
        <button
          key={i}
          type="button"
          className="corner"
          aria-label={t.cornerHelp(t.corners[i])}
          style={{ left: `${p.x * 100}%`, top: `${p.y * 100}%` }}
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId);
            const start = at(e);
            grab.current = { x: p.x - start.x, y: p.y - start.y };
          }}
          onPointerMove={(e) => {
            if (!grab.current) return;
            const now = at(e);
            move(i, { x: now.x + grab.current.x, y: now.y + grab.current.y });
          }}
          onPointerUp={() => (grab.current = null)}
          onPointerCancel={() => (grab.current = null)}
          onKeyDown={(e) => {
            const arrow = ARROWS[e.key];
            if (!arrow) return;
            e.preventDefault();
            const step = e.shiftKey ? 0.03 : 0.005;
            move(i, { x: p.x + arrow[0] * step, y: p.y + arrow[1] * step });
          }}
        />
      ))}
    </div>
  );
}
