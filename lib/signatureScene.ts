import {
  BufferGeometry,
  Float32BufferAttribute,
  OrthographicCamera,
  Points,
  Scene,
  ShaderMaterial,
  WebGLRenderer,
} from "three";

/**
 * The "made by" signature, drawn as dots sampled from the text.
 * On hover the dots scatter and flee the pointer; on leave they fly home.
 * The loop sleeps once the dots have settled, so an idle signature costs nothing.
 */

const VERTEX = /* glsl */ `
  uniform float uScatter;
  uniform float uTime;
  uniform vec2 uMouse;
  uniform float uDpr;
  attribute vec2 aHome;
  attribute vec3 aSeed;
  varying float vSeed;
  varying float vAway;

  void main() {
    float angle = aSeed.x * 6.2831;
    float reach = 18.0 + aSeed.y * 60.0;
    vec2 drift = vec2(cos(angle + uTime * (0.6 + aSeed.z)), sin(angle * 1.3 + uTime * 0.8)) * reach;
    vec2 p = aHome + drift * uScatter;

    vec2 d = p - uMouse;
    float near = exp(-dot(d, d) / 500.0);
    p += normalize(d + 1e-4) * near * 26.0 * (0.4 + uScatter);

    vSeed = aSeed.z;
    vAway = clamp(uScatter + near, 0.0, 1.0);
    gl_PointSize = (1.35 + aSeed.y * 0.9) * uDpr * (1.0 + 0.8 * vAway);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 0.0, 1.0);
  }
`;

const FRAGMENT = /* glsl */ `
  uniform vec3 uInk;
  uniform vec3 uGold;
  uniform vec3 uRose;
  varying float vSeed;
  varying float vAway;

  void main() {
    vec2 c = gl_PointCoord - 0.5;
    float d = dot(c, c);
    if (d > 0.25) discard;
    vec3 hot = mix(uGold, uRose, step(0.6, vSeed));
    vec3 color = mix(uInk, hot, vAway);
    float a = smoothstep(0.25, 0.05, d);
    gl_FragColor = vec4(color * a, a);
  }
`;

const srgb = (hex: string): [number, number, number] => {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
};

/** Dot positions, in CSS pixels from the top-left, sampled from rendered text. */
function sampleText(text: string, font: string, width: number, height: number, step: number) {
  // Drawn at 2× so thin strokes still yield dots; positions come back in CSS pixels.
  const k = 2;
  const scratch = document.createElement("canvas");
  scratch.width = width * k;
  scratch.height = height * k;
  const ctx = scratch.getContext("2d", { willReadFrequently: true })!;
  ctx.scale(k, k);
  ctx.font = font;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillStyle = "#000";
  ctx.fillText(text, width / 2, height / 2);
  const w = width * k;
  const { data } = ctx.getImageData(0, 0, w, height * k);
  const points: number[] = [];
  const s = Math.max(1, Math.round(step * k));
  for (let y = 0; y < height * k; y += s)
    for (let x = 0; x < w; x += s) if (data[(y * w + x) * 4 + 3] > 128) points.push(x / k, y / k);
  return points;
}

export function createSignature(
  host: HTMLElement,
  canvas: HTMLCanvasElement,
  { text, font, reduced }: { text: string; font: string; reduced: boolean },
) {
  const width = host.clientWidth;
  const height = host.clientHeight;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);

  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: false });
  renderer.setPixelRatio(dpr);
  renderer.setSize(width, height, false);
  renderer.setClearColor(0x000000, 0);

  // Camera in CSS pixels with y pointing down, like the page.
  const camera = new OrthographicCamera(0, width, 0, height, -1, 1);
  const scene = new Scene();

  const home = sampleText(text, font, width, height, 1.5);
  const count = home.length / 2;
  const seeds = new Float32Array(count * 3);
  for (let i = 0; i < seeds.length; i++) seeds[i] = Math.random();
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(new Float32Array(count * 3), 3));
  geometry.setAttribute("aHome", new Float32BufferAttribute(home, 2));
  geometry.setAttribute("aSeed", new Float32BufferAttribute(seeds, 3));

  const uniforms = {
    uScatter: { value: 0 },
    uTime: { value: 0 },
    uMouse: { value: [-999, -999] as [number, number] },
    uDpr: { value: dpr },
    uInk: { value: srgb("#0c4a3b") },
    uGold: { value: srgb("#b8862b") },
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
  const dots = new Points(geometry, material);
  dots.frustumCulled = false;
  scene.add(dots);

  let hovering = false;
  let clock = 0;
  let last = performance.now();
  let frame = 0;
  let running = false;

  const step = (now: number) => {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    clock += dt;
    uniforms.uTime.value = clock;
    const goal = hovering ? 1 : 0;
    // Out fast and bouncy, home a little slower.
    uniforms.uScatter.value += (goal - uniforms.uScatter.value) * (1 - Math.exp(-dt * (hovering ? 7 : 4)));
    renderer.render(scene, camera);
    const settled = !hovering && uniforms.uScatter.value < 0.002;
    if (settled) {
      uniforms.uScatter.value = 0;
      uniforms.uMouse.value = [-999, -999];
      renderer.render(scene, camera);
      running = false;
      return;
    }
    frame = requestAnimationFrame(step);
  };
  const wake = () => {
    if (running || reduced) return;
    running = true;
    last = performance.now();
    frame = requestAnimationFrame(step);
  };

  const local = (e: PointerEvent): [number, number] => {
    const box = host.getBoundingClientRect();
    return [e.clientX - box.left, e.clientY - box.top];
  };
  const enter = (e: PointerEvent) => {
    hovering = true;
    uniforms.uMouse.value = local(e);
    wake();
  };
  const move = (e: PointerEvent) => {
    uniforms.uMouse.value = local(e);
    wake();
  };
  const leave = () => {
    hovering = false;
    wake();
  };

  host.addEventListener("pointerenter", enter);
  host.addEventListener("pointermove", move);
  host.addEventListener("pointerleave", leave);
  renderer.render(scene, camera);

  return () => {
    cancelAnimationFrame(frame);
    host.removeEventListener("pointerenter", enter);
    host.removeEventListener("pointermove", move);
    host.removeEventListener("pointerleave", leave);
    geometry.dispose();
    material.dispose();
    renderer.dispose();
  };
}
