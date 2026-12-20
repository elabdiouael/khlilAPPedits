"use client";

import { AnimatePresence, MotionConfig, motion } from "motion/react";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import {
  FULL,
  adapt,
  loadSource,
  rotateQuad,
  rotateSource,
  type Quad,
  type Result,
  type Source,
} from "../lib/image";
import { LangSwitch, useT, type Dict } from "../lib/i18n";
import { pop, rise, spring, stagger, swap } from "../lib/motion";
import { isExact, type Limits } from "../lib/rules";
import { detectPlatform, shareImage, shareableFile, type Platform } from "../lib/save";
import AnimatedWords, { split } from "./AnimatedWords";
import CornerEditor from "./CornerEditor";
import CountUp from "./CountUp";
import Flourish from "./Flourish";
import FolderTool from "./FolderTool";
import Frame from "./Frame";
import HoloCard from "./HoloCard";
import HoverFx from "./HoverFx";
import IslamicBackground from "./IslamicBackground";
import LimitsPanel, { useLimits } from "./LimitsPanel";
import Signature from "./Signature";

const formatBytes = (n: number) =>
  n >= 1_000_000 ? `${(n / 1_000_000).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1000))} KB`;

const isFull = (quad: Quad) => quad.every((p, i) => p.x === FULL[i].x && p.y === FULL[i].y);

function warningsFor(result: Result, limits: Limits, t: Dict): string[] {
  const list: string[] = [];
  if (!result.fits) list.push(limits.format === "png" ? t.notFitPng(limits.maxKB) : t.notFit(limits.maxKB));
  if (result.upscaled) list.push(t.upscaled);
  if (result.padded) list.push(isExact(limits) ? t.paddedExact : t.padded);
  if (result.quality.blurry) list.push(t.blurry);
  if (result.quality.glare) list.push(t.glare);
  if (result.quality.dark) list.push(t.dark);
  return list;
}

type Mode = "single" | "folder";

export default function PassportTool() {
  const { t, lang } = useT();
  const { limits, drafts, update, setExact, setFormat, reset } = useLimits();
  const [mode, setMode] = useState<Mode>("single");

  return (
    <MotionConfig reducedMotion="user">
      <main>
        <IslamicBackground />
        <HoverFx />
        <Signature />
        <motion.header initial="hidden" animate="show" variants={stagger(0.08)}>
          <motion.div variants={rise}>
            <LangSwitch />
          </motion.div>
          <h1 key={lang}>
            <AnimatedWords words={split(t.title)} />
            <Flourish />
          </h1>
          <p key={`intro-${lang}`} className="intro">
            <AnimatedWords words={split(t.intro)} variant="soft" delay={650} />
          </p>
        </motion.header>

        <motion.div
          className="modes"
          role="group"
          aria-label={t.modesLabel}
          initial="hidden"
          animate="show"
          variants={rise}
          transition={{ delay: 0.2 }}
        >
          {(["single", "folder"] as const).map((m) => (
            <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}>
              {mode === m && <motion.span layoutId="mode-pill" className="pill" transition={spring} />}
              <span className="label">{m === "single" ? t.single : t.folder}</span>
            </button>
          ))}
        </motion.div>

        <LimitsPanel drafts={drafts} update={update} setExact={setExact} setFormat={setFormat} reset={reset} />

        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={mode} variants={swap} initial="hidden" animate="show" exit="exit">
            {mode === "single" ? <SingleTool limits={limits} /> : <FolderTool limits={limits} />}
          </motion.div>
        </AnimatePresence>

        <motion.section
          className="checks"
          initial="hidden"
          whileInView="show"
          viewport={{ once: true, margin: "-60px" }}
          variants={stagger(0.09)}
        >
          <Frame />
          <h2 key={lang}>
            <AnimatedWords words={split(t.checksTitle)} variant="mask" />
          </h2>
          <ul>
            {t.checks.map((line) => (
              <motion.li key={line} variants={rise}>
                {line}
              </motion.li>
            ))}
          </ul>
        </motion.section>
      </main>
    </MotionConfig>
  );
}

