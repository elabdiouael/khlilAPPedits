# 06 - Utils, Helpers, Scripts & Tests

> **Files:** `10` | **LOC:** `1964` | **Scope:** Shared utilities, validators, automation scripts and unit/integration/E2E tests.
> **Depends on:** — | **Used by:** Frontend / UI (19)
> Legend: `←in →out` = imported-by / imports count · `:L42` = line · `HUB` = high-impact file (run `impact` before editing).

## Folder Layout

```mermaid
flowchart LR
    R06["Utils / Scripts / Tests"]
    R06_0["lib<br/>9 files · 1898 LOC"]
    R06 --> R06_0
    R06_1["test<br/>1 files · 66 LOC"]
    R06 --> R06_1
```

## Files & Line-Indexed Signatures

| File | LOC | Deps | Purpose — Key Symbols |
| :--- | ---: | :---: | :--- |
| `lib/batch.ts` | 121 | ←1 →2 | _A file and where it sits inside the chosen folder, with "/" between folders._ — type `Entry` :L6, type `Outcome` :L8, fn `isJunk` :L17, const `isImage` :L20, fn `fromInput` :L22, fn `fromDrop` :L29, fn `rootName` :L60, fn `withExtension` :L66, fn `unique` :L74, fn `processAll` :L84 |
| `lib/cardScene.ts` | 320 | ←1 →0 | _The upload card's living background: a passport-style guilloche rosette and a cloud of ink particles that bend away f..._ — fn `srgb` :L125, type `CardScene` :L130, fn `createCardScene` :L140 |
| `lib/i18n.tsx` `HUB←6 · client` | 262 | ←6 →0 | type `Lang` :L6, type `Dict` :L109, type `Ctx` :L214, comp `LangProvider` :L217, hook `useT` :L246, comp `LangSwitch` :L248 |
| `lib/image.ts` `HUB←3` | 456 | ←3 →1 | _Corners as fractions of the source: top-left, top-right, bottom-right, bottom-left._ — type `Point` :L3, type `Quad` :L5, const `FULL` :L7, type `Source` :L14, type `Quality` :L24, type `Result` :L26, fn `makeCanvas` :L41, type `Kind` :L52, fn `sniff` :L54, fn `jpegOrientation` :L63, +16 more |
| `lib/motion.ts` `HUB←3` | 27 | ←3 →0 | _Shared motion language: springy, short, and only transform and opacity._ — const `spring` :L4, const `soft` :L5, const `rise` :L7, const `stagger` :L12, const `swap` :L17, const `pop` :L23 |
| `lib/patternScene.ts` | 364 | ←1 →0 | _Page background: a living Moroccan zellige of eight-pointed stars (khatam), drawn in one fragment shader on a single..._ — fn `srgb` :L147, fn `createPatternScene` :L152 |
| `lib/rules.ts` `HUB←6` | 103 | ←6 →0 | _File types the result may have._ — const `FORMATS` :L2, type `Format` :L3, type `Limits` :L6, const `DEFAULT_LIMITS` :L17, const `BOUNDS` :L27, const `maxBytes` :L29, type `LimitError` :L31, type `LimitErrors` :L36, fn `checkLimits` :L39, const `isUsable` :L53, +6 more |
| `lib/save.ts` | 42 | ←1 →0 | _Saving the finished photo on a phone._ — type `Platform` :L10, fn `detectPlatform` :L12, fn `shareableFile` :L22, type `SaveOutcome` :L32, fn `shareImage` :L35 |
| `lib/signatureScene.ts` | 203 | ←1 →0 | _The "made by" signature, drawn as dots sampled from the text._ — fn `srgb` :L62, fn `sampleText` :L68, fn `createSignature` :L90 |
| `test/rules.test.ts` | 66 | ←0 →1 | _(no symbols)_ |
