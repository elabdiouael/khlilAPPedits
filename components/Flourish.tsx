/** A gold calligraphic stroke under the title that draws itself once the words have landed. */
export default function Flourish() {
  return (
    <svg className="flourish" viewBox="0 0 320 28" aria-hidden="true">
      <path
        className="flourish-line"
        pathLength={1}
        d="M4 16 C 60 4, 100 26, 150 14 S 230 4, 270 16 S 306 22, 316 12"
      />
      <path
        className="flourish-star"
        d="M160 4 L162.4 10.6 L169 8 L166.4 14 L172 16 L166.4 18 L169 24 L162.4 21.4 L160 28 L157.6 21.4 L151 24 L153.6 18 L148 16 L153.6 14 L151 8 L157.6 10.6 Z"
      />
    </svg>
  );
}
