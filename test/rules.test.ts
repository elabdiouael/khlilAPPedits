import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_LIMITS as LIMITS, allowsFormat, checkLimits, fitSize, isExact, meetsLimits, type Limits } from "../lib/rules.ts";

test("every input size lands inside the limits", () => {
  for (const w of [1, 50, 399, 400, 777, 1200, 1201, 4032, 12000])
    for (const h of [1, 50, 399, 400, 777, 2000, 2001, 3024, 12000]) {
      const f = fitSize(w, h);
      assert.ok(f.width >= LIMITS.minWidth && f.width <= LIMITS.maxWidth, `${w}x${h} width ${f.width}`);
      assert.ok(f.height >= LIMITS.minHeight && f.height <= LIMITS.maxHeight, `${w}x${h} height ${f.height}`);
      assert.ok(f.drawWidth <= f.width && f.drawHeight <= f.height);
    }
});

test("a phone photo shrinks, keeps proportions and gets no padding", () => {
  assert.deepEqual(fitSize(4032, 3024), {
    width: 1200, height: 900, drawWidth: 1200, drawHeight: 900, upscaled: false, padded: false,
  });
});

test("a size already in range is untouched", () => {
  const f = fitSize(900, 640);
  assert.deepEqual([f.width, f.height, f.upscaled, f.padded], [900, 640, false, false]);
});

test("extreme shapes are padded, never stretched", () => {
  const f = fitSize(4000, 500);
  assert.deepEqual([f.drawWidth, f.drawHeight, f.width, f.height], [1200, 150, 1200, 400]);
});

test("custom limits are respected", () => {
  const custom: Limits = { minWidth: 600, maxWidth: 800, minHeight: 300, maxHeight: 600, maxKB: 300, format: "any" };
  for (const [w, h] of [[4032, 3024], [3024, 4032], [500, 500], [8000, 200]]) {
    const f = fitSize(w, h, custom);
    assert.ok(f.width >= 600 && f.width <= 800 && f.height >= 300 && f.height <= 600, `${w}x${h}`);
  }
  assert.equal(meetsLimits(700, 500, 300_000, custom), true);
  assert.equal(meetsLimits(700, 500, 300_001, custom), false);
});

test("contradictory or empty limits are refused", () => {
  assert.deepEqual(checkLimits(LIMITS), {});
  assert.ok(checkLimits({ ...LIMITS, minWidth: 1300 }).maxWidth);
  assert.ok(checkLimits({ ...LIMITS, maxHeight: NaN }).maxHeight);
  assert.ok(checkLimits({ ...LIMITS, maxKB: 5 }).maxKB);
});

test("an exact size is always met, and never by stretching", () => {
  const exact: Limits = { ...LIMITS, minWidth: 600, maxWidth: 600, minHeight: 800, maxHeight: 800 };
  assert.equal(isExact(exact), true);
  assert.equal(isExact(LIMITS), false);
  assert.deepEqual(checkLimits(exact), {});
  for (const [w, h] of [[4032, 3024], [3024, 4032], [600, 800], [100, 100], [8000, 200]]) {
    const f = fitSize(w, h, exact);
    assert.deepEqual([f.width, f.height], [600, 800], `${w}x${h}`);
    const scale = Math.min(600 / w, 800 / h);
    assert.ok(Math.abs(f.drawWidth - w * scale) <= 1 && Math.abs(f.drawHeight - h * scale) <= 1, `${w}x${h}`);
  }
});

test("the chosen image type decides which files are accepted", () => {
  assert.equal(allowsFormat("jpg", { ...LIMITS, format: "jpg" }), true);
  assert.equal(allowsFormat("png", { ...LIMITS, format: "jpg" }), false);
  assert.equal(allowsFormat("jpg", { ...LIMITS, format: "png" }), false);
  assert.ok(allowsFormat("jpg", LIMITS) && allowsFormat("png", LIMITS));
});
