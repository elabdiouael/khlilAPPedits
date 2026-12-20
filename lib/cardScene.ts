import {
  BufferGeometry,
  Float32BufferAttribute,
  LineSegments,
  NormalBlending,
  OrthographicCamera,
  Points,
  Scene,
  ShaderMaterial,
  WebGLRenderer,
} from "three";

/**
 * The upload card's living background: a passport-style guilloche rosette and a
 * cloud of ink particles that bend away from the pointer and ripple on press.
 * Every vertex moves in the shaders, so a frame costs the CPU a few uniforms.
 */

const RINGS = 24;
const STEPS = 360;
const PARTICLES = 900;

const COMMON = /* glsl */ `
  uniform float uTime;
  uniform float uHover;
  uniform float uAspect;
  uniform vec2 uCenter;
  uniform vec2 uMouse;
  uniform vec3 uRipple; // xy: where, z: when
  uniform float uDpr;

  // Pushes a point away from the pointer and along the press ripple.
  // Returns the displaced point; glow says how much it was touched.
  vec2 touch(vec2 p, out float glow) {
    vec2 d = p - uMouse;
    float near = exp(-dot(d, d) * 16.0);
    p += normalize(d + 1e-5) * near * uHover * 0.09;

    float age = uTime - uRipple.z;
    vec2 r = p - uRipple.xy;
    float front = exp(-pow((length(r) - age * 0.95) * 12.0, 2.0)) * exp(-age * 1.4) * step(0.0, age);
    p += normalize(r + 1e-5) * front * 0.045;

    glow = near * uHover + front * 1.6;
    return p;
  }
`;

const RING_VERTEX = /* glsl */ `
  ${COMMON}
  attribute float aT;
  attribute float aRing;
  varying float vGlow;
  varying float vRing;

  void main() {
    float k = aRing / ${RINGS.toFixed(1)};
    float spin = mod(aRing, 2.0) < 1.0 ? 1.0 : -1.0;
    float speed = 0.12 * (1.0 + uHover * 2.2);
    float phase = aRing * 0.2856 + uTime * speed * spin;
    float r = 0.11 + k * 0.5
      + (0.03 + k * 0.07) * sin(12.0 * aT + phase)
      + 0.012 * sin(5.0 * aT - uTime * 0.6 + aRing);
    vec2 p = uCenter + vec2(cos(aT), sin(aT)) * r;
    float glow;
    p = touch(p, glow);
    vGlow = glow;
    vRing = k;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 0.0, 1.0);
  }
`;

const RING_FRAGMENT = /* glsl */ `
  uniform vec3 uInk;
  uniform vec3 uHot;
  uniform float uHover;
  varying float vGlow;
  varying float vRing;

  void main() {
    float g = clamp(vGlow, 0.0, 1.0);
    vec3 color = mix(uInk, uHot, g);
    float alpha = 0.2 + 0.16 * uHover + 0.1 * (1.0 - vRing) + g * 0.7;
    gl_FragColor = vec4(color, min(alpha, 1.0));
  }
`;

const DUST_VERTEX = /* glsl */ `
  ${COMMON}
  attribute vec3 aSeed;
  varying float vGlow;
  varying float vSeed;

  void main() {
    float angle = aSeed.x * 6.2831 + uTime * (0.03 + aSeed.y * 0.07) * (aSeed.z > 0.5 ? 1.0 : -1.0);
    float radius = 0.08 + aSeed.z * 0.75 + 0.03 * sin(uTime * 0.8 + aSeed.y * 20.0);
    vec2 p = uCenter + vec2(cos(angle) * radius * 1.25, sin(angle) * radius);
    float glow;
    p = touch(p, glow);
    vGlow = glow;
    vSeed = aSeed.y;
    gl_PointSize = (1.4 + aSeed.y * 2.6) * uDpr * (1.0 + glow * 1.5);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 0.0, 1.0);
  }
`;

const DUST_FRAGMENT = /* glsl */ `
  uniform vec3 uInk;
  uniform vec3 uHot;
  uniform float uHover;
  varying float vGlow;
  varying float vSeed;

  void main() {
    vec2 c = gl_PointCoord - 0.5;
    float d = dot(c, c);
    if (d > 0.25) discard;
    float g = clamp(vGlow, 0.0, 1.0);
    float soft = smoothstep(0.25, 0.0, d);
    vec3 color = mix(uInk, uHot, max(g, step(0.82, vSeed) * 0.7));
    gl_FragColor = vec4(color, soft * (0.35 + 0.3 * uHover + g * 0.65));
  }
`;

const srgb = (hex: string): [number, number, number] => {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
};

export type CardScene = {
  /** Pointer in the card, 0..1 from the top-left corner. */
  point: (u: number, v: number) => void;
  hover: (on: boolean) => void;
  ripple: (u: number, v: number) => void;
  active: (on: boolean) => void;
  direction: (rtl: boolean) => void;
  dispose: () => void;
};

