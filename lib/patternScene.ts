import { Mesh, OrthographicCamera, PlaneGeometry, Scene, ShaderMaterial, WebGLRenderer } from "three";

/**
 * Page background: a living Moroccan zellige of eight-pointed stars (khatam),
 * drawn in one fragment shader on a single full-screen quad.
 *
 * - Stars near the pointer turn and swell, as if the hand stirs the tiles.
 * - The pointer leaves a gold comet trail; faster moves burn brighter.
 * - A press sends a shockwave that flips the tiles and flashes them rose.
 * - Ambient life: a sun sweep crosses the wall, small stars twinkle,
 *   the wall drifts and follows scroll and pointer with a little parallax.
 *
 * Frame budget: resolution adapts to the measured frame time, the loop runs at
 * half rate while nothing moves, and it stops when the tab is hidden.
 */

const TRAIL = 12;
const RIPPLES = 4;

const VERTEX = /* glsl */ `
  void main() {
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

const FRAGMENT = /* glsl */ `
  precision highp float;
  uniform vec2 uRes;       // CSS pixels
  uniform float uDpr;      // device pixels per CSS pixel, as rendered
  uniform float uTime;
  uniform vec2 uMouse;     // CSS pixels, y down
  uniform float uHover;
  uniform float uSpeed;    // 0..1, how fast the pointer moves
  uniform float uScroll;
  uniform float uCell;
  uniform float uContent;
  uniform vec3 uTrail[${TRAIL}];     // xy, strength
  uniform vec3 uRipples[${RIPPLES}]; // xy, start time
  uniform vec4 uTrailBox;  // min xy, max xy of the trail, padded: pixels outside skip it
  uniform float uRippleOn; // 0 when no wave is alive
  uniform vec3 uInk;
  uniform vec3 uTeal;
  uniform vec3 uGold;
  uniform vec3 uRose;

  mat2 rot(float a) { float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }
  float box(vec2 p, float r) { vec2 d = abs(p) - r; return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0); }
  float star(vec2 p, float r) { return min(box(p, r), box(rot(0.7853982) * p, r)); }
  float octagon(vec2 p, float r) { return max(box(p, r), box(rot(0.7853982) * p, r)); }
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

  void main() {
    vec2 px = vec2(gl_FragCoord.x, uRes.y * uDpr - gl_FragCoord.y) / uDpr;
    vec2 centre = uRes * 0.5;

    // Drift, scroll and pointer parallax move the wall, never the light.
    vec2 shift = vec2(uTime * 6.0, uTime * 3.5 + uScroll * 0.25) - (uMouse - centre) * 0.02 * uHover;
    vec2 p = (px + shift) / uCell;
    vec2 cell = floor(p);
    vec2 q = fract(p) - 0.5;
    vec2 cellCentre = (cell + 0.5) * uCell - shift;

    // Pointer near this tile.
    vec2 dm = cellCentre - uMouse;
    float near = exp(-dot(dm, dm) / (180.0 * 180.0)) * uHover;

    // Shockwaves from presses: a front that flips the tiles it passes.
    float flip = 0.0;
    float ring = 0.0;
    if (uRippleOn > 0.5) for (int i = 0; i < ${RIPPLES}; i++) {
      float age = uTime - uRipples[i].z;
      if (age < 0.0 || age > 3.0) continue;
      float front = age * 440.0;
      float fade = exp(-age * 1.1);
      flip += exp(-pow((length(cellCentre - uRipples[i].xy) - front) / 120.0, 2.0)) * fade * 1.3;
      ring += exp(-pow((length(px - uRipples[i].xy) - front) / 34.0, 2.0)) * fade;
    }
    flip = min(flip, 1.0);

    // Each tile turns and swells with the pointer and the wave; a slow breath when idle.
    float h = hash(cell);
    float breath = 0.1 * sin(uTime * 0.5 + (cell.x - cell.y) * 0.6);
    float angle = breath + near * 0.7853982 + flip * 1.5707963;
    float grow = 1.0 + near * 0.22 + flip * 0.18;
    vec2 qr = rot(angle) * q / grow;

    vec2 c = fract(p + 0.5) - 0.5;
    vec2 cr = rot(-angle * 0.8) * c;

    float big = star(qr, 0.25) * grow;
    float small = star(cr, 0.115);
    float inner = octagon(qr, 0.155) * grow;
    float diag = abs(abs(q.x) - abs(q.y)) * 0.7071;
    float strap = max(max(diag, -min(big, small)), -(abs(q.x) + abs(q.y) - 0.62));

    float w = 1.0 / uCell;
    float line = smoothstep(1.6 * w, 0.4 * w, abs(big));
    line = max(line, smoothstep(1.4 * w, 0.3 * w, abs(small)));
    line = max(line, 0.7 * smoothstep(1.2 * w, 0.2 * w, abs(inner)));
    line = max(line, 0.75 * smoothstep(1.2 * w, 0.2 * w, strap));

    float checker = mod(cell.x + cell.y, 2.0);
    float fillBig = smoothstep(w, -w, big) * (0.45 + 0.55 * checker);
    float fillSmall = smoothstep(w, -w, small);

    // Gold comet trail behind the pointer.
    float trail = 0.0;
    bool inTrail = px.x > uTrailBox.x && px.y > uTrailBox.y && px.x < uTrailBox.z && px.y < uTrailBox.w;
    if (inTrail) for (int i = 0; i < ${TRAIL}; i++) {
      vec2 d = px - uTrail[i].xy;
      float r = 70.0 + 50.0 * uTrail[i].z;
      trail += uTrail[i].z * exp(-dot(d, d) / (r * r));
    }
    vec2 dp = px - uMouse;
    float halo = exp(-dot(dp, dp) / (240.0 * 240.0)) * uHover * (0.7 + 0.6 * uSpeed);
    float light = min(1.0, halo + trail * 0.55);

    // Sunlight sweeping across the wall every few seconds.
    float span = uRes.x + uRes.y;
    float sweepPos = mod(uTime * 180.0, span * 2.2) - span * 0.6;
    float sun = exp(-pow((px.x + px.y * 0.55 - sweepPos) / 150.0, 2.0));

    // Small stars twinkle now and then.
    float twinkle = pow(max(0.0, sin(uTime * 0.8 + h * 40.0)), 24.0);

    float wave = 0.5 + 0.5 * sin(length(px - centre) / 140.0 - uTime * 0.7);
    float side = smoothstep(uContent * 0.42, uContent * 0.62, abs(px.x - centre.x));
    float calm = mix(0.45, 1.0, side);

    vec3 lineColor = mix(uInk, uGold, clamp(light + sun * 0.5 + near * 0.4, 0.0, 1.0));
    lineColor = mix(lineColor, uRose, clamp(flip * 0.8 + ring, 0.0, 1.0));
    vec3 fillColor = mix(uTeal, uGold, clamp(light * 0.9 + twinkle * fillSmall, 0.0, 1.0));
    fillColor = mix(fillColor, uRose, flip * 0.6);

    float aLine = line * ((0.15 + 0.07 * wave + 0.12 * sun) * calm + 0.6 * light + 0.35 * near + 0.6 * flip);
    float aFill = (fillBig * 0.05 + fillSmall * 0.07) * (0.7 + 0.6 * wave) * calm
      + (fillBig + fillSmall) * (light * 0.16 + flip * 0.14)
      + fillSmall * twinkle * 0.35 * calm;
    float aRing = ring * 0.45;

    float a = min(1.0, aLine + aFill * (1.0 - aLine) + aRing);
    vec3 color = (lineColor * aLine + fillColor * aFill * (1.0 - aLine) + uGold * aRing) / max(a, 1e-4);
    gl_FragColor = vec4(color * a, a);
  }
