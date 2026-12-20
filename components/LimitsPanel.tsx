"use client";

import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { useT } from "../lib/i18n";
import { pop, rise, stagger } from "../lib/motion";
import { DEFAULT_LIMITS, checkLimits, isUsable, type LimitError, type Limits } from "../lib/rules";
import AnimatedWords, { split } from "./AnimatedWords";
import Frame from "./Frame";

const STORAGE_KEY = "limits";

type Drafts = Record<keyof Limits, string>;

const toDrafts = (l: Limits): Drafts => ({
  minWidth: String(l.minWidth),
  maxWidth: String(l.maxWidth),
  minHeight: String(l.minHeight),
  maxHeight: String(l.maxHeight),
  maxKB: String(l.maxKB),
});

const parse = (d: Drafts): Limits => ({
  minWidth: Number(d.minWidth.trim() || NaN),
  maxWidth: Number(d.maxWidth.trim() || NaN),
  minHeight: Number(d.minHeight.trim() || NaN),
  maxHeight: Number(d.maxHeight.trim() || NaN),
  maxKB: Number(d.maxKB.trim() || NaN),
});

/** Arabic-Indic and Persian digits, as typed on an Arabic keyboard, become 0–9. */
const toLatinDigits = (s: string) =>
  s.replace(/[\u0660-\u0669\u06f0-\u06f9]/g, (d) => String(d.charCodeAt(0) % 16));

const same = (a: Limits, b: Limits) =>
  (Object.keys(a) as (keyof Limits)[]).every((k) => a[k] === b[k]);

/**
 * The limits in force, and the drafts typed into the panel. The tool keeps using
 * the last usable limits while a draft is incomplete or contradictory.
 */
export function useLimits() {
  const [limits, setLimits] = useState<Limits>(DEFAULT_LIMITS);
  const [drafts, setDrafts] = useState<Drafts>(toDrafts(DEFAULT_LIMITS));

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null") as Limits | null;
      if (saved && isUsable(saved)) {
        setLimits(saved);
        setDrafts(toDrafts(saved));
      }
    } catch {
      // Unreadable storage: keep the defaults.
    }
  }, []);

  const update = (key: keyof Limits, value: string) => {
    const next = { ...drafts, [key]: value };
    setDrafts(next);
    const parsed = parse(next);
    if (isUsable(parsed)) {
      setLimits((current) => (same(current, parsed) ? current : parsed));
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(parsed));
      } catch {
        // Private mode: the limits still apply for this visit.
      }
    }
  };

  const reset = () => {
    setDrafts(toDrafts(DEFAULT_LIMITS));
    setLimits(DEFAULT_LIMITS);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {}
  };

  return { limits, drafts, update, reset };
}

const FIELDS: { key: keyof Limits; unit: string }[] = [
  { key: "minWidth", unit: "px" },
  { key: "maxWidth", unit: "px" },
  { key: "minHeight", unit: "px" },
  { key: "maxHeight", unit: "px" },
  { key: "maxKB", unit: "KB" },
];

export default function LimitsPanel({
  drafts,
  update,
  reset,
}: Pick<ReturnType<typeof useLimits>, "drafts" | "update" | "reset">) {
  const { t } = useT();
  const errors = checkLimits(parse(drafts));
  const message = (e: LimitError) =>
    e.kind === "range" ? t.errRange(e.min, e.max) : e.kind === "widthOrder" ? t.errWidthOrder : t.errHeightOrder;
  const isDefault = same(parse(drafts), DEFAULT_LIMITS);

  return (
    <motion.section
      className="limits"
      aria-labelledby="limits-title"
      initial="hidden"
      animate="show"
      variants={stagger(0.05, 0.25)}
    >
      <Frame />
      <motion.div className="limits-head" variants={rise}>
        <h2 id="limits-title" key={t.limitsTitle}>
          <AnimatedWords words={split(t.limitsTitle)} variant="mask" />
        </h2>
        <button type="button" onClick={reset} disabled={isDefault}>
          {t.limitsReset}
        </button>
      </motion.div>
      <div className="limits-grid">
        {FIELDS.map(({ key, unit }) => (
          <motion.label key={key} variants={rise}>
            {t[key]}
            <span className="field" dir="ltr">
              <input
                type="text"
                inputMode="numeric"
                value={drafts[key]}
                aria-invalid={!!errors[key]}
                aria-describedby={errors[key] ? `${key}-error` : undefined}
                onChange={(e) => update(key, toLatinDigits(e.target.value).replace(/[^0-9]/g, ""))}
              />
              <span>{unit}</span>
            </span>
            <AnimatePresence>
              {errors[key] && (
                <motion.span
                  key="error"
                  className="field-error"
                  id={`${key}-error`}
                  variants={pop}
                  initial="hidden"
                  animate="show"
                  exit="exit"
                >
                  {message(errors[key])}
                </motion.span>
              )}
            </AnimatePresence>
          </motion.label>
        ))}
      </div>
      <motion.p className="limits-note" variants={rise}>
        <bdi dir="ltr">1000 KB = 1 MB</bdi>. {t.limitsNote}
      </motion.p>
    </motion.section>
  );
}