export function createCardScene(
  host: HTMLElement,
  canvas: HTMLCanvasElement,
  { rtl, reduced }: { rtl: boolean; reduced: boolean },
): CardScene {
  const dprCap = Math.min(window.devicePixelRatio || 1, 1.75);
  const renderer = new WebGLRenderer({
    canvas,
    alpha: true,
    antialias: dprCap < 2,
    powerPreference: "high-performance",
    preserveDrawingBuffer: false,
  });
  renderer.setPixelRatio(dprCap);
  renderer.setClearColor(0x000000, 0);

  const scene = new Scene();
  const camera = new OrthographicCamera(-0.5, 0.5, 0.5, -0.5, -1, 1);

  const uniforms = {
    uTime: { value: 0 },
    uHover: { value: 0 },
    uAspect: { value: 1 },
    uCenter: { value: [0, 0] as [number, number] },
    uMouse: { value: [10, 10] as [number, number] },
    uRipple: { value: [0, 0, -100] as [number, number, number] },
    uDpr: { value: dprCap },
    // Raw sRGB values: the shaders write straight to the screen, with no colour conversion.
    uInk: { value: srgb("#0c4a3b") },
    uHot: { value: srgb("#b0246a") },
  };

  // Rosette: each ring is a closed curve drawn as pairs of points.
  const t: number[] = [];
  const ring: number[] = [];
  for (let r = 0; r < RINGS; r++) {
    for (let i = 0; i < STEPS; i++) {
      t.push((i / STEPS) * Math.PI * 2, ((i + 1) / STEPS) * Math.PI * 2);
      ring.push(r, r);
    }
  }
  const ringGeometry = new BufferGeometry();
  // Positions are computed in the shader; this only gives three.js a vertex count.
  ringGeometry.setAttribute("position", new Float32BufferAttribute(new Float32Array(t.length * 3), 3));
  ringGeometry.setAttribute("aT", new Float32BufferAttribute(t, 1));
  ringGeometry.setAttribute("aRing", new Float32BufferAttribute(ring, 1));
  const ringMaterial = new ShaderMaterial({
    uniforms,
    vertexShader: RING_VERTEX,
    fragmentShader: RING_FRAGMENT,
    transparent: true,
    depthWrite: false,
    depthTest: false,
    blending: NormalBlending,
  });
  const rings = new LineSegments(ringGeometry, ringMaterial);
  rings.frustumCulled = false;
  scene.add(rings);

  const seeds = new Float32Array(PARTICLES * 3);
  for (let i = 0; i < seeds.length; i++) seeds[i] = Math.random();
  const dustGeometry = new BufferGeometry();
  dustGeometry.setAttribute("position", new Float32BufferAttribute(new Float32Array(PARTICLES * 3), 3));
  dustGeometry.setAttribute("aSeed", new Float32BufferAttribute(seeds, 3));
  const dustMaterial = new ShaderMaterial({
    uniforms,
    vertexShader: DUST_VERTEX,
    fragmentShader: DUST_FRAGMENT,
    transparent: true,
    depthWrite: false,
    depthTest: false,
    // Additive blending would vanish on light paper.
    blending: NormalBlending,
  });
  const dust = new Points(dustGeometry, dustMaterial);
  dust.frustumCulled = false;
  scene.add(dust);

  // Eased state, so the pointer drags the ink instead of teleporting it.
  const target = { x: 10, y: 10, hover: 0 };
  let active = false;
  let aspect = 1;
  let rightToLeft = rtl;

  const toWorld = (u: number, v: number): [number, number] => [(u - 0.5) * aspect, 0.5 - v];

  const resize = () => {
    const { width, height } = host.getBoundingClientRect();
    if (!width || !height) return;
    aspect = width / height;
    camera.left = -aspect / 2;
    camera.right = aspect / 2;
    camera.updateProjectionMatrix();
    uniforms.uAspect.value = aspect;
    // The rosette sits behind the portrait, at the inline end of the card.
    uniforms.uCenter.value = [(rightToLeft ? -1 : 1) * aspect * 0.26, 0.02];
    renderer.setSize(width, height, false);
    if (reduced) draw(0);
  };

  let last = performance.now();
  let clock = 0;
  const draw = (dt: number) => {
    clock += dt;
    uniforms.uTime.value = clock;
    const goal = active ? 1.6 : target.hover;
    const ease = 1 - Math.exp(-dt * 6);
    uniforms.uHover.value += (goal - uniforms.uHover.value) * ease;
    const [mx, my] = uniforms.uMouse.value;
    uniforms.uMouse.value = [mx + (target.x - mx) * ease * 1.6, my + (target.y - my) * ease * 1.6];
    renderer.render(scene, camera);
  };

  let frame = 0;
  let running = false;
  const loop = (now: number) => {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    draw(dt);
    frame = requestAnimationFrame(loop);
  };
  const start = () => {
    if (running || reduced) return;
    running = true;
    last = performance.now();
    frame = requestAnimationFrame(loop);
  };
  const stop = () => {
    running = false;
    cancelAnimationFrame(frame);
  };

  // Only animate while the card is on screen and the tab is visible.
  let onScreen = true;
  const sync = () => (onScreen && !document.hidden ? start() : stop());
  const io = new IntersectionObserver(([entry]) => {
    onScreen = entry.isIntersecting;
    sync();
  });
  io.observe(host);
  document.addEventListener("visibilitychange", sync);
  const ro = new ResizeObserver(resize);
  ro.observe(host);
  resize();
  draw(0.016);
  sync();

  return {
    point(u, v) {
      [target.x, target.y] = toWorld(u, v);
      if (Math.abs(uniforms.uMouse.value[0]) > 5) uniforms.uMouse.value = [target.x, target.y];
    },
    hover(on) {
      target.hover = on ? 1 : 0;
      if (!on) [target.x, target.y] = [10, 10];
      if (reduced) draw(0);
    },
    ripple(u, v) {
      const [x, y] = toWorld(u, v);
      uniforms.uRipple.value = [x, y, clock];
    },
    active(on) {
      active = on;
    },
    direction(next) {
      rightToLeft = next;
      resize();
    },
    dispose() {
      stop();
      io.disconnect();
      ro.disconnect();
      document.removeEventListener("visibilitychange", sync);
      ringGeometry.dispose();
      ringMaterial.dispose();
      dustGeometry.dispose();
      dustMaterial.dispose();
      renderer.dispose();
    },
  };
}
