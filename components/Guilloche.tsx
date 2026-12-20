/** Security-print rosette, the engraved line pattern found on passport pages. */
function rosette(radius: number, depth: number, petals: number, phase: number) {
  let d = "";
  for (let i = 0; i <= 360; i++) {
    const t = (i / 360) * Math.PI * 2;
    const r = radius + depth * Math.sin(petals * t + phase);
    d += `${i ? "L" : "M"}${(r * Math.cos(t)).toFixed(1)} ${(r * Math.sin(t)).toFixed(1)}`;
  }
  return `${d}Z`;
}

const LINES = Array.from({ length: 22 }, (_, i) =>
  rosette(60 + i * 9, 14 + i * 1.6, 12, (i * Math.PI) / 11),
);

export default function Guilloche() {
  return (
    <svg className="guilloche" viewBox="-300 -300 600 600" aria-hidden="true">
      {LINES.map((d, i) => (
        <path key={i} d={d} />
      ))}
    </svg>
  );
}
