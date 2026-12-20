/** File types the result may have. "any" lets the tool pick between JPG and PNG. */
export const FORMATS = ["jpg", "png", "any"] as const;
export type Format = (typeof FORMATS)[number];

/** Limits an output image has to meet. Every field can be changed by the person. */
export type Limits = {
  minWidth: number;
  maxWidth: number;
  minHeight: number;
  maxHeight: number;
  /** Decimal kilobytes (1 KB = 1000 bytes). */
  maxKB: number;
  format: Format;
};

/** The portal's published limits for the passport attachment. */
export const DEFAULT_LIMITS: Limits = {
  minWidth: 400,
  maxWidth: 1200,
  minHeight: 400,
  maxHeight: 2000,
  // Decimal megabyte: stays valid whether the portal counts 1,000,000 or 1,048,576.
  maxKB: 1000,
  format: "any",
};

export const BOUNDS = { minPx: 16, maxPx: 8000, minKB: 20, maxKB: 50_000 } as const;

export const maxBytes = (limits: Limits) => limits.maxKB * 1000;

export type LimitError =
  | { kind: "range"; min: number; max: number }
  | { kind: "widthOrder" }
  | { kind: "heightOrder" };

export type LimitErrors = Partial<Record<keyof Limits, LimitError>>;

/** Explains, field by field, why a set of limits cannot be used. Empty when it can. */
export function checkLimits(l: Limits): LimitErrors {
  const errors: LimitErrors = {};
  const px: LimitError = { kind: "range", min: BOUNDS.minPx, max: BOUNDS.maxPx };
  for (const key of ["minWidth", "maxWidth", "minHeight", "maxHeight"] as const) {
    const n = l[key];
    if (!Number.isInteger(n) || n < BOUNDS.minPx || n > BOUNDS.maxPx) errors[key] = px;
  }
  if (!Number.isInteger(l.maxKB) || l.maxKB < BOUNDS.minKB || l.maxKB > BOUNDS.maxKB)
    errors.maxKB = { kind: "range", min: BOUNDS.minKB, max: BOUNDS.maxKB };
  if (!errors.minWidth && !errors.maxWidth && l.minWidth > l.maxWidth) errors.maxWidth = { kind: "widthOrder" };
  if (!errors.minHeight && !errors.maxHeight && l.minHeight > l.maxHeight) errors.maxHeight = { kind: "heightOrder" };
  return errors;
}

export const isUsable = (l: Limits) => Object.keys(checkLimits(l)).length === 0;

/** One exact size rather than a range. */
export const isExact = (l: Limits) => l.minWidth === l.maxWidth && l.minHeight === l.maxHeight;

export const allowsFormat = (extension: "jpg" | "png", { format }: Limits) =>
  format === "any" || format === extension;

export type Fit = {
  /** Final image size. */
  width: number;
  height: number;
  /** Size of the picture inside it. Smaller only when white padding is needed. */
  drawWidth: number;
  drawHeight: number;
  upscaled: boolean;
  padded: boolean;
};

const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));

/** Largest size inside the limits that keeps proportions and avoids enlarging. */
export function fitSize(w: number, h: number, limits: Limits = DEFAULT_LIMITS): Fit {
  const max = Math.min(limits.maxWidth / w, limits.maxHeight / h);
  let scale = Math.min(1, max);
  if (w * scale < limits.minWidth || h * scale < limits.minHeight) {
    scale = Math.min(max, Math.max(limits.minWidth / w, limits.minHeight / h));
  }
  const drawWidth = clamp(Math.round(w * scale), 1, limits.maxWidth);
  const drawHeight = clamp(Math.round(h * scale), 1, limits.maxHeight);
  const width = Math.max(limits.minWidth, drawWidth);
  const height = Math.max(limits.minHeight, drawHeight);
  return {
    width,
    height,
    drawWidth,
    drawHeight,
    upscaled: scale > 1,
    padded: width !== drawWidth || height !== drawHeight,
  };
}

export function meetsLimits(width: number, height: number, bytes: number, limits: Limits = DEFAULT_LIMITS) {
  return (
    width >= limits.minWidth &&
    width <= limits.maxWidth &&
    height >= limits.minHeight &&
    height <= limits.maxHeight &&
    bytes <= maxBytes(limits)
  );
}