function SingleTool({ limits }: { limits: Limits }) {
  const { t } = useT();
  const text = useRef(t);
  text.current = t;
  const [source, setSource] = useState<Source | null>(null);
  const [quad, setQuad] = useState<Quad>(FULL);
  const [result, setResult] = useState<(Result & { url: string }) | null>(null);
  const [loading, setLoading] = useState(false);
  const [working, setWorking] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const picker = useRef<HTMLInputElement>(null);
  const latest = useRef(0);

  const open = useCallback(async (file?: File | null) => {
    if (!file) return;
    const ticket = ++latest.current;
    setError("");
    setLoading(true);
    try {
      const next = await loadSource(file);
      if (ticket !== latest.current) return;
      setResult(null);
      setWorking(true);
      setQuad(FULL);
      setSource(next);
    } catch {
      if (ticket === latest.current)
        setError(text.current.openError);
    } finally {
      if (ticket === latest.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const paste = (event: ClipboardEvent) => {
      const file = event.clipboardData?.files[0];
      if (file) void open(file);
    };
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }, [open]);

  useEffect(() => {
    if (!source) return;
    let cancelled = false;
    setWorking(true);
    const timer = setTimeout(async () => {
      try {
        const next = await adapt(source, quad, limits);
        if (!cancelled) setResult({ ...next, url: URL.createObjectURL(next.blob) });
      } catch {
        if (!cancelled) {
          setResult(null);
          setError(text.current.adaptError);
        }
      } finally {
        if (!cancelled) setWorking(false);
      }
    }, 180);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [source, quad, limits]);

  const url = result?.url;
  useEffect(() => () => void (url && URL.revokeObjectURL(url)), [url]);

  const warnings = result ? warningsFor(result, limits, t) : [];

  return (
    <div
      className="single"
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDragging(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        void open(e.dataTransfer.files[0]);
      }}
    >
      <input
        ref={picker}
        type="file"
        accept="image/*,.heic,.heif"
        hidden
        onChange={(e) => {
          void open(e.target.files?.[0]);
          e.target.value = "";
        }}
      />

      <AnimatePresence>
        {error && (
          <motion.p key="error" className="error" role="alert" variants={pop} initial="hidden" animate="show" exit="exit">
            {error}
          </motion.p>
        )}
      </AnimatePresence>

      {!source ? (
        <HoloCard active={dragging} loading={loading} onPick={() => picker.current?.click()} />
      ) : (
        <motion.div className="work" initial="hidden" animate="show" variants={stagger(0.1)}>
          <motion.section variants={rise} className="stage" data-active={dragging || loading} aria-label={t.stageLabel}>
            <Frame tone="dark" />
            <p className="hint">
              <AnimatedWords key={t.editorHint} words={split(t.editorHint)} variant="soft" />
            </p>
            <CornerEditor canvas={source.canvas} quad={quad} onChange={setQuad} />
            <div className="tools">
              <button
                type="button"
                onClick={() => {
                  setSource(rotateSource(source));
                  setQuad(rotateQuad(quad));
                }}
              >
                {t.rotate}
              </button>
              <button type="button" disabled={isFull(quad)} onClick={() => setQuad(FULL)}>
                {t.uncrop}
              </button>
              <button type="button" disabled={loading} onClick={() => picker.current?.click()}>
                {loading ? t.opening : t.another}
              </button>
            </div>
          </motion.section>

          <motion.section variants={rise} className="outcome" aria-label={t.outcomeLabel} aria-busy={working}>
            <Frame />
            <div className="proof" data-stale={working}>
              {/* eslint-disable-next-line @next/next/no-img-element -- local blob URL */}
              <AnimatePresence mode="popLayout">
                {result && (
                  <motion.img
                    key={result.url}
                    src={result.url}
                    alt={t.proofAlt}
                    initial={{ opacity: 0, scale: 0.92, rotate: -2 }}
                    animate={{ opacity: 1, scale: 1, rotate: 0 }}
                    exit={{ opacity: 0, scale: 0.96 }}
                    transition={spring}
                  />
                )}
              </AnimatePresence>
            </div>

            <dl>
              <Measure name={t.width} value={result && <><CountUp value={result.width} /> px</>} rule={sizeRule(limits.minWidth, limits.maxWidth, t)} />
              <Measure name={t.height} value={result && <><CountUp value={result.height} /> px</>} rule={sizeRule(limits.minHeight, limits.maxHeight, t)} />
              <Measure name={t.size} value={result && sizeValue(result.blob.size)} rule={t.upTo(limits.maxKB)} />
              <Measure name={t.format} value={result && <strong>{result.extension.toUpperCase()}</strong>} rule={limits.format === "any" ? t.formats : limits.format.toUpperCase()} />
            </dl>

            <SaveAction result={working ? null : result} working={working} />

            <div aria-live="polite">
              {result?.untouched && (
                <p className="note">{t.untouched}</p>
              )}
              {warnings.length > 0 && (
                <motion.ul className="warnings" initial="hidden" animate="show" variants={stagger(0.07)}>
                  {warnings.map((w) => (
                    <motion.li key={w} variants={rise}>
                      {w}
                    </motion.li>
                  ))}
                </motion.ul>
              )}
            </div>
          </motion.section>
        </motion.div>
      )}
    </div>
  );
}

const sizeRule = (min: number, max: number, t: Dict) => (min === max ? t.exactly(min) : t.range(min, max));

const sizeValue = (bytes: number) =>
  bytes >= 1_000_000 ? <strong>{formatBytes(bytes)}</strong> : <><CountUp value={Math.max(1, Math.round(bytes / 1000))} /> KB</>;

const noSubscribe = () => () => {};
const usePlatform = () => useSyncExternalStore<Platform>(noSubscribe, detectPlatform, () => "other");

/**
 * The save button. On iPhone and iPad it opens the share sheet, whose "Save Image" puts the
 * photo in Photos; elsewhere it is a plain download (on Android that lands in the gallery).
 */
function SaveAction({ result, working }: { result: (Result & { url: string }) | null; working: boolean }) {
  const { t } = useT();
  const platform = usePlatform();
  const [failed, setFailed] = useState(false);
  const name = result ? `passport.${result.extension}` : "";
  const ios = platform === "ios";
  // Only offer "Save to Photos" where this browser can really hand the file to the share sheet.
  const file = useMemo(() => (ios && result ? shareableFile(result.blob, name) : null), [ios, result, name]);

  if (!result) {
    return (
      <button type="button" className="download" disabled>
        {working ? t.adjusting : ios ? t.saveToPhotos : t.download}
      </button>
    );
  }

  return (
    <>
      <motion.a
        key={result.url}
        className="download ready"
        href={result.url}
        download={name}
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={spring}
        onClick={(e) => {
          if (!file) return; // No share sheet here: the normal download runs.
          e.preventDefault();
          setFailed(false);
          void shareImage(file).then((outcome) => setFailed(outcome === "failed"));
        }}
      >
        <svg className="download-icon" viewBox="0 0 24 24" aria-hidden="true">
          {file ? (
            <path pathLength={1} d="M12 15V3m0 0L7.5 7.5M12 3l4.5 4.5M5 11v8a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-8" />
          ) : (
            <path pathLength={1} d="M12 3v12m0 0l-4.5-4.5M12 15l4.5-4.5M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
          )}
        </svg>
        <span>{file ? t.saveToPhotos : t.download}</span>
      </motion.a>
      {(file || platform === "android") && (
        <p className="save-hint">{failed ? t.saveFallback : file ? t.iosHint : t.androidHint}</p>
      )}
    </>
  );
}

function Measure({ name, value, rule }: { name: string; value: React.ReactNode; rule: string }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>
        <bdi dir="ltr">{value ?? "…"}</bdi>
        <span>{rule}</span>
      </dd>
    </div>
  );
}
