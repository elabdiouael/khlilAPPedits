# 05 - Infrastructure, DevOps & Config

> **Files:** `4` | **LOC:** `119` | **Scope:** Docker, CI/CD, manifests (package.json/pom/csproj), build configs, env templates.
> Legend: `←in →out` = imported-by / imports count · `:L42` = line · `HUB` = high-impact file (run `impact` before editing).

## Folder Layout

```mermaid
flowchart LR
    R05["Infra / Config"]
    R05_0["(root)<br/>3 files · 73 LOC"]
    R05 --> R05_0
    R05_1[".github/workflows<br/>1 files · 46 LOC"]
    R05 --> R05_1
```

## Files & Line-Indexed Signatures

| File | LOC | Deps | Purpose — Key Symbols |
| :--- | ---: | :---: | :--- |
| `.github/workflows/ai-context.yml` | 46 | ←0 →0 | _AI Context Map_ — job `refresh` :L18 |
| `.gitignore` | 6 | ←0 →0 | _(no symbols)_ |
| `package.json` | 30 | ←0 →0 | _khlilapp_ — script `dev` :L6, script `build` :L7, script `start` :L8, script `typecheck` :L9, script `test` :L10 |
| `tsconfig.json` | 37 | ←0 →0 | _(no symbols)_ |
