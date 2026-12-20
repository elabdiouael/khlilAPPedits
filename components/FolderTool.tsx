"use client";

import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { fromDrop, fromInput, isImage, processAll, rootName, type Entry, type Outcome } from "../lib/batch";
import { useT } from "../lib/i18n";
import { pop, rise, soft, spring, stagger } from "../lib/motion";
import CountUp from "./CountUp";
import Frame from "./Frame";
import type { Limits } from "../lib/rules";

const formatBytes = (n: number) =>
  n >= 1_000_000 ? `${(n / 1_000_000).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1000))} KB`;

type Done = { url: string; name: string; outcomes: Outcome[]; limits: Limits; empty: boolean };

export default function FolderTool({ limits }: { limits: Limits }) {
  const { t } = useT();
  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [progress, setProgress] = useState<{ done: number; total: number; current: string } | null>(null);
  const [done, setDone] = useState<Done | null>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const folderPicker = useRef<HTMLInputElement>(null);
  const filesPicker = useRef<HTMLInputElement>(null);
  const controller = useRef<AbortController | null>(null);

  // React does not know the folder attribute, so it is set directly.
  useEffect(() => {
    folderPicker.current?.setAttribute("webkitdirectory", "");
  }, []);

  const url = done?.url;
  useEffect(() => () => void (url && URL.revokeObjectURL(url)), [url]);
  useEffect(() => () => controller.current?.abort(), []);

  const choose = (list: Entry[]) => {
    controller.current?.abort();
    setProgress(null);
    setDone(null);
    setError(list.some(isImage) ? "" : t.noImages);
    setEntries(list.some(isImage) ? list : null);
  };

  const start = async () => {
    if (!entries) return;
    const job = new AbortController();
    controller.current = job;
    setDone(null);
    setError("");
    setProgress({ done: 0, total: entries.filter(isImage).length, current: "" });
    const used = limits;
    try {
      const { zip, outcomes } = await processAll(entries, used, {
        signal: job.signal,
        onProgress: (d, total, current) => setProgress({ done: d, total, current }),
      });
      if (job.signal.aborted) return;
      setDone({
        url: zip ? URL.createObjectURL(zip) : "",
        name: `${rootName(entries) ?? "images"}-ready.zip`,
        outcomes,
        limits: used,
        empty: !zip,
      });
    } catch (e) {
      if (!(e instanceof DOMException && e.name === "AbortError"))
        setError(t.batchError);
    } finally {
      if (controller.current === job) {
        controller.current = null;
        setProgress(null);
      }
    }
  };

  const cancel = () => {
    controller.current?.abort();
    controller.current = null;
    setProgress(null);
  };

  const images = entries?.filter(isImage).length ?? 0;
  const others = (entries?.length ?? 0) - images;
  const root = entries ? rootName(entries) : null;
  const stale =
    done && (Object.keys(limits) as (keyof Limits)[]).some((k) => limits[k] !== done.limits[k]);

  const count = (status: Outcome["status"]) => done?.outcomes.filter((o) => o.status === status).length ?? 0;
  const problems = done?.outcomes.filter((o) => o.status === "failed" || o.status === "too-big") ?? [];
  const untouched = done?.outcomes.filter((o) => o.status === "done" && o.untouched).length ?? 0;

  return (
    <div className="folder">
      <input
        ref={folderPicker}
        type="file"
        multiple
        hidden
        onChange={(e) => {
          if (e.target.files?.length) choose(fromInput(e.target.files));
          e.target.value = "";
        }}
      />
      <input
        ref={filesPicker}
        type="file"
        accept="image/*,.heic,.heif"
        multiple
        hidden
        onChange={(e) => {
          if (e.target.files?.length) choose(fromInput(e.target.files));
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

      <motion.div
        className="dropzone"
        initial="rest"
        animate={dragging ? "drag" : "rest"}
        whileHover="hover"
        variants={{ rest: { y: 0 }, hover: { y: -4, transition: soft }, drag: { y: -6, scale: 1.01, transition: soft } }}
        data-active={dragging}
        onDragOver={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragging(true);
        }}
        onDragLeave={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDragging(false);
        }}
        onDrop={async (e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragging(false);
          if (progress) return;
          try {
            choose(await fromDrop(e.dataTransfer.items));
          } catch {
            setError(t.dropError);
          }
        }}
      >
        <Frame />
        <motion.svg
          className="folder-icon"
          viewBox="0 0 48 40"
          aria-hidden="true"
          variants={{
            rest: { rotate: 0, scale: 1, y: 0 },
            hover: { rotate: -6, scale: 1.12, y: -3, transition: spring },
            drag: { rotate: 0, scale: 1.2, y: -6, transition: spring },
          }}
        >
          <path className="folder-back" d="M4 8a4 4 0 0 1 4-4h10l5 5h17a4 4 0 0 1 4 4v19a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4z" />
          <motion.path
            className="folder-front"
            d="M4 16a3 3 0 0 1 3-3h34a3 3 0 0 1 3 3v16a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4z"
            style={{ originY: 1 }}
            variants={{ rest: { skewX: 0, scaleY: 1 }, hover: { skewX: -8, scaleY: 0.86 }, drag: { skewX: -14, scaleY: 0.75 } }}
          />
        </motion.svg>
        <p className="dropzone-title">
          {entries ? (
            <>
              {root ? (
                <>
                  {t.folderNamed} <bdi className="name">{root}</bdi>:{" "}
                </>
              ) : null}
              {t.images(images)}
              {others > 0 && <span className="muted">{t.others(others)}</span>}
            </>
          ) : (
            t.folderEmpty
          )}
        </p>
        <p className="muted">
          {t.folderNote}
        </p>
        <div className="actions">
          <button type="button" className="primary" disabled={!!progress} onClick={() => folderPicker.current?.click()}>
            {entries ? t.pickAnother : t.pickFolder}
          </button>
          <button type="button" disabled={!!progress} onClick={() => filesPicker.current?.click()}>
            {t.pickFiles}
          </button>
        </div>
      </motion.div>

      <AnimatePresence mode="popLayout">
        {entries && !progress && (!done || stale) && (
          <motion.button
            key="start"
            type="button"
            className="download"
            onClick={start}
            initial={{ opacity: 0, y: 16, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1, transition: soft }}
            exit={{ opacity: 0, scale: 0.97, transition: { duration: 0.15 } }}
          >
            {stale ? t.restart : t.start(images)}
          </motion.button>
        )}
      </AnimatePresence>

      <AnimatePresence>
      {progress && (
        <motion.div
          key="progress"
          className="progress"
          aria-live="polite"
          variants={pop}
          initial="hidden"
          animate="show"
          exit="exit"
        >
          <div className="progress-line">
            <span>
              {t.working} <bdi dir="ltr">{`${progress.done} / ${progress.total}`}</bdi>
            </span>
            <button type="button" onClick={cancel}>
              {t.stop}
            </button>
          </div>
          <div
            className="bar"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={progress.total}
            aria-valuenow={progress.done}
          >
            <motion.span
              className="bar-fill"
              initial={false}
              animate={{ scaleX: progress.total ? progress.done / progress.total : 0 }}
              transition={soft}
            />
          </div>
          {progress.current && (
            <bdi className="current" dir="ltr">
              {progress.current}
            </bdi>
          )}
        </motion.div>
      )}
      </AnimatePresence>

      <AnimatePresence>
      {done && !progress && (
        <motion.section
          key="summary"
          className="summary"
          aria-label={t.outcomeLabel}
          aria-live="polite"
          initial="hidden"
          animate="show"
          exit={{ opacity: 0, transition: { duration: 0.15 } }}
          variants={stagger(0.07)}
        >
          {done.empty ? (
            <p className="error">{t.noneDone}</p>
          ) : (
            <motion.a variants={rise} className="download" data-stale={!!stale} href={done.url} download={done.name}>
              {t.downloadZip} <bdi dir="ltr">{done.name}</bdi>
            </motion.a>
          )}
          <motion.ul className="tally" variants={stagger(0.08)}>
            <motion.li variants={rise}>
              <CountUp value={count("done")} /> {t.doneCount}
              {untouched > 0 && <span className="muted">{t.untouchedCount(untouched)}</span>}
            </motion.li>
            {count("too-big") > 0 && (
              <motion.li variants={rise} className="bad">
                <CountUp value={count("too-big")} /> {t.tooBigCount}
              </motion.li>
            )}
            {count("failed") > 0 && (
              <motion.li variants={rise} className="bad">
                <CountUp value={count("failed")} /> {t.failedCount}
              </motion.li>
            )}
            {count("skipped") > 0 && (
              <motion.li variants={rise} className="muted">
                <CountUp value={count("skipped")} /> {t.skippedCount}
              </motion.li>
            )}
          </motion.ul>
          {problems.length > 0 && (
            <motion.details variants={rise}>
              <summary>{t.showProblems}</summary>
              <ul className="problems">
                {problems.map((o) => (
                  <li key={o.path}>
                    <bdi dir="ltr">{o.path}</bdi>
                    <span>
                      {o.status === "failed" ? t.failedWhy : t.tooBigWhy(o.width, o.height, formatBytes(o.bytes))}
                    </span>
                  </li>
                ))}
              </ul>
            </motion.details>
          )}
        </motion.section>
      )}
      </AnimatePresence>
    </div>
  );
}
