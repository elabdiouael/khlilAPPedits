import { allowsFormat, fitSize, maxBytes, meetsLimits, type Limits } from "./rules";

export type Point = { x: number; y: number };
/** Corners as fractions of the source: top-left, top-right, bottom-right, bottom-left. */
export type Quad = [Point, Point, Point, Point];

export const FULL: Quad = [
  { x: 0, y: 0 },
  { x: 1, y: 0 },
  { x: 1, y: 1 },
  { x: 0, y: 1 },
];

export type Source = {
  file: File;
  canvas: HTMLCanvasElement;
  /** Size of the original file's picture, before any shrinking for the editor. */
  width: number;
  height: number;
  /** Upright JPG or PNG: the file itself may be handed back if it already meets the limits. */
  reusable: boolean;
};

export type Quality = { blurry: boolean; glare: boolean; dark: boolean };

export type Result = {
  blob: Blob;
  width: number;
  height: number;
  extension: "jpg" | "png";
  untouched: boolean;
  /** False only when the size limit could not be reached even at the smallest allowed size. */
  fits: boolean;
  upscaled: boolean;
  padded: boolean;
  quality: Quality;
};

const MAX_SOURCE_SIDE = 4000; // stays under the iOS Safari canvas area limit

function makeCanvas(w: number, h: number) {
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw new Error("canvas unavailable");
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = "high";
  return { canvas, ctx };
}

type Kind = "jpg" | "png" | "heic" | "other";

function sniff(b: Uint8Array): Kind {
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return "jpg";
  if (b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47) return "png";
  const tag = String.fromCharCode(...b.slice(4, 12));
  if (/^ftyp(heic|heix|hevc|hevx|heim|heis|mif1|msf1)/.test(tag)) return "heic";
  return "other";
}

/** EXIF orientation of a JPEG; 1 when absent. */
function jpegOrientation(bytes: Uint8Array): number {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let p = 2;
  while (p + 4 <= v.byteLength && v.getUint8(p) === 0xff) {
    const marker = v.getUint8(p + 1);
    if (marker === 0xda) break;
    const length = v.getUint16(p + 2);
    if (marker === 0xe1 && p + 18 <= v.byteLength && v.getUint32(p + 4) === 0x45786966) {
      const tiff = p + 10;
      const le = v.getUint16(tiff) === 0x4949;
      const ifd = tiff + v.getUint32(tiff + 4, le);
      if (ifd + 2 > v.byteLength) return 1;
      const count = v.getUint16(ifd, le);
      for (let i = 0; i < count && ifd + 14 + i * 12 <= v.byteLength; i++) {
        const entry = ifd + 2 + i * 12;
        if (v.getUint16(entry, le) === 0x0112) return v.getUint16(entry + 8, le);
      }
    }
    p += 2 + length;
  }
  return 1;
}

function viaImageElement(blob: Blob): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("undecodable"));
    };
    img.src = url;
  });
}

async function decode(blob: Blob): Promise<ImageBitmap | HTMLImageElement> {
  try {
    return await createImageBitmap(blob, { imageOrientation: "from-image" });
  } catch {
    return viaImageElement(blob); // SVG, and formats only <img> understands
  }
}

export async function loadSource(file: File): Promise<Source> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const kind = sniff(bytes);

  let image: ImageBitmap | HTMLImageElement;
  try {
    image = await decode(file);
  } catch (error) {
    if (kind !== "heic") throw error;
    // Only Safari reads iPhone HEIC files natively, so load a decoder on demand.
    const { heicTo } = await import("heic-to");
    image = await decode(await heicTo({ blob: file, type: "image/jpeg", quality: 0.98 }));
  }

  const w = "naturalWidth" in image ? image.naturalWidth : image.width;
  const h = "naturalHeight" in image ? image.naturalHeight : image.height;
  if (!w || !h) throw new Error("empty image");

  const scale = Math.min(1, MAX_SOURCE_SIDE / Math.max(w, h));
  const { canvas, ctx } = makeCanvas(
    Math.max(1, Math.round(w * scale)),
    Math.max(1, Math.round(h * scale)),
  );
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
  if ("close" in image) image.close();

  const upright = kind === "png" || (kind === "jpg" && jpegOrientation(bytes) === 1);
  return { file, canvas, width: w, height: h, reusable: upright };
}