`;

const srgb = (hex: string): [number, number, number] => {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
};

export function createPatternScene(canvas: HTMLCanvasElement, { reduced }: { reduced: boolean }) {
  const baseDpr = Math.min(window.devicePixelRatio || 1, 1.25); // a soft pattern needs no more
  let quality = 1; // multiplies the pixel ratio; lowered when frames run late
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: false, powerPreference: "high-performance" });
  renderer.setPixelRatio(baseDpr);
  renderer.setClearColor(0x000000, 0);

  const trail = new Float32Array(TRAIL * 3).fill(-9999);
  for (let i = 2; i < trail.length; i += 3) trail[i] = 0;
  const ripples = new Float32Array(RIPPLES * 3);
  for (let i = 2; i < ripples.length; i += 3) ripples[i] = -100;

  const uniforms = {
    uRes: { value: [1, 1] as [number, number] },
    uDpr: { value: baseDpr },
    uTime: { value: 0 },
    uMouse: { value: [-9999, -9999] as [number, number] },
    uHover: { value: 0 },
    uSpeed: { value: 0 },
    uScroll: { value: 0 },
    uCell: { value: 104 },
    uContent: { value: 1120 },
    uTrail: { value: trail },
    uRipples: { value: ripples },
    uTrailBox: { value: [0, 0, -1, -1] as [number, number, number, number] },
    uRippleOn: { value: 0 },
    uInk: { value: srgb("#0c4a3b") },
    uTeal: { value: srgb("#1f8a6d") },
    uGold: { value: srgb("#c08f2e") },
    uRose: { value: srgb("#b0246a") },
  };
  const material = new ShaderMaterial({
    uniforms,
    vertexShader: VERTEX,
    fragmentShader: FRAGMENT,
    transparent: true,
    premultipliedAlpha: true,
    depthTest: false,
    depthWrite: false,
  });
  const geometry = new PlaneGeometry(2, 2);
  const quad = new Mesh(geometry, material);
  quad.frustumCulled = false;
  const scene = new Scene();
  scene.add(quad);
  const camera = new OrthographicCamera(-1, 1, 1, -1, 0, 1);

  const pointer = { x: -9999, y: -9999, hover: 0, speed: 0 };
  let rippleIndex = 0;
  let trailHead = 0;
  let clock = 0;

  const draw = (dt: number) => {
    clock += dt;
    uniforms.uTime.value = clock;
    uniforms.uScroll.value = window.scrollY;
    const ease = 1 - Math.exp(-dt * 6);
    uniforms.uHover.value += (pointer.hover - uniforms.uHover.value) * ease;
    uniforms.uSpeed.value += (Math.min(1, pointer.speed / 2200) - uniforms.uSpeed.value) * ease;
    pointer.speed *= Math.exp(-dt * 6);

    const [mx, my] = uniforms.uMouse.value;
    const follow = Math.min(1, ease * 2);
    const next: [number, number] =
      mx < -999 ? [pointer.x, pointer.y] : [mx + (pointer.x - mx) * follow, my + (pointer.y - my) * follow];
    uniforms.uMouse.value = next;

    // The trail keeps the last positions; each point fades with time.
    const fadeBy = Math.exp(-dt * 3.2);
    for (let i = 2; i < trail.length; i += 3) trail[i] *= fadeBy;
    const moved = Math.hypot(next[0] - mx, next[1] - my);
    if (moved > 2 && pointer.hover > 0) {
      trailHead = (trailHead + 1) % TRAIL;
      trail[trailHead * 3] = next[0];
      trail[trailHead * 3 + 1] = next[1];
      trail[trailHead * 3 + 2] = Math.min(1, 0.25 + moved / 40);
    }
    // Bounding box of the live trail points, padded by the glow radius.
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (let i = 0; i < TRAIL; i++) {
      if (trail[i * 3 + 2] < 0.01) continue;
      x0 = Math.min(x0, trail[i * 3]);
      y0 = Math.min(y0, trail[i * 3 + 1]);
      x1 = Math.max(x1, trail[i * 3]);
      y1 = Math.max(y1, trail[i * 3 + 1]);
    }
    uniforms.uTrailBox.value = x1 < x0 ? [0, 0, -1, -1] : [x0 - 260, y0 - 260, x1 + 260, y1 + 260];
    let alive = 0;
    for (let i = 0; i < RIPPLES; i++) if (clock - ripples[i * 3 + 2] < 3) alive = 1;
    uniforms.uRippleOn.value = alive;
    renderer.render(scene, camera);
  };

  const resize = () => {
    const w = window.innerWidth;
    const h = window.innerHeight;
    renderer.setSize(w, h, false);
    uniforms.uRes.value = [w, h];
    uniforms.uCell.value = w < 600 ? 76 : 104;
    uniforms.uContent.value = Math.min(1120, w);
    if (reduced) draw(0);
  };

  const setQuality = (q: number) => {
    quality = q;
    canvas.dataset.quality = q.toFixed(2);
    const ratio = baseDpr * quality;
    renderer.setPixelRatio(ratio);
    uniforms.uDpr.value = ratio;
    resize();
  };

  let frame = 0;
  let running = false;
  let lastFrame = performance.now();
  let lastDraw = lastFrame;
  let lastInput = 0;
  let tick = 0;
  let frameTime = 16.7;
  let slowFrames = 0;
  let fastFrames = 0;

  const loop = (now: number) => {
    const gap = now - lastFrame;
    lastFrame = now;
    // Smoothed frame interval: too slow lowers the resolution, plenty of room raises it back.
    frameTime += (gap - frameTime) * 0.1;
    if (frameTime > 24) {
      fastFrames = 0;
      if (++slowFrames > 40 && quality > 0.55) {
        setQuality(Math.max(0.55, quality - 0.15));
        slowFrames = 0;
      }
    } else if (frameTime < 17.5) {
      slowFrames = 0;
      if (++fastFrames > 240 && quality < 1) {
        setQuality(Math.min(1, quality + 0.1));
        fastFrames = 0;
      }
    }

    const lively = now - lastInput < 1500 || uniforms.uSpeed.value > 0.02 || uniforms.uRippleOn.value > 0;
    if (lively || ++tick % 2 === 0) {
      draw(Math.min(0.08, (now - lastDraw) / 1000));
      lastDraw = now;
    }
    frame = requestAnimationFrame(loop);
  };

  const sync = () => {
    if (!document.hidden && !reduced && !running) {
      running = true;
      lastFrame = lastDraw = performance.now();
      frame = requestAnimationFrame(loop);
    } else if (document.hidden && running) {
      running = false;
      cancelAnimationFrame(frame);
    }
  };

  let prev = { x: 0, y: 0, t: 0 };
  const move = (e: PointerEvent) => {
    const t = performance.now();
    const dt = Math.max(1, t - prev.t) / 1000;
    pointer.speed = Math.max(pointer.speed, Math.hypot(e.clientX - prev.x, e.clientY - prev.y) / dt);
    prev = { x: e.clientX, y: e.clientY, t };
    // Over the 3D card the wall is hidden anyway: leave the frame budget to the card.
    if (!(e.target as Element | null)?.closest?.(".page")) lastInput = t;
    pointer.x = e.clientX;
    pointer.y = e.clientY;
    pointer.hover = 1;
    if (reduced) draw(0);
  };
  const press = (e: PointerEvent) => {
    lastInput = performance.now();
    ripples[rippleIndex * 3] = e.clientX;
    ripples[rippleIndex * 3 + 1] = e.clientY;
    ripples[rippleIndex * 3 + 2] = clock;
    rippleIndex = (rippleIndex + 1) % RIPPLES;
  };
  const leave = () => {
    pointer.hover = 0;
    if (reduced) draw(0);
  };
  const scroll = () => {
    lastInput = performance.now();
    if (reduced) draw(0);
  };

  window.addEventListener("resize", resize);
  window.addEventListener("pointermove", move, { passive: true });
  window.addEventListener("pointerdown", press, { passive: true });
  window.addEventListener("scroll", scroll, { passive: true });
  document.documentElement.addEventListener("pointerleave", leave);
  document.addEventListener("visibilitychange", sync);
  resize();
  draw(0.016);
  sync();

  return () => {
    running = false;
    cancelAnimationFrame(frame);
    window.removeEventListener("resize", resize);
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerdown", press);
    window.removeEventListener("scroll", scroll);
    document.documentElement.removeEventListener("pointerleave", leave);
    document.removeEventListener("visibilitychange", sync);
    geometry.dispose();
    material.dispose();
    renderer.dispose();
  };
}
