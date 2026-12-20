"use client";

import { Fragment, useEffect, useRef } from "react";

/**
 * Words come in one after another. Whole words move, never single letters, so Arabic
 * keeps its joined shapes.
 *  - "ink": the title look, words fly up and a coloured sheen keeps running across them.
 *  - "soft": body text, each word rises out of a blur.
 *  - "mask": headings, each word slides up from behind its own edge.
 * The animation waits until the words scroll into view.
 */
export default function AnimatedWords({
  words,
  className = "",
  delay = 0,
  variant = "ink",
}: {
  words: string[];
  className?: string;
  delay?: number;
  variant?: "ink" | "soft" | "mask";
}) {
  const node = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const el = node.current;
    if (!el) return;
    const io = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        el.dataset.play = "true";
        io.disconnect();
      }
    });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <span ref={node} className={`words ${variant} ${className}`}>
      {words.map((word, i) => (
        <Fragment key={`${word}-${i}`}>
          {i > 0 && " "}
          <span className="word-box">
            <span className="word" style={{ "--i": i, "--d": `${delay}ms` } as React.CSSProperties}>
              {word}
            </span>
          </span>
        </Fragment>
      ))}
    </span>
  );
}

export const split = (text: string) => text.split(/\s+/).filter(Boolean);