/** Quarter turn clockwise, for the picture and for the corners placed on it. */
export function rotateSource(source: Source): Source {
  const { canvas: from } = source;
  const { canvas, ctx } = makeCanvas(from.height, from.width);
  ctx.translate(from.height, 0);
  ctx.rotate(Math.PI / 2);
  ctx.drawImage(from, 0, 0);
  return { ...source, canvas, width: source.height, height: source.width, reusable: false };
}

export function rotateQuad([tl, tr, br, bl]: Quad): Quad {
  const turn = (p: Point) => ({ x: 1 - p.y, y: p.x });
  return [turn(bl), turn(tl), turn(tr), turn(br)];
}

/** Convex, correctly ordered and not collapsed. */
export function isUsableQuad(q: Quad) {
  return q.every((a, i) => {
    const b = q[(i + 1) % 4];
    const c = q[(i + 2) % 4];
    return (b.x - a.x) * (c.y - b.y) - (b.y - a.y) * (c.x - b.x) > 0.005;
  });
}

/** Shrinks in halves first: a single large reduction makes small print shimmer. */
function resample(
  from: HTMLCanvasElement,
  sx: number,
  sy: number,
  sw: number,
  sh: number,
  w: number,
  h: number,
) {
  let current = from;
  while (sw / w > 2 && sh / h > 2) {
    const nw = Math.round(sw / 2);
    const nh = Math.round(sh / 2);
    const step = makeCanvas(nw, nh);
    step.ctx.drawImage(current, sx, sy, sw, sh, 0, 0, nw, nh);
    current = step.canvas;
    [sx, sy, sw, sh] = [0, 0, nw, nh];
  }
  const out = makeCanvas(w, h);
  out.ctx.drawImage(current, sx, sy, sw, sh, 0, 0, w, h);
  return out.canvas;
}

/** Maps the unit square onto a quad (Heckbert's closed form). */
function projection(q: Quad) {
  const [p0, p1, p2, p3] = q;
  const dx1 = p1.x - p2.x;
  const dx2 = p3.x - p2.x;
  const dy1 = p1.y - p2.y;
  const dy2 = p3.y - p2.y;
  const sx = p0.x - p1.x + p2.x - p3.x;
  const sy = p0.y - p1.y + p2.y - p3.y;
  const det = dx1 * dy2 - dx2 * dy1;
  const g = (sx * dy2 - dx2 * sy) / det;
  const h = (dx1 * sy - sx * dy1) / det;
  return {
    a: p1.x - p0.x + g * p1.x,
    b: p3.x - p0.x + h * p3.x,
    c: p0.x,
    d: p1.y - p0.y + g * p1.y,
    e: p3.y - p0.y + h * p3.y,
    f: p0.y,
    g,
    h,
  };
}

/** Flattens the quad to a w × h rectangle with bilinear sampling. */
function straighten(from: HTMLCanvasElement, quad: Quad, w: number, h: number, scale: number) {
  let src = from;
  if (scale < 1) {
    src = resample(
      from, 0, 0, from.width, from.height,
      Math.max(2, Math.round(from.width * scale)),
      Math.max(2, Math.round(from.height * scale)),
    );
  }
  const sw = src.width;
  const sh = src.height;
  const input = src.getContext("2d")!.getImageData(0, 0, sw, sh).data;
  const { canvas, ctx } = makeCanvas(w, h);
  const output = ctx.createImageData(w, h);
  const out = output.data;
  const m = projection(quad);

  for (let y = 0, o = 0; y < h; y++) {
    const v = (y + 0.5) / h;
    for (let x = 0; x < w; x++, o += 4) {
      const u = (x + 0.5) / w;
      const k = m.g * u + m.h * v + 1;
      const px = Math.min(sw - 1, Math.max(0, ((m.a * u + m.b * v + m.c) / k) * sw - 0.5));
      const py = Math.min(sh - 1, Math.max(0, ((m.d * u + m.e * v + m.f) / k) * sh - 0.5));
      const x0 = px | 0;
      const y0 = py | 0;
      const fx = px - x0;
      const fy = py - y0;
      const i00 = (y0 * sw + x0) * 4;
      const i10 = x0 + 1 < sw ? i00 + 4 : i00;
      const down = y0 + 1 < sh ? sw * 4 : 0;
      for (let c = 0; c < 3; c++) {
        const top = input[i00 + c] * (1 - fx) + input[i10 + c] * fx;
        const bottom = input[i00 + down + c] * (1 - fx) + input[i10 + down + c] * fx;
        out[o + c] = top * (1 - fy) + bottom * fy;
      }
      out[o + 3] = 255;
    }
  }
  ctx.putImageData(output, 0, 0);
  return canvas;
}

