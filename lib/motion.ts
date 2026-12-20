import type { Transition, Variants } from "motion/react";

/** Shared motion language: springy, short, and only transform and opacity. */
export const spring: Transition = { type: "spring", stiffness: 420, damping: 32, mass: 0.8 };
export const soft: Transition = { type: "spring", stiffness: 180, damping: 24 };

export const rise: Variants = {
  hidden: { opacity: 0, y: 24, scale: 0.98 },
  show: { opacity: 1, y: 0, scale: 1, transition: soft },
};

export const stagger = (gap = 0.06, delay = 0): Variants => ({
  hidden: {},
  show: { transition: { staggerChildren: gap, delayChildren: delay } },
});

export const swap: Variants = {
  hidden: { opacity: 0, y: 28, filter: "blur(8px)" },
  show: { opacity: 1, y: 0, filter: "blur(0px)", transition: { ...soft, filter: { duration: 0.35 } } },
  exit: { opacity: 0, y: -18, filter: "blur(6px)", transition: { duration: 0.2 } },
};

export const pop: Variants = {
  hidden: { opacity: 0, height: 0, y: -8 },
  show: { opacity: 1, height: "auto", y: 0, transition: soft },
  exit: { opacity: 0, height: 0, y: -8, transition: { duration: 0.18 } },
};
