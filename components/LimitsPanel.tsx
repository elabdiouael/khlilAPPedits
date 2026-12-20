"use client";

import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { useT } from "../lib/i18n";
import { pop, rise, spring, stagger } from "../lib/motion";
import {
  DEFAULT_LIMITS,
  FORMATS,
  checkLimits,
  isExact,
  isUsable,
  type Format,
  type LimitError,
  type Limits,
} from "../lib/rules";
import AnimatedWords, { split } from "./AnimatedWords";
import Frame from "./Frame";

const STORAGE_KEY = "limits";

type LimitKey = Exclude<keyof Limits, "format">;
type FieldKey = LimitKey | "width" | "height";
/** Exact size and range are kept side by side, so switching between them loses nothing. */
type Drafts = Record<FieldKey, string> & { exact: boolean; format: Format };

/** Where the exact size starts: the proportions of a passport page. */
const EXACT_START = { width: "1200", height: "850" };

const toDrafts = (l: Limits): Drafts => {
  const exact = isExact(l);
  const range = exact ? DEFAULT_LIMITS : l;
  return {
    exact,
    width: exact ? String(l.minWidth) : EXACT_START.width,
    height: exact ? String(l.minHeight) : EXACT_START.height,
    minWidth: String(range.minWidth),
    maxWidth: String(range.maxWidth),
    minHeight: String(range.minHeight),
    maxHeight: String(range.maxHeight),
    maxKB: String(l.maxKB),
    format: l.format,
  };
};

const toNumber = (s: string) => Number(s.trim() || NaN);

const parse = (d: Drafts): Limits => ({
  minWidth: toNumber(d.exact ? d.width : d.minWidth),
  maxWidth: toNumber(d.exact ? d.width : d.maxWidth),
  minHeight: toNumber(d.exact ? d.height : d.minHeight),
  maxHeight: toNumber(d.exact ? d.height : d.maxHeight),
  maxKB: toNumber(d.maxKB),
  format: d.format,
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
      const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null") as Partial<Limits> | null;
      // Limits saved before the image type existed have no format.
      const saved = stored && { ...DEFAULT_LIMITS, ...stored };
      if (saved && isUsable(saved) && FORMATS.includes(saved.format)) {
        setLimits(saved);
        setDrafts(toDrafts(saved));
      }
    } catch {
      // Unreadable storage: keep the defaults.
    }
  }, []);

  const change = (patch: Partial<Drafts>) => {
    const next = { ...drafts, ...patch };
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

  const update = (key: FieldKey, value: string) => change({ [key]: value });
  const setExact = (exact: boolean) => change({ exact });
  const setFormat = (format: Format) => change({ format });

  const reset = () => {
    setDrafts(toDrafts(DEFAULT_LIMITS));
    setLimits(DEFAULT_LIMITS);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {}
  };

  return { limits, drafts, update, setExact, setFormat, reset };
}

type Field = { key: FieldKey; unit: string; axis: "width" | "height" | "size" };

const SIZE: Field = { key: "maxKB", unit: "KB", axis: "size" };
const EXACT_FIELDS: Field[] = [
  { key: "width", unit: "px", axis: "width" },
  { key: "height", unit: "px", axis: "height" },
  SIZE,
];
const RANGE_FIELDS: Field[] = [
  { key: "minWidth", unit: "px", axis: "width" },
  { key: "maxWidth", unit: "px", axis: "width" },
  { key: "minHeight", unit: "px", axis: "height" },
  { key: "maxHeight", unit: "px", axis: "height" },
  SIZE,
];

function Choice<T extends string>({
  id,
  label,
  value,
  options,
  onChange,
}: {
  id: string;
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <motion.div className="choice" role="group" aria-labelledby={id} variants={rise}>
      <span id={id}>{label}</span>
      <div className="choice-options">
        {options.map((o) => (
          <button key={o.value} type="button" aria-pressed={value === o.value} onClick={() => onChange(o.value)}>
            {value === o.value && <motion.span layoutId={`${id}-pill`} className="pill" transition={spring} />}
            <span className="label">{o.label}</span>
          </button>
        ))}
      </div>
    </motion.div>
  );
}

export default function LimitsPanel({
  drafts,
  update,
  setExact,
  setFormat,
  reset,
}: Omit<ReturnType<typeof useLimits>, "limits">) {
  const { t } = useT();
  // A half-typed number is not a mistake yet: its message waits until the field is left.
  const [editing, setEditing] = useState<Field["axis"] | null>(null);
  const errors = checkLimits(parse(drafts));
  const message = (e: LimitError) =>
    e.kind === "range" ? t.errRange(e.min, e.max) : e.kind === "widthOrder" ? t.errWidthOrder : t.errHeightOrder;
  const errorFor = ({ key, axis }: Field) =>
    axis === editing ? undefined : errors[key === "width" ? "minWidth" : key === "height" ? "minHeight" : key];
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
      <div className="limits-choices">
        <Choice
          id="size-mode"
          label={t.sizeMode}
          value={drafts.exact ? "exact" : "range"}
          options={[
            { value: "exact", label: t.exactSize },
            { value: "range", label: t.sizeRange },
          ]}
          onChange={(v) => setExact(v === "exact")}
        />
        <Choice
          id="image-type"
          label={t.imageType}
          value={drafts.format}
          options={FORMATS.map((f) => ({ value: f, label: f === "any" ? t.allFormats : f.toUpperCase() }))}
          onChange={setFormat}
        />
      </div>
      <div className="limits-grid" data-exact={drafts.exact}>
        {(drafts.exact ? EXACT_FIELDS : RANGE_FIELDS).map((field) => {
          const { key, unit, axis } = field;
          const error = errorFor(field);
          return (
            <motion.label key={key} variants={rise}>
              {t[key]}
              <span className="field" dir="ltr">
                <input
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  maxLength={5}
                  value={drafts[key]}
                  aria-invalid={!!error}
                  aria-describedby={error ? `${key}-error` : undefined}
                  onFocus={() => setEditing(axis)}
                  onBlur={() => setEditing(null)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") e.currentTarget.blur();
                  }}
                  onChange={(e) => update(key, toLatinDigits(e.target.value).replace(/[^0-9]/g, ""))}
                />
                <span>{unit}</span>
              </span>
              <AnimatePresence>
                {error && (
                  <motion.span
                    key="error"
                    className="field-error"
                    id={`${key}-error`}
                    variants={pop}
                    initial="hidden"
                    animate="show"
                    exit="exit"
                  >
                    {message(error)}
                  </motion.span>
                )}
              </AnimatePresence>
            </motion.label>
          );
        })}
      </div>
      <motion.p className="limits-note" variants={rise}>
        <bdi dir="ltr">1000 KB = 1 MB</bdi>. {t.limitsNote} {drafts.format === "any" && t.allFormatsNote}
      </motion.p>
    </motion.section>
  );
}