function toJpeg(canvas: HTMLCanvasElement, quality: number): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error("encode failed"))),
      "image/jpeg",
      quality,
    ),
  );
}

function toPng(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("encode failed"))), "image/png"),
  );
}

/** PNG has no quality setting, so only fewer pixels can make the file lighter. */
async function encodePng(canvas: HTMLCanvasElement, limits: Limits) {
  const budget = maxBytes(limits);
  let current = canvas;
  for (;;) {
    const blob = await toPng(current);
    const smallest = Math.max(limits.minWidth / current.width, limits.minHeight / current.height);
    if (blob.size <= budget || smallest >= 1) return { blob, canvas: current };
    const scale = Math.max(smallest, Math.min(0.95, Math.sqrt(budget / blob.size) * 0.97));
    // Always from the full-size picture: repeated resampling would soften the print.
    const ratio = (current.width * scale) / canvas.width;
    current = resample(
      canvas, 0, 0, canvas.width, canvas.height,
      Math.max(limits.minWidth, Math.floor(canvas.width * ratio)),
      Math.max(limits.minHeight, Math.floor(canvas.height * ratio)),
    );
  }
}

async function encodeJpeg(canvas: HTMLCanvasElement, limits: Limits) {
  const budget = maxBytes(limits);
  let current = canvas;
  for (;;) {
    for (const quality of [0.95, 0.9, 0.85, 0.78, 0.7]) {
      const blob = await toJpeg(current, quality);
      if (blob.size <= budget) return { blob, canvas: current };
    }
    // Fewer pixels read better than heavy compression artefacts.
    const scale = Math.max(
      0.85,
      limits.minWidth / current.width,
      limits.minHeight / current.height,
    );
    if (scale >= 1) {
      for (const quality of [0.6, 0.5, 0.4, 0.3]) {
        const blob = await toJpeg(current, quality);
        if (blob.size <= budget || quality === 0.3) return { blob, canvas: current };
      }
    }
    current = resample(
      current, 0, 0, current.width, current.height,
      Math.max(limits.minWidth, Math.round(current.width * scale)),
      Math.max(limits.minHeight, Math.round(current.height * scale)),
    );
  }
}

