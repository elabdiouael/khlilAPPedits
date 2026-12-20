# 01 - Frontend & UI Layer

> **Files:** `16` | **LOC:** `3102` | **Scope:** Pages, UI components, layouts, views, 3D scenes, templates and stylesheets.
> **Depends on:** Utils / Scripts / Tests (19) | **Used by:** —
> Legend: `←in →out` = imported-by / imports count · `:L42` = line · `HUB` = high-impact file (run `impact` before editing).

## Folder Layout

```mermaid
flowchart LR
    R01["Frontend / UI"]
    R01_0["app<br/>3 files · 1588 LOC"]
    R01 --> R01_0
    R01_1["components<br/>13 files · 1514 LOC"]
    R01 --> R01_1
```

## Routes & Endpoints

- `app/page.tsx`: `PAGE /` :L1

## Files & Line-Indexed Signatures

| File | LOC | Deps | Purpose — Key Symbols |
| :--- | ---: | :---: | :--- |
| `app/globals.css` | 1560 | ←0 →0 | _12 CSS vars · classes: .fx, .fx-on, .fx-ripple, .pill, .label, .limits, .checks (+62)_ — _(no symbols)_ |
| `app/layout.tsx` `layout` | 23 | ←0 →1 | const `metadata` :L8, const `viewport` :L13, comp `RootLayout` :L15 |
| `app/page.tsx` | 5 | ←0 →1 | comp `Page` :L3 |
| `components/AnimatedWords.tsx` `HUB←3 · client` | 55 | ←3 →0 | _Words come in one after another._ — comp `AnimatedWords` :L13, const `split` :L55 |
| `components/CornerEditor.tsx` `client` | 96 | ←1 →2 | fn `clamp` :L13, comp `CornerEditor` :L15 |
| `components/CountUp.tsx` `client` | 35 | ←2 →0 | _A number that rolls up to its value instead of appearing at once._ — comp `CountUp` :L7 |
| `components/Flourish.tsx` | 16 | ←1 →0 | _A gold calligraphic stroke under the title that draws itself once the words have landed._ — comp `Flourish` :L2 |
| `components/FolderTool.tsx` `client` | 317 | ←1 →6 | fn `formatBytes` :L12, type `Done` :L15, comp `FolderTool` :L17 |
| `components/Frame.tsx` `HUB←3 · client` | 44 | ←3 →0 | _A manuscript-style frame for a panel: a fine inner rule that draws itself in and four corner ornaments (a quarter ros..._ — comp `Frame` :L10 |
| `components/Guilloche.tsx` | 24 | ←1 →0 | _Security-print rosette, the engraved line pattern found on passport pages._ — fn `rosette` :L2, comp `Guilloche` :L16 |
| `components/HoloCard.tsx` `client` | 104 | ←1 →4 | _The empty state: a blank passport data page that reacts to the pointer._ — comp `HoloCard` :L10 |
| `components/HoverFx.tsx` `client` | 110 | ←1 →0 | _One listener for the whole page gives every button and link the same feel: a magnetic pull toward the pointer, a ligh..._ — type `Movers` :L14, comp `HoverFx` :L16 |
| `components/IslamicBackground.tsx` `client` | 31 | ←1 →1 | _Fixed zellige pattern behind the whole page._ — comp `IslamicBackground` :L6 |
| `components/LimitsPanel.tsx` `client` | 261 | ←1 →5 | _Exact size and range are kept side by side, so switching between them loses nothing._ — type `LimitKey` :L22, type `FieldKey` :L23, type `Drafts` :L25, fn `toDrafts` :L30, fn `toNumber` :L46, fn `parse` :L48, fn `toLatinDigits` :L58, fn `same` :L61, hook `useLimits` :L68, type `Field` :L115, +2 more |
| `components/PassportTool.tsx` `client` | 378 | ←1 →16 | fn `formatBytes` :L31, fn `isFull` :L34, fn `warningsFor` :L36, type `Mode` :L47, comp `PassportTool` :L49, comp `SingleTool` :L122, fn `sizeRule` :L306, fn `sizeValue` :L308, fn `noSubscribe` :L311, hook `usePlatform` :L312, +2 more |
| `components/Signature.tsx` `client` | 43 | ←1 →1 | _Small corner badge: the signature as dots that scatter under the pointer._ — comp `Signature` :L8 |