/** Rough signals only. The person still has to look at the picture. */
export function inspect(canvas: HTMLCanvasElement): Quality {
  const scale = Math.min(1, 1000 / Math.max(canvas.width, canvas.height));
  const w = Math.round(canvas.width * scale);
  const h = Math.round(canvas.height * scale);
  const small = scale < 1 ? resample(canvas, 0, 0, canvas.width, canvas.height, w, h) : canvas;
  const { data } = small.getContext("2d")!.getImageData(0, 0, w, h);
  const gray = new Float32Array(w * h);
  let total = 0;
  for (let i = 0; i < gray.length; i++) {
    gray[i] = 0.299 * data[i * 4] + 0.587 * data[i * 4 + 1] + 0.114 * data[i * 4 + 2];
    total += gray[i];
  }

  const tile = 20;
  const cols = Math.floor(w / tile);
  const rows = Math.floor(h / tile);
  const edges: number[] = [];
  const blown = new Uint8Array(cols * rows);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      let sum = 0;
      let squares = 0;
      let clipped = 0;
      let n = 0;
      for (let y = Math.max(1, r * tile); y < Math.min(h - 1, (r + 1) * tile); y++) {
        for (let x = Math.max(1, c * tile); x < Math.min(w - 1, (c + 1) * tile); x++) {
          const i = y * w + x;
          const lap = 4 * gray[i] - gray[i - 1] - gray[i + 1] - gray[i - w] - gray[i + w];
          sum += lap;
          squares += lap * lap;
          if (gray[i] >= 250) clipped++;
          n++;
        }
      }
      edges.push(squares / n - (sum / n) ** 2);
      if (clipped / n > 0.95) blown[r * cols + c] = 1;
    }
  }

  // White that touches the frame is background or page margin, not a reflection.
  const queue: number[] = [];
  const visit = (r: number, c: number) => {
    if (r < 0 || c < 0 || r >= rows || c >= cols || !blown[r * cols + c]) return;
    blown[r * cols + c] = 0;
    queue.push(r * cols + c);
  };
  for (let c = 0; c < cols; c++) {
    visit(0, c);
    visit(rows - 1, c);
  }
  for (let r = 0; r < rows; r++) {
    visit(r, 0);
    visit(r, cols - 1);
  }
  while (queue.length) {
    const i = queue.pop()!;
    const r = Math.floor(i / cols);
    const c = i % cols;
    visit(r - 1, c);
    visit(r + 1, c);
    visit(r, c - 1);
    visit(r, c + 1);
  }

  // Judge focus on the most detailed tiles, so plain areas do not count as blur.
  edges.sort((a, b) => a - b);
  const detail = edges[Math.floor(edges.length * 0.95)] ?? 0;
  const glare = blown.reduce((a, b) => a + b, 0) / blown.length;
  return { blurry: detail < 120, glare: glare > 0.006, dark: total / gray.length < 65 };
}

const distance = (a: Point, b: Point, w: number, h: number) =>
  Math.hypot((a.x - b.x) * w, (a.y - b.y) * h);

export async function adapt(source: Source, quad: Quad, limits: Limits): Promise<Result> {
  const { canvas: src, file } = source;
  const isFull = quad.every((p, i) => p.x === FULL[i].x && p.y === FULL[i].y);

  const original = sniff(new Uint8Array(await file.slice(0, 12).arrayBuffer())) === "png" ? "png" : "jpg";

  if (
    isFull &&
    source.reusable &&
    allowsFormat(original, limits) &&
    meetsLimits(source.width, source.height, file.size, limits)
  ) {
    return {
      blob: file,
      width: source.width,
      height: source.height,
      extension: original,
      untouched: true,
      fits: true,
      upscaled: false,
      padded: false,
      quality: inspect(src),
    };
  }

  const [tl, tr, br, bl] = quad;
  const w = Math.max(distance(tl, tr, src.width, src.height), distance(bl, br, src.width, src.height));
  const h = Math.max(distance(tl, bl, src.width, src.height), distance(tr, br, src.width, src.height));
  const fit = fitSize(w, h, limits);
  const rectangular = tl.y === tr.y && bl.y === br.y && tl.x === bl.x && tr.x === br.x;
  const picture = rectangular
    ? resample(src, tl.x * src.width, tl.y * src.height, w, h, fit.drawWidth, fit.drawHeight)
    : straighten(src, quad, fit.drawWidth, fit.drawHeight, fit.drawWidth / w);

  let final = picture;
  if (fit.padded) {
    const page = makeCanvas(fit.width, fit.height);
    page.ctx.fillStyle = "#fff";
    page.ctx.fillRect(0, 0, fit.width, fit.height);
    page.ctx.drawImage(
      picture,
      Math.round((fit.width - fit.drawWidth) / 2),
      Math.round((fit.height - fit.drawHeight) / 2),
    );
    final = page.canvas;
  }

  const extension = limits.format === "png" ? "png" : "jpg";
  const encoded = await (extension === "png" ? encodePng : encodeJpeg)(final, limits);
  return {
    blob: encoded.blob,
    width: encoded.canvas.width,
    height: encoded.canvas.height,
    extension,
    untouched: false,
    fits: meetsLimits(encoded.canvas.width, encoded.canvas.height, encoded.blob.size, limits),
    upscaled: fit.upscaled,
    padded: fit.padded,
    quality: inspect(picture),
  };
}
