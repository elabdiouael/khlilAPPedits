#!/usr/bin/env python3
"""
AI Context Engine v3.1 — project map + query CLI for AI coding agents
(Zero-dependency, Python 3.9+, works on Linux / macOS / Windows)

INSTALL (one time, from anywhere):
  python3 generate_ai_context.py install "/path/to/your/project"
  -> copies itself to <project>/scripts/, writes AGENTS.md / CLAUDE.md / GEMINI.md / Antigravity rules,
     Claude Code hooks, a versioned git pre-commit hook (.githooks/) and a GitHub Action, then builds the map.
  After that, every commit (you or any agent) and every push keeps .ai-context/ up to date automatically.

What it gives an agent:
- `.ai-context/00_MASTER_MAP.md`: stack, run/test commands, conventions, entrypoints,
  architecture graph, module index, feature slices, hotspots, routes, env vars, tree.
- `.ai-context/modules/*.md`: line-indexed signatures per layer (auto-chunked by token budget).
- `.ai-context/slices.md`: vertical "feature slices" (e.g. invoice -> controller+service+entity+UI).
- A query CLI so agents never need `ls -R` / repo-wide grep:
    brief "<task>"   ranked reading list (files + line numbers) for a task
    find <name>      symbol -> path:line
    outline <file>   purpose, symbols, imports, dependents of one file (read it without opening it)
    deps|usedby|impact <file>   dependency graph + blast radius before editing
    routes [filter]  all endpoints + which frontend files call them
    slice <word>     all files of one feature across layers
    todos            TODO/FIXME/HACK markers
    hotspots         recent commits + most-edited files (from git, not stored in the map)
    check            CI: exit 1 if the committed map is stale
    watch            regenerate on file changes (polling)
    install <path>   agent rules (AGENTS/CLAUDE/GEMINI/Antigravity/Cursor/Copilot) + CI + hooks + first map

Stacks: Next.js/React/Vue/Svelte/Angular/Astro, Node (Express/Nest/Fastify/Hono), Python
(FastAPI/Django/Flask/SQLAlchemy), Java/Kotlin (Spring Boot/JPA), C#/.NET (ASP.NET Core/EF Core/
Minimal APIs/Blazor), Go (gin/echo/chi/GORM), Rust (axum/actix), PHP (Laravel/Symfony/plain PHP),
Ruby (Rails), SQL, Prisma, Drizzle, TypeORM, Mongoose, GraphQL, CSS, Docker, CI.

Safety: never reads real .env files, keys or credentials; only variable NAMES are ever reported.
Output is deterministic (no timestamps) -> no noisy git diffs. Parsing is cached incrementally.
"""

from __future__ import annotations

import argparse
import ast
import bisect
import fnmatch
import hashlib
import json
import math
import os
import posixpath
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any

VERSION = "3.1.0"
CACHE_VERSION = 7
FENCE = "`" * 3
SCRIPT_REL = "scripts/generate_ai_context.py"
CONFIG_FILE = ".ai-context.json"
CMD = f"python3 {SCRIPT_REL}"

# ==============================================================================
# CONFIGURATION & CONSTANTS
# ==============================================================================

IGNORED_DIRS = {
    ".git", ".ai-context", ".agent", ".claude", ".cursor", ".windsurf", ".idea", ".vscode",
    "node_modules", ".next", ".nuxt", ".svelte-kit", ".vercel", ".turbo", ".cache", ".parcel-cache",
    ".output", ".expo", ".dart_tool", ".angular", "dist", "build", "out", "target", "bin", "obj",
    "venv", ".venv", "env", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox",
    ".gradle", "coverage", ".nyc_output", "vendor", "Pods", "__snapshots__", "logs", "tmp",
    "storybook-static", ".terraform", "TestResults", "packages",
}

IGNORED_PATH_GLOBS = [
    "*wwwroot/lib/*", "*/static/vendor/*", "*.Designer.cs", "*.g.cs", "*.g.i.cs",
    "*ModelSnapshot.cs", "*.generated.*", "*_pb2.py", "*.pb.go", "*/migrations/*.Designer.cs",
    "next-env.d.ts", "*.min.*",
]

IGNORED_FILES = {
    ".DS_Store", "Thumbs.db", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb",
    "bun.lock", "composer.lock", "poetry.lock", "Cargo.lock", "Gemfile.lock", "uv.lock", "go.sum",
    "packages.lock.json", "npm-shrinkwrap.json", "pdm.lock", "Pipfile.lock", "mix.lock", "pubspec.lock",
}

IGNORED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico", ".svg", ".bmp", ".tiff", ".psd",
    ".mp4", ".mp3", ".wav", ".ogg", ".mov", ".avi", ".mkv", ".webm", ".flac", ".m4a",
    ".pdf", ".zip", ".tar", ".gz", ".tgz", ".rar", ".7z", ".dmg", ".pkg", ".iso", ".msi",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".exe", ".dll", ".so", ".dylib", ".class", ".jar", ".war", ".ear", ".nupkg", ".pdb", ".wasm",
    ".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".mdf", ".ldf", ".bak", ".map", ".log",
    ".glb", ".gltf", ".fbx", ".obj", ".stl", ".blend", ".hdr", ".exr", ".ktx2", ".usdz",
    ".xlsx", ".xls", ".docx", ".doc", ".pptx", ".csv", ".tsv", ".parquet", ".pkl", ".pt",
    ".onnx", ".h5", ".bin", ".snap", ".lock", ".po", ".pot", ".mo", ".jmx", ".pbxproj",
}

ENV_TEMPLATE_NAMES = {".env.example", ".env.sample", ".env.template", ".env.dist", "env.example", ".env.defaults"}

SECRET_NAME_GLOBS = [
    "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.ppk", "*.crt", "*.cer", "id_rsa*",
    "id_ed25519*", "id_ecdsa*", "credentials.json", "*credentials*.json", "*service-account*.json",
    "*serviceaccount*.json", "secrets.*", "*.secret", "*.secrets", ".npmrc", ".pypirc", ".netrc",
    ".htpasswd", "*.tfvars", "*.tfstate", "*.tfstate.*", "kubeconfig*", "*.kdbx",
]

MAX_FILE_SIZE_BYTES = 600_000
DEFAULT_MAX_TOKENS = 5500

MODULES: dict[str, dict[str, str]] = {
    "01_frontend_ui": {"title": "01 - Frontend & UI Layer", "short": "Frontend / UI",
        "description": "Pages, UI components, layouts, views, 3D scenes, templates and stylesheets."},
    "02_api_controllers": {"title": "02 - API, Routes & Controllers", "short": "API / Controllers",
        "description": "REST/GraphQL controllers, API routes, routers, WebSockets and app entrypoints."},
    "03_services_logic": {"title": "03 - Business Logic, Services & State", "short": "Services / Logic",
        "description": "Domain services, hooks/contexts, state stores, auth/security, middleware, jobs."},
    "04_data_models_db": {"title": "04 - Data Models, Entities & Database", "short": "Data / Models / DB",
        "description": "ORM entities, schemas, migrations, DTOs, repositories, DbContexts and types."},
    "05_infra_config": {"title": "05 - Infrastructure, DevOps & Config", "short": "Infra / Config",
        "description": "Docker, CI/CD, manifests (package.json/pom/csproj), build configs, env templates."},
    "06_utils_scripts_tests": {"title": "06 - Utils, Helpers, Scripts & Tests", "short": "Utils / Scripts / Tests",
        "description": "Shared utilities, validators, automation scripts and unit/integration/E2E tests."},
    "07_docs_and_other": {"title": "07 - Documentation & Miscellaneous", "short": "Docs / Misc",
        "description": "READMEs, architecture notes, markdown docs and uncategorized files."},
}

KIND_ABBR = {"function": "fn", "method": "m", "component": "comp", "interface": "iface"}
TYPE_KINDS = {"class", "interface", "iface", "record", "struct", "enum", "trait", "type", "model", "object"}
IDENT_FAMILY = {"java": "jvm", "kotlin": "jvm", "csharp": "dotnet", "go": "go", "rust": "rust",
                "php": "php", "ruby": "ruby", "swift": "swift", "dart": "dart", "scala": "jvm"}

FRONTEND_EXTS = {".jsx", ".tsx", ".vue", ".svelte", ".astro", ".html", ".htm", ".css", ".scss",
                 ".sass", ".less", ".cshtml", ".razor", ".twig", ".hbs", ".ejs", ".pug"}
WEBISH_EXTS = FRONTEND_EXTS | {".js", ".ts", ".mjs", ".cjs", ".mts", ".cts"}
CODE_EXTS = WEBISH_EXTS | {".py", ".java", ".kt", ".kts", ".cs", ".go", ".rs", ".php", ".rb", ".scala",
                           ".swift", ".dart", ".ex", ".exs", ".c", ".cc", ".cpp", ".h", ".hpp", ".lua"}
JS_EXT_PRIORITY = {".ts": 0, ".tsx": 1, ".js": 2, ".jsx": 3, ".mts": 4, ".mjs": 5, ".cjs": 6,
                   ".vue": 7, ".svelte": 8, ".astro": 9, ".py": 0, ".json": 12}

# ==============================================================================
# SMALL HELPERS
# ==============================================================================


class LineIndex:
    """O(log n) offset -> 1-based line number."""

    def __init__(self, text: str) -> None:
        self.nl = [m.start() for m in re.finditer("\n", text)]

    def __call__(self, offset: int) -> int:
        return bisect.bisect_left(self.nl, offset) + 1


_C_TOKENS = re.compile(
    r"""//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`"""
)
_HASH_TOKENS = re.compile(r"""#[^\n]*|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'""")


def _blank(s: str) -> str:
    return re.sub(r"[^\n]", " ", s)


def strip_c_comments(src: str) -> str:
    """Blank out // and /* */ comments, keep strings, keep exact offsets/line numbers."""
    return _C_TOKENS.sub(lambda m: _blank(m.group(0)) if m.group(0)[0] == "/" else m.group(0), src)


def strip_hash_comments(src: str) -> str:
    return _HASH_TOKENS.sub(lambda m: _blank(m.group(0)) if m.group(0)[0] == "#" else m.group(0), src)


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def clean_doc(raw: str) -> str:
    """Turn a comment/docstring into a one-line purpose (<=120 chars)."""
    out: list[str] = []
    for ln in raw.splitlines():
        ln = ln.strip().lstrip("/*#!-").strip()
        ln = re.sub(r"</?\w+[^>]*>", "", ln).strip()
        if ln.startswith("@") or ln.startswith(":param") or ln.lower().startswith(("args:", "returns:", "params:")):
            break
        if not ln:
            if out:
                break
            continue
        out.append(ln)
    text = " ".join(out).strip()
    if not text or re.search(r"copyright|licen[cs]e|eslint|prettier|@ts-|auto-?generated|<auto|spdx", text, re.I):
        return ""
    m = re.match(r"(.{15,}?[.!?])(\s|$)", text)
    if m:
        text = m.group(1)
    if len(text) > 120:
        text = text[:117].rstrip() + "..."
    return text.replace("|", "/")


_TOP_COMMENT = re.compile(
    r"\s*(?:#![^\n]*\n)?\s*(?:(['\"])use (?:client|server|strict)\1;?\s*)?"
    r"(/\*[\s\S]*?\*/|(?:[ \t]*//[^\n]*\n)+)"
)
_DOC_BEFORE_DECL = re.compile(
    r"(/\*\*[\s\S]*?\*/|(?:[ \t]*///[^\n]*\n)+)\s*(?:@[\w.]+(?:\([^)]*\))?\s*|\[[^\]\n]+\]\s*|#\[[^\]\n]+\]\s*)*"
    r"(?:(?:export|public|internal|pub|abstract|final|sealed|static|partial|default|async|open|data)\s+)*"
    r"(?:class|interface|function|record|struct|enum|object|fun|fn|type|const|func|trait)\b"
)


def purpose_c_like(src: str) -> str:
    head = src[:6000]
    m = _TOP_COMMENT.match(head)
    if m:
        t = clean_doc(m.group(2))
        if t:
            return t
    m = _DOC_BEFORE_DECL.search(head)
    if m:
        return clean_doc(m.group(1))
    return ""


_CAMEL1 = re.compile(r"([a-z0-9])([A-Z])")
_CAMEL2 = re.compile(r"([A-Z]+)([A-Z][a-z])")


def split_words(text: str) -> list[str]:
    text = strip_accents(text)
    text = _CAMEL2.sub(r"\1 \2", _CAMEL1.sub(r"\1 \2", text))
    return [w for w in re.split(r"[^A-Za-z0-9]+", text.lower()) if w]


def singular(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith(("sses", "xes", "ches", "shes")):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def word_set(text: str) -> set[str]:
    return {singular(w) for w in split_words(text) if len(w) > 1}


def glob_match(rel: str, pattern: str) -> bool:
    pattern = pattern.strip().lstrip("/")
    if pattern.endswith("/"):
        pattern += "*"
    name = rel.rsplit("/", 1)[-1]
    return fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(rel, f"*/{pattern}")


def load_jsonc(text: str) -> Any:
    text = strip_c_comments(text)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    return json.loads(text)


def est_tokens(text: str) -> int:
    return max(1, int(len(text) / 3.7))


def write_if_changed(path: Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            if path.read_text(encoding="utf-8") == content:
                return False
        except (OSError, UnicodeDecodeError):
            pass
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    return True


def run_git(root: Path, args: list[str], timeout: int = 15) -> str | None:
    try:
        res = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=timeout, check=False)
        if res.returncode != 0:
            return None
        return res.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return None


def md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def sanitize_mermaid(text: str) -> str:
    return re.sub(r'["`\[\]{}<>;#|]', "", text).strip() or "Node"


def sanitize_er(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name.strip().strip('"`'))
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"T_{cleaned}"
    return cleaned.upper()


def norm_route(p: str) -> str:
    p = p.split("?")[0].split("#")[0]
    p = re.sub(r"\$\{[^}]*\}", "{}", p)
    p = re.sub(r"\{[^}/]*\}|\[[^\]/]*\]|:[A-Za-z_]\w*|<[^>/]*>", "{}", p)
    p = re.sub(r"/+", "/", p).rstrip("/").lower()
    return p or "/"


# ==============================================================================
# PROJECT CONFIG (.ai-context.json, optional)
# ==============================================================================

DEFAULT_CONFIG: dict[str, Any] = {
    "ignore": [],            # extra globs to skip, e.g. ["legacy/**", "*.generated.ts"]
    "modules": {},           # glob -> module key override, e.g. {"src/domain/**": "03_services_logic"}
    "protected": [],         # globs agents must not edit without asking, e.g. ["db/migrations/**"]
    "max_tokens_per_module": DEFAULT_MAX_TOKENS,
    "tree_max_lines": 220,
    "notes": [],             # short project rules shown in the master map
}


def load_config(root: Path) -> dict[str, Any]:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    path = root / CONFIG_FILE
    if path.exists():
        try:
            user = load_jsonc(path.read_text(encoding="utf-8"))
            if isinstance(user, dict):
                cfg.update(user)
        except (OSError, ValueError) as exc:
            print(f"[WARN] {CONFIG_FILE} ignored: {exc}", file=sys.stderr)
    return cfg


# ==============================================================================
# FILE DISCOVERY (git ls-files first, full .gitignore emulation as fallback)
# ==============================================================================


class GitIgnore:
    """Fallback .gitignore matcher: nested files, negation, anchoring, dir-only, **."""

    def __init__(self) -> None:
        self.rules: list[tuple[str, re.Pattern[str], bool, bool]] = []  # (base, regex, negate, dir_only)

    @staticmethod
    def _to_regex(pat: str) -> str:
        i, out = 0, []
        while i < len(pat):
            c = pat[i]
            if pat.startswith("**/", i):
                out.append("(?:.*/)?")
                i += 3
                continue
            if pat.startswith("/**", i):
                out.append("/.*")
                i += 3
                continue
            if pat.startswith("**", i):
                out.append(".*")
                i += 2
                continue
            if c == "*":
                out.append("[^/]*")
            elif c == "?":
                out.append("[^/]")
            elif c == "[":
                j = pat.find("]", i)
                if j == -1:
                    out.append(re.escape(c))
                else:
                    out.append(pat[i:j + 1])
                    i = j
            else:
                out.append(re.escape(c))
            i += 1
        return "".join(out)

    def add_file(self, base: str, path: Path) -> None:
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            return
        for raw in lines:
            line = raw.rstrip()
            if not line or line.startswith("#"):
                continue
            negate = line.startswith("!")
            if negate:
                line = line[1:]
            dir_only = line.endswith("/")
            line = line.rstrip("/")
            if not line:
                continue
            anchored = "/" in line
            line = line.lstrip("/")
            body = self._to_regex(line)
            rx = f"^{body}$" if anchored else f"^(?:.*/)?{body}$"
            try:
                self.rules.append((base, re.compile(rx), negate, dir_only))
            except re.error:
                continue

    def ignored(self, rel: str, is_dir: bool) -> bool:
        result = False
        for base, rx, negate, dir_only in self.rules:
            if dir_only and not is_dir:
                continue
            if base:
                if not rel.startswith(base + "/"):
                    continue
                sub = rel[len(base) + 1:]
            else:
                sub = rel
            if rx.match(sub):
                result = not negate
        return result


def _walk_files(root: Path) -> list[str]:
    gi = GitIgnore()
    out: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        if ".gitignore" in filenames:
            gi.add_file(rel_dir, Path(dirpath) / ".gitignore")
        kept = []
        for d in sorted(dirnames):
            child = f"{rel_dir}/{d}" if rel_dir else d
            if d in IGNORED_DIRS or (d.startswith(".git") and d != ".github") or gi.ignored(child, True):
                continue
            if os.path.islink(os.path.join(dirpath, d)):
                continue
            kept.append(d)
        dirnames[:] = kept
        for f in sorted(filenames):
            rel = f"{rel_dir}/{f}" if rel_dir else f
            if not gi.ignored(rel, False):
                out.append(rel)
    return out


def discover_files(root: Path, cfg: dict[str, Any], tracked_only: bool = False) -> list[str]:
    git_args = ["ls-files", "-z", "--cached"] if tracked_only else ["ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    listed = run_git(root, git_args, timeout=60)
    if listed is not None and listed.strip("\0"):
        rels = sorted({p for p in listed.split("\0") if p})
    else:
        rels = _walk_files(root)
    extra_ignore = list(cfg.get("ignore") or [])
    kept: list[str] = []
    for rel in rels:
        parts = rel.split("/")
        if any(p in IGNORED_DIRS or p.startswith(".git") and p != ".github" and p != ".gitignore" for p in parts[:-1]):
            continue
        if rel == SCRIPT_REL or skip_by_name(rel, extra_ignore):
            continue
        full = root / rel
        if os.path.islink(full) or not full.is_file():
            continue
        kept.append(rel)
    return sorted(kept)


def is_secret_file(name: str) -> bool:
    low = name.lower()
    if low in ENV_TEMPLATE_NAMES:
        return False
    if low == ".env" or low.startswith(".env.") or low.endswith(".env"):
        return True
    return any(fnmatch.fnmatch(low, g) for g in SECRET_NAME_GLOBS)


def skip_by_name(rel: str, extra_ignore: list[str]) -> bool:
    name = rel.rsplit("/", 1)[-1]
    low = name.lower()
    if name in IGNORED_FILES or is_secret_file(name):
        return True
    if any(low.endswith(ext) for ext in IGNORED_EXTENSIONS):
        return True
    if any(glob_match(rel, g) for g in IGNORED_PATH_GLOBS):
        return True
    if any(glob_match(rel, g) for g in extra_ignore):
        return True
    return False


# ==============================================================================
# INCREMENTAL CACHE
# ==============================================================================


def cache_key() -> str:
    """Cache is invalidated whenever this script changes."""
    try:
        digest = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:12]
    except OSError:
        digest = "nohash"
    return f"{CACHE_VERSION}-{digest}"


class Cache:
    def __init__(self, out_dir: Path, enabled: bool = True) -> None:
        self.dir = out_dir / ".cache"
        self.path = self.dir / "analysis.json"
        self.enabled = enabled
        self.old: dict[str, Any] = {}
        self.new: dict[str, Any] = {}
        self.hits = 0
        if enabled and self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if data.get("v") == cache_key():
                    self.old = data.get("files", {})
            except (OSError, ValueError):
                self.old = {}

    def get(self, rel: str, sig: list[int]) -> dict[str, Any] | None:
        ent = self.old.get(rel)
        if ent and ent.get("s") == sig:
            self.new[rel] = ent
            self.hits += 1
            return ent["d"]
        return None

    def put(self, rel: str, sig: list[int], data: dict[str, Any]) -> None:
        self.new[rel] = {"s": sig, "d": data}

    def save(self) -> None:
        if not self.enabled:
            return
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            write_if_changed(self.dir / ".gitignore", "*\n")
            with open(self.path, "w", encoding="utf-8") as fh:
                json.dump({"v": cache_key(), "files": self.new}, fh, separators=(",", ":"))
        except OSError:
            pass


# ==============================================================================
# ANALYSIS RECORD HELPERS
# ==============================================================================


def new_info(lang: str) -> dict[str, Any]:
    return {"lang": lang, "purpose": "", "tags": [], "symbols": [], "endpoints": [], "calls": [],
            "imports": [], "types": [], "idents": [], "entities": {}, "relations": [], "todos": [],
            "ns": "", "env": [], "extra": {}}


def add_sym(info: dict[str, Any], kind: str, name: str, line: int, parent: str = "") -> None:
    s: dict[str, Any] = {"k": KIND_ABBR.get(kind, kind), "n": name, "l": line}
    if parent:
        s["p"] = parent
    info["symbols"].append(s)


def add_ep(info: dict[str, Any], method: str, path: str, line: int, handler: str = "") -> None:
    path = path or "/"
    if not path.startswith("/") and method not in {"QUERY", "MUTATION", "SUBSCRIPTION", "MOUNT"}:
        path = "/" + path
    path = re.sub(r"/{2,}", "/", path)
    info["endpoints"].append({"m": method, "p": path, "l": line, "h": handler})


def owner_at(spans: list[tuple[int, str]], offset: int) -> str:
    """Name of the last declaration starting before offset."""
    name = ""
    for start, nm in spans:
        if start <= offset:
            name = nm
        else:
            break
    return name


_TODO_RE = re.compile(r"(?://|#|/\*|\*|<!--|--)\s*(TODO|FIXME|HACK|XXX|BUG)\b[:(\s-]*([^\n]{0,90})")
_IDENT_RE = re.compile(r"\b[A-Z][A-Za-z0-9_]{2,}\b")
_ENV_RE = re.compile(
    r"process\.env\.([A-Z][A-Z0-9_]+)|process\.env\[['\"]([A-Z][A-Z0-9_]+)['\"]\]"
    r"|import\.meta\.env\.([A-Z][A-Z0-9_]+)|os\.(?:environ\.get|getenv|environ)\s*[\[(]\s*['\"]([A-Z][A-Z0-9_]+)['\"]"
    r"|getenv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]|Environment\.GetEnvironmentVariable\(\s*\"([A-Z][A-Z0-9_]+)\""
    r"|System\.getenv\(\s*\"([A-Z][A-Z0-9_]+)\"|\benv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]|ENV\[['\"]([A-Z][A-Z0-9_]+)['\"]\]"
)


def finalize_info(info: dict[str, Any], raw: str, code: str | None = None) -> dict[str, Any]:
    li = None
    todos = []
    for m in _TODO_RE.finditer(raw):
        if li is None:
            li = LineIndex(raw)
        todos.append([li(m.start()), f"{m.group(1)}: {m.group(2).strip().rstrip('*/->').strip()}"])
        if len(todos) >= 12:
            break
    info["todos"] = todos
    env = set()
    for m in _ENV_RE.finditer(raw):
        env.add(next(g for g in m.groups() if g))
    info["env"] = sorted(env)[:40]
    if re.search(r"@generated|auto-generated|autogenerated|do not edit", raw[:600], re.I):
        info["tags"].append("generated")
    seen = set()
    syms = []
    for s in sorted(info["symbols"], key=lambda x: (x["l"], x["n"])):
        key = (s["k"], s["n"], s["l"])
        if key not in seen:
            seen.add(key)
            syms.append(s)
    info["symbols"] = syms[:90]
    info["types"] = sorted({s["n"] for s in syms if s["k"] in TYPE_KINDS})
    if code is not None and info["lang"] in IDENT_FAMILY:
        info["idents"] = sorted(set(_IDENT_RE.findall(code)) - set(info["types"]))[:600]
    eps, seen_ep = [], set()
    for e in info["endpoints"]:
        k = (e["m"], e["p"], e["l"])
        if k not in seen_ep:
            seen_ep.add(k)
            eps.append(e)
    info["endpoints"] = eps[:80]
    info["calls"] = info["calls"][:50]
    info["imports"] = list(dict.fromkeys(info["imports"]))[:200]
    info["tags"] = sorted(set(info["tags"]))
    return info


# ==============================================================================
# PARSERS
# ==============================================================================

# ---------------------------------------------------------------- Python


_PY_ENTITY_BASES = {"Base", "DeclarativeBase", "Model", "db.Model", "models.Model", "SQLModel"}
_PY_REL_FUNCS = {"ForeignKey": "many-to-one", "OneToOneField": "one-to-one", "ManyToManyField": "many-to-many",
                 "relationship": "rel", "ForeignKeyField": "many-to-one"}


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Name):
            return f.id
        if isinstance(f, ast.Attribute):
            return f.attr
    return ""


def parse_python(src: str, rel: str) -> dict[str, Any]:
    info = new_info("python")
    li = LineIndex(src)
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        for m in re.finditer(r"^(\s*)class\s+(\w+)", src, re.M):
            add_sym(info, "class", m.group(2), li(m.start()))
        for m in re.finditer(r"^(\s*)(?:async\s+)?def\s+(\w+)", src, re.M):
            add_sym(info, "method" if m.group(1) else "function", m.group(2), li(m.start()))
        return finalize_info(info, src)

    info["purpose"] = clean_doc(ast.get_docstring(tree) or "")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            info["imports"].extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = "." * (node.level or 0) + (node.module or "")
            if base:
                info["imports"].append(base)
            for a in node.names:
                if a.name != "*":
                    info["imports"].append(base + ("." if node.module else "") + a.name)

    prefix = ""
    pm = re.search(r"""(?:APIRouter|Blueprint)\([^)]*?(?:url_)?prefix\s*=\s*['"]([^'"]+)['"]""", src)
    if pm:
        prefix = pm.group(1).rstrip("/")
    app_m = re.search(r"^(\w+)\s*=\s*(FastAPI|Flask)\(", src, re.M)
    if app_m:
        info["tags"].append("entrypoint")
        info["extra"]["app_var"] = [app_m.group(1), app_m.group(2)]
    if re.search(r"""^if\s+__name__\s*==\s*['"]__main__['"]""", src, re.M):
        info["tags"].append("entrypoint")

    def scan_routes(fn: ast.AST, parent: str = "") -> None:
        for dec in getattr(fn, "decorator_list", []):
            s = ast.unparse(dec) if hasattr(ast, "unparse") else ""
            m = re.search(r"""\.(get|post|put|patch|delete|route|api_route|websocket)\(\s*['"]([^'"]*)['"]""", s, re.I)
            if not m:
                continue
            verb = m.group(1).upper()
            if verb in {"ROUTE", "API_ROUTE"}:
                mm = re.search(r"methods\s*=\s*\[([^\]]*)\]", s)
                verb = ",".join(re.findall(r"['\"](\w+)['\"]", mm.group(1))).upper() if mm else "GET"
            if verb == "WEBSOCKET":
                verb = "WS"
            name = f"{parent}.{fn.name}" if parent else fn.name  # type: ignore[attr-defined]
            add_ep(info, verb, f"{prefix}{m.group(2)}", fn.lineno, f"{name}()")  # type: ignore[attr-defined]

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            add_sym(info, "class", node.name, node.lineno)
            for n in node.body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not n.name.startswith("__"):
                        add_sym(info, "method", n.name, n.lineno, node.name)
                    scan_routes(n, node.name)
            bases = [ast.unparse(b) for b in node.bases] if hasattr(ast, "unparse") else []
            is_table_sqlmodel = "SQLModel" in bases and any(
                k.arg == "table" and getattr(k.value, "value", None) is True for k in node.keywords)
            is_entity = is_table_sqlmodel or any(
                (b in _PY_ENTITY_BASES and b != "SQLModel")
                or (b.endswith("Base") and b not in {"BaseModel", "BaseSettings"})
                or (b.endswith("Model") and "BaseModel" not in b and "Schema" not in b and b != "SQLModel")
                for b in bases)
            if is_entity:
                fields: list[list[str]] = []
                for stmt in node.body:
                    tname, ftype, value = "", "", None
                    if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                        tname, value = stmt.target.id, stmt.value
                        ftype = ast.unparse(stmt.annotation) if hasattr(ast, "unparse") else ""
                    elif isinstance(stmt, ast.Assign) and stmt.targets and isinstance(stmt.targets[0], ast.Name):
                        tname, value = stmt.targets[0].id, stmt.value
                    if not tname or tname.startswith("__") or tname in {"Meta", "objects"}:
                        continue
                    if value is not None:
                        ftype = _call_name(value) or ftype
                        if ftype in {"Column", "mapped_column"} and getattr(value, "args", None):
                            a0 = value.args[0]
                            ftype = a0.id if isinstance(a0, ast.Name) else (_call_name(a0) or ftype)
                        for sub in ast.walk(value):
                            cn = _call_name(sub)
                            if cn in _PY_REL_FUNCS:
                                target = ""
                                args = getattr(sub, "args", [])
                                if args:
                                    a0 = args[0]
                                    if isinstance(a0, ast.Name):
                                        target = a0.id
                                    elif isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                                        v = a0.value
                                        if "." in v:
                                            a, b = v.split(".", 1)
                                            target = a if (cn == "ForeignKey" and b.lower() in {"id", "pk", "uuid"}) else b
                                        else:
                                            target = v
                                    elif isinstance(a0, ast.Attribute):
                                        target = a0.attr
                                elif isinstance(stmt, ast.AnnAssign):
                                    ids = [x for x in re.findall(r"\b([A-Z]\w+)\b", ftype)
                                           if x not in {"Mapped", "List", "Optional", "Set", "Dict", "Union"}]
                                    target = ids[0] if ids else ""
                                if target and target != "self":
                                    info["relations"].append([node.name, target, _PY_REL_FUNCS[cn]])
                    fields.append([re.sub(r"[^\w]", "", ftype)[:20] or "field", tname])
                info["entities"][node.name] = fields[:12]
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add_sym(info, "function", node.name, node.lineno)
            scan_routes(node)

    if rel.endswith("urls.py"):
        for m in re.finditer(r"""(?:re_)?path\(\s*r?['"]([^'"]*)['"]\s*,\s*([\w.]+)""", src):
            add_ep(info, "ROUTE", m.group(1), li(m.start()), m.group(2))
    return finalize_info(info, src)


# ---------------------------------------------------------------- JavaScript / TypeScript

JS_CLIENT_OBJS = {"axios", "http", "https", "api", "apiClient", "client", "request", "ky", "got", "superagent",
                  "$http", "httpClient", "instance", "fetcher", "$fetch", "ofetch", "$axios", "useFetch"}
_JS_NON_METHOD = {"if", "for", "while", "switch", "catch", "return", "function", "constructor", "super", "else", "do", "with"}


def mask_to_script(src: str, ext: str) -> str:
    keep = [(m.start(1), m.end(1)) for m in re.finditer(r"<script\b[^>]*>([\s\S]*?)</script>", src, re.I)]
    if ext == ".astro":
        m = re.match(r"\s*---\r?\n([\s\S]*?)\r?\n---", src)
        if m:
            keep.append((m.start(1), m.end(1)))
    out = list(_blank(src))
    for a, b in keep:
        out[a:b] = src[a:b]
    return "".join(out)


def _app_router_url(dir_part: str) -> str:
    segs = [s for s in dir_part.split("/") if s and not (s.startswith("(") and s.endswith(")")) and not s.startswith("@")]
    return "/" + "/".join(segs)


def parse_js(src: str, rel: str, ext: str) -> dict[str, Any]:
    lang = "ts" if ext in {".ts", ".tsx", ".mts", ".cts"} else ("js" if ext in {".js", ".jsx", ".mjs", ".cjs"} else ext[1:])
    info = new_info(lang)
    raw = src
    if ext in {".vue", ".svelte", ".astro"}:
        src = mask_to_script(src, ext)
    code = strip_c_comments(src)
    li = LineIndex(code)
    info["purpose"] = purpose_c_like(src)
    head = code[:400]
    if re.search(r"^\s*['\"]use client['\"]", head, re.M):
        info["tags"].append("client")
    if re.search(r"^\s*['\"]use server['\"]", head, re.M):
        info["tags"].append("server-actions")
    is_ui_ext = ext in {".tsx", ".jsx", ".vue", ".svelte", ".astro"}

    # imports
    for rx in (r"""\bfrom\s+['"]([^'"\n]+)['"]""", r"""\bimport\s+['"]([^'"\n]+)['"]""",
               r"""\bimport\(\s*['"]([^'"\n]+)['"]\s*\)""", r"""\brequire\(\s*['"]([^'"\n]+)['"]\s*\)"""):
        info["imports"].extend(m.group(1) for m in re.finditer(rx, code))

    # Next.js App Router / Pages Router
    low_rel = rel.replace("\\", "/")
    m = re.search(r"(?:^|/)app/((?:[^/]+/)*)(route|page|layout|middleware)\.(?:t|j)sx?$", low_rel)
    pages_m = re.search(r"(?:^|/)pages/(.+)\.(?:tsx|jsx|ts|js|vue|astro|svelte)$", low_rel)
    if m:
        url = _app_router_url(m.group(1))
        if m.group(2) == "route":
            for hm in re.finditer(r"export\s+(?:async\s+)?(?:function\s+|const\s+)(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", code):
                add_ep(info, hm.group(1), url, li(hm.start()), hm.group(1))
        elif m.group(2) == "page":
            add_ep(info, "PAGE", url, 1)
        elif m.group(2) == "layout":
            info["tags"].append("layout")
    elif pages_m and "/components/" not in low_rel:
        segs = pages_m.group(1).split("/")
        if not any(s.startswith("_") for s in segs):
            if segs[-1] == "index":
                segs = segs[:-1]
            url = "/" + "/".join(segs)
            if segs and segs[0] == "api":
                add_ep(info, "ANY", url, 1, "handler")
            else:
                add_ep(info, "PAGE", url, 1)
    if re.search(r"(?:^|/)middleware\.(?:t|j)s$", low_rel):
        info["tags"].append("middleware")

    # Express / Fastify / Hono / Koa routes vs. outgoing HTTP calls
    for em in re.finditer(r"""\b([A-Za-z_$][\w$]*)\s*\.\s*(get|post|put|patch|delete|all|options|head)\s*\(\s*(['"`])(/[^'"`\n]*)\3""", code):
        obj, verb, path = em.group(1), em.group(2).upper(), em.group(4)
        if obj in JS_CLIENT_OBJS:
            info["calls"].append({"m": verb, "p": path, "l": li(em.start())})
        else:
            add_ep(info, verb, path, li(em.start()))
    for fm in re.finditer(r"""\b(?:fetch|\$fetch|useFetch|ofetch)\(\s*(['"`])(/[^'"`\n]*)\1(?:\s*,\s*\{[^}]*?method:\s*['"](\w+)['"])?""", code):
        info["calls"].append({"m": (fm.group(3) or "GET").upper(), "p": fm.group(2), "l": li(fm.start())})
    for um in re.finditer(r"""\.use\(\s*(['"`])(/[^'"`\n]*)\1\s*,\s*([\w$.]+)""", code):
        add_ep(info, "MOUNT", um.group(2), li(um.start()), um.group(3))

    # NestJS
    cm = re.search(r"""@Controller\(\s*(?:(['"`])([^'"`]*)\1)?""", code)
    if cm:
        info["tags"].append("controller")
        nprefix = "/" + (cm.group(2) or "").strip("/")
        for dm in re.finditer(r"""@(Get|Post|Put|Patch|Delete|All)\(\s*(?:(['"`])([^'"`]*)\2)?\s*\)\s*(?:@\w+\([^)]*\)\s*)*(?:public\s+|private\s+|async\s+)*(\w+)\s*\(""", code):
            sub = (dm.group(3) or "").strip("/")
            add_ep(info, dm.group(1).upper(), nprefix.rstrip("/") + ("/" + sub if sub else ""), li(dm.start()), dm.group(4) + "()")
    if re.search(r"@Injectable\(", code):
        info["tags"].append("injectable")
    if re.search(r"@Component\(\s*\{", code):
        info["tags"].append("ng-component")
    if re.search(r"@NgModule\(", code):
        info["tags"].append("ng-module")

    # SPA routers (React Router / Angular / Vue Router)
    for rm in re.finditer(r"""<Route\s[^>]*?path=["'{`]+([^"'}`]+)""", code):
        add_ep(info, "PAGE", rm.group(1), li(rm.start()))
    for rm in re.finditer(r"""\bpath:\s*['"]([^'"]*)['"]\s*,\s*(?:element|component|Component|lazy|loadComponent|loadChildren|redirectTo|children)\b""", code):
        add_ep(info, "PAGE", rm.group(1) or "/", li(rm.start()))

    # Symbols (exports first, then top-level locals)
    pats = [
        (r"^export\s+default\s+(?:async\s+)?function\s*\*?\s*(\w*)", "function"),
        (r"^export\s+(?:async\s+)?function\s*\*?\s+(\w+)", "function"),
        (r"^export\s+(?:default\s+)?(?:abstract\s+)?class\s+(\w+)", "class"),
        (r"^export\s+(?:const|let|var)\s+(\w+)", "const"),
        (r"^export\s+(?:declare\s+)?interface\s+(\w+)", "interface"),
        (r"^export\s+(?:declare\s+)?type\s+(\w+)\s*[=<]", "type"),
        (r"^export\s+(?:declare\s+)?(?:const\s+)?enum\s+(\w+)", "enum"),
        (r"^(?:async\s+)?function\s*\*?\s+(\w+)", "function"),
        (r"^(?:const|let)\s+(\w+)\s*(?::[^=\n]+)?=\s*(?:async\s+)?(?:\([^)]*\)|[\w$]+)\s*(?::[^=\n]+)?=>", "function"),
        (r"^(?:const|let)\s+([A-Z]\w*)\s*(?::[^=\n]+)?=\s*(?:React\.)?(?:memo|forwardRef|styled)\b", "function"),
        (r"^(?:abstract\s+)?class\s+(\w+)", "class"),
        (r"^interface\s+(\w+)", "interface"),
        (r"^type\s+(\w+)\s*[=<]", "type"),
    ]
    seen: set[str] = set()
    class_spans: list[tuple[int, str]] = []
    for pat, kind in pats:
        for sm in re.finditer(pat, code, re.M):
            name = sm.group(1) or "default"
            if name in seen or name in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
                continue
            seen.add(name)
            k = kind
            if kind in {"function", "const"} and re.match(r"use[A-Z0-9]", name):
                k = "hook"
            elif kind in {"function", "const"} and is_ui_ext and name[:1].isupper():
                k = "component"
            add_sym(info, k, name, li(sm.start()))
            if kind == "class":
                class_spans.append((sm.start(), name))
    if ext in {".vue", ".svelte"} and not any(s["k"] == "comp" for s in info["symbols"]):
        add_sym(info, "component", Path(rel).stem, 1)
    class_spans.sort()
    if class_spans:
        for mm in re.finditer(r"^[ \t]{2,}(?:(?:public|private|protected|static|async|readonly|override|get|set)\s+)*(\w+)\s*(?:<[^>\n]*>)?\s*\([^)\n]*\)\s*(?::\s*[^{\n]+)?\{", code, re.M):
            nm = mm.group(1)
            if nm in _JS_NON_METHOD:
                continue
            owner = owner_at(class_spans, mm.start())
            if owner:
                add_sym(info, "method", nm, li(mm.start()), owner)

    # ORMs: TypeORM / Mongoose / Drizzle
    if "@Entity(" in code:
        for em2 in re.finditer(r"@Entity\([^)]*\)\s*(?:export\s+)?class\s+(\w+)([\s\S]*?)(?=\n\}|@Entity\()", code):
            ent, body = em2.group(1), em2.group(2)
            info["entities"][ent] = [[t or "field", n] for n, t in re.findall(r"@\w*Column\([^)]*\)\s*(\w+)[!?]?\s*:\s*([\w<>\[\]]+)", body)][:12]
            for rk, tgt in re.findall(r"@(ManyToOne|OneToMany|OneToOne|ManyToMany)\(\s*\(\)\s*=>\s*(\w+)", body):
                info["relations"].append([ent, tgt, rk])
    for mg in re.finditer(r"""\bmodel\(\s*['"](\w+)['"]\s*,\s*(\w+)""", code):
        info["entities"].setdefault(mg.group(1), [])
        for ref in re.findall(r"""ref:\s*['"](\w+)['"]""", code):
            info["relations"].append([mg.group(1), ref, "ref"])
    for dz in re.finditer(r"""(\w+)\s*=\s*(?:pg|mysql|sqlite)Table\(\s*['"](\w+)['"]\s*,\s*\{([\s\S]*?)\n\}""", code):
        var, table, body = dz.group(1), dz.group(2), dz.group(3)
        info["entities"][table] = [[t, n] for n, t in re.findall(r"^\s*(\w+)\s*:\s*(\w+)\(", body, re.M)][:12]
        for tgt in re.findall(r"references\(\s*\(\)\s*=>\s*(\w+)\.", body):
            info["relations"].append([table, tgt, "fk"])
        info["extra"].setdefault("drizzle_vars", {})[var] = table
    return finalize_info(info, raw, code)


# ---------------------------------------------------------------- Java / Kotlin

_JVM_TYPE_RE = re.compile(
    r"^[ \t]*(?:@\w+(?:\([^)]*\))?\s*)*(?:(?:public|private|protected|abstract|final|static|sealed|open|data|enum|inner|value|annotation)\s+)*"
    r"(class|interface|enum|record|object|@interface)\s+(\w+)", re.M)


def _next_method_name(code: str, pos: int) -> str:
    window = code[pos:pos + 600]
    km = re.search(r"\bfun\s+(?:<[^>]*>\s*)?(\w+)\s*\(", window)
    for m in re.finditer(r"(@?)(\w+)\s*\(", window):
        if m.group(1) == "@" or m.group(2) in {"if", "for", "while", "switch", "catch", "return", "new", "typeof", "nameof", "fun"}:
            continue
        if km and km.start() < m.start():
            return km.group(1)
        return m.group(2)
    return km.group(1) if km else ""


def parse_jvm(src: str, rel: str, ext: str) -> dict[str, Any]:
    kotlin = ext in {".kt", ".kts"}
    info = new_info("kotlin" if kotlin else "java")
    code = strip_c_comments(src)
    li = LineIndex(code)
    info["purpose"] = purpose_c_like(src)
    pm = re.search(r"^\s*package\s+([\w.]+)", code, re.M)
    info["ns"] = pm.group(1) if pm else ""
    info["imports"] = [m.group(1) for m in re.finditer(r"^\s*import\s+(?:static\s+)?([\w.]+)\s*;?", code, re.M)]

    type_spans: list[tuple[int, str]] = []
    for m in _JVM_TYPE_RE.finditer(code):
        kind = {"@interface": "interface", "object": "object"}.get(m.group(1), m.group(1))
        add_sym(info, kind, m.group(2), li(m.start(1)))
        type_spans.append((m.start(1), m.group(2)))
    type_spans.sort()
    main_cls = type_spans[0][1] if type_spans else ""
    main_start = type_spans[0][0] if type_spans else 0

    for ann, tag in (("@RestController", "controller"), ("@Controller", "controller"), ("@Service", "service"),
                     ("@Repository", "repository"), ("@Component", "component"), ("@Configuration", "configuration"),
                     ("@Entity", "entity"), ("@SpringBootApplication", "entrypoint"), ("@ControllerAdvice", "error-handler"),
                     ("@RestControllerAdvice", "error-handler"), ("@Scheduled", "scheduled"), ("@KafkaListener", "listener")):
        if re.search(re.escape(ann) + r"\b", code):
            info["tags"].append(tag)
    rp = re.search(r"\bextends\s+(?:Jpa|Crud|PagingAndSorting|Mongo|Reactive\w*)Repository<\s*(\w+)", code)
    if rp:
        info["tags"].append(f"repo<{rp.group(1)}>")

    # methods
    if kotlin:
        for m in re.finditer(r"^\s*(?:(?:public|private|protected|internal|override|suspend|open|inline|operator)\s+)*fun\s+(?:<[^>]*>\s*)?(?:[\w.]+\.)?(\w+)\s*\(", code, re.M):
            add_sym(info, "method", m.group(1), li(m.start()), owner_at(type_spans, m.start()))
    else:
        for m in re.finditer(r"^[ \t]+(?:(?:public|protected|private|static|final|abstract|synchronized|default|native)\s+)*(?:<[^>\n]+>\s+)?([\w.]+(?:<[^>\n]*>)?(?:\[\])*)\s+(\w+)\s*\(", code, re.M):
            nm, rtype = m.group(2), m.group(1).strip()
            if nm in {"if", "for", "while", "switch", "catch", "return", "new", "else"} or rtype in {
                    "return", "new", "else", "throw", "public", "protected", "private", "static", "final", "abstract"} \
                    or nm in {n for _, n in type_spans}:
                continue
            seg = code[max(0, m.start() - 1):m.start() + 1]
            if "=" in seg:
                continue
            add_sym(info, "method", nm, li(m.start()), owner_at(type_spans, m.start()))

    # Spring endpoints
    class_prefix = ""
    rm = re.search(r"""@RequestMapping\s*\(\s*(?:(?:value|path)\s*=\s*)?\{?\s*["']([^"']*)["']""", code[:main_start])
    if rm:
        class_prefix = "/" + rm.group(1).strip("/")
        class_prefix = class_prefix.rstrip("/")
    for m in re.finditer(r"""@(Get|Post|Put|Delete|Patch|Request)Mapping\b(?:\s*\(([^)]*)\))?""", code[main_start:]):
        args = m.group(2) or ""
        pathm = re.search(r"""["']([^"']*)["']""", args)
        verb = m.group(1).upper()
        if verb == "REQUEST":
            vm = re.search(r"RequestMethod\.(\w+)", args)
            verb = vm.group(1) if vm else "ANY"
        sub = (pathm.group(1) if pathm else "").strip()
        if sub and not sub.startswith("/"):
            sub = "/" + sub
        off = main_start + m.end()
        add_ep(info, verb, f"{class_prefix}{sub}" or "/", li(main_start + m.start()), _next_method_name(code, off) + "()")

    # JPA entity + relations
    if "@Entity" in code and main_cls:
        if kotlin:
            fields = [[t, n] for n, t in re.findall(r"va[lr]\s+(\w+)\s*:\s*([\w<>?.]+)", code)]
        else:
            fields = [[t.strip(), n] for t, n in re.findall(r"(?:private|protected)\s+(?:final\s+)?([\w<>, ?.]+?)\s+(\w+)\s*[;=]", code)]
        info["entities"][main_cls] = fields[:12]
        tm = re.search(r"""@Table\s*\(\s*name\s*=\s*["'](\w+)["']""", code)
        if tm:
            info["extra"]["table_name"] = {main_cls: tm.group(1)}
        rel_rx = (r"@(ManyToOne|OneToMany|OneToOne|ManyToMany)\b[\s\S]{0,240}?va[lr]\s+\w+\s*:\s*(?:\w+<)?(\w+)" if kotlin else
                  r"@(ManyToOne|OneToMany|OneToOne|ManyToMany)\b[\s\S]{0,240}?(?:private|protected|public)\s+(?:final\s+)?(?:(?:List|Set|Collection)<)?(\w+)>?\s+\w+")
        for rel_m in re.finditer(rel_rx, code):
            info["relations"].append([main_cls, rel_m.group(2), rel_m.group(1)])
    return finalize_info(info, src, code)


# ---------------------------------------------------------------- C# / .NET

_CS_TYPE_RE = re.compile(
    r"\b(?:(?:public|internal|private|protected|static|abstract|sealed|partial|readonly|ref|file|unsafe)\s+)*"
    r"(class|interface|record\s+struct|record\s+class|record|struct|enum)\s+(\w+)")


def _skip_attrs(code: str, pos: int) -> int:
    while True:
        m = re.match(r"\s*\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]", code[pos:pos + 2000])
        if not m:
            return pos
        pos += m.end()


def parse_csharp(src: str, rel: str) -> dict[str, Any]:
    info = new_info("csharp")
    code = strip_c_comments(src)
    li = LineIndex(code)
    info["purpose"] = purpose_c_like(src)
    nm = re.search(r"^\s*namespace\s+([\w.]+)", code, re.M)
    info["ns"] = nm.group(1) if nm else ""
    info["imports"] = [m.group(1) for m in re.finditer(r"^\s*(?:global\s+)?using\s+(?:static\s+)?([\w.]+)\s*;", code, re.M)]

    spans: list[tuple[int, str]] = []
    for m in _CS_TYPE_RE.finditer(code):
        line_start = code.rfind("\n", 0, m.start()) + 1
        if "where " in code[line_start:m.start()] or code[line_start:m.start()].strip().endswith(("new", ":", ",")):
            continue
        kind = m.group(1).split()[0]
        add_sym(info, kind, m.group(2), li(m.start()))
        spans.append((m.start(), m.group(2)))
    spans.sort()
    type_names = {n for _, n in spans}

    for m in re.finditer(
            r"^[ \t]*(?:(?:public|internal|protected|private)\s+)(?:(?:static|async|virtual|override|abstract|sealed|new|extern|unsafe|partial)\s+)*"
            r"([\w<>\[\],.?]+(?:<[^>\n]*>)?)\s+(\w+)\s*(?:<[^>\n]*>)?\s*\(", code, re.M):
        name = m.group(2)
        if name in type_names or name in {"if", "for", "while", "switch", "catch", "using", "return"}:
            continue
        add_sym(info, "method", name, li(m.start()), owner_at(spans, m.start()))

    props: dict[str, list[list[str]]] = defaultdict(list)
    for m in re.finditer(r"^[ \t]*public\s+(?:(?:virtual|required|override|static|new)\s+)*([\w<>\[\],.?]+(?:<[^>\n]*>)?)\s+(\w+)\s*\{\s*(?:get|init|set)", code, re.M):
        owner = owner_at(spans, m.start())
        if owner and len(props[owner]) < 15:
            props[owner].append([m.group(1), m.group(2)])
    if props:
        info["extra"]["props"] = dict(props)

    dbsets = re.findall(r"DbSet<\s*(\w+)\s*>", code)
    if dbsets:
        info["extra"]["dbsets"] = sorted(set(dbsets))
        info["tags"].append("dbcontext")
    if re.search(r"\[Table\(|\[Key\]", code):
        info["tags"].append("ef-entity")
    if re.search(r"\[ApiController\]|:\s*(?:Controller|ControllerBase)\b", code):
        info["tags"].append("controller")
    if re.search(r"WebApplication\.CreateBuilder|Host\.CreateDefaultBuilder|static\s+(?:async\s+)?\w*\s*Main\s*\(", code):
        info["tags"].append("entrypoint")
    if re.search(r":\s*(?:I?Hub)\b|:\s*Hub<", code):
        info["tags"].append("signalr-hub")

    # Attribute-routed controllers
    class_prefix: dict[str, str] = {}
    for start, cname in spans:
        block = code[max(0, start - 400):start]
        rm = list(re.finditer(r"""\[Route\(\s*"([^"]*)"\s*\)\]""", block))
        if rm:
            class_prefix[cname] = rm[-1].group(1)
    for m in re.finditer(r"""\[Http(Get|Post|Put|Delete|Patch)(?:\(\s*"([^"]*)"[^)\]]*\))?\s*(?:,[^\]]*)?\]""", code):
        owner = owner_at(spans, m.start())
        pos = _skip_attrs(code, m.end())
        hm = re.match(r"[^(;{]*?\b(\w+)\s*(?:<[^>]*>)?\s*\(", code[pos:pos + 400])
        handler = hm.group(1) if hm else ""
        sub = m.group(2) or ""
        if not sub:
            rr = re.search(r"""\[Route\(\s*"([^"]*)"\s*\)\]""", code[m.end():pos])
            sub = rr.group(1) if rr else ""
        prefix = class_prefix.get(owner, "")
        ctrl = re.sub(r"Controller$", "", owner)
        full = sub[1:] if sub.startswith("~/") else (prefix.rstrip("/") + "/" + sub.lstrip("/") if sub else prefix)
        full = full.replace("[controller]", ctrl).replace("[action]", handler)
        add_ep(info, m.group(1).upper(), full, li(m.start()), f"{handler}()")
    # Minimal APIs (+ MapGroup prefixes)
    groups: dict[str, str] = {}
    for gm in re.finditer(r"""(?:var|RouteGroupBuilder)\s+(\w+)\s*=\s*(\w+)\.MapGroup\(\s*"([^"]*)"\s*\)""", code):
        groups[gm.group(1)] = groups.get(gm.group(2), "") + "/" + gm.group(3).strip("/")
    for mm in re.finditer(r"""\b(\w+)\.Map(Get|Post|Put|Delete|Patch|Methods|Hub)\s*(?:<[^>]*>)?\(\s*"([^"]*)\"""", code):
        verb = {"Methods": "ANY", "Hub": "WS"}.get(mm.group(2), mm.group(2).upper())
        add_ep(info, verb, groups.get(mm.group(1), "") + "/" + mm.group(3).lstrip("/"), li(mm.start()))
    return finalize_info(info, src, code)


def parse_razor(src: str, rel: str, ext: str) -> dict[str, Any]:
    info = new_info("razor")
    li = LineIndex(src)
    for m in re.finditer(r"""^@page\s+"([^"]*)\"""", src, re.M):
        add_ep(info, "PAGE", m.group(1), li(m.start()))
    if ext == ".cshtml" and re.search(r"^@page\b", src, re.M) and not info["endpoints"]:
        p = re.sub(r"(?i)^.*?pages/", "", rel)
        add_ep(info, "PAGE", "/" + re.sub(r"(?i)(/?index)?\.cshtml$", "", p), 1)
    for m in re.finditer(r"^@(model|inject|inherits)\s+([^\n]+)", src, re.M):
        add_sym(info, m.group(1), m.group(2).strip()[:60], li(m.start()))
    if ext == ".razor":
        add_sym(info, "component", Path(rel).stem, 1)
    return finalize_info(info, src)


# ---------------------------------------------------------------- Go


def parse_go(src: str, rel: str) -> dict[str, Any]:
    info = new_info("go")
    code = strip_c_comments(src)
    li = LineIndex(code)
    info["purpose"] = purpose_c_like(src)
    pm = re.search(r"^package\s+(\w+)", code, re.M)
    info["ns"] = pm.group(1) if pm else ""
    if info["ns"] == "main" and re.search(r"^func\s+main\s*\(", code, re.M):
        info["tags"].append("entrypoint")
    for m in re.finditer(r'^import\s+(?:\w+\s+)?"([^"]+)"', code, re.M):
        info["imports"].append(m.group(1))
    for blk in re.finditer(r"^import\s*\(([\s\S]*?)\)", code, re.M):
        info["imports"].extend(re.findall(r'"([^"]+)"', blk.group(1)))
    for m in re.finditer(r"^type\s+(\w+)\s+(struct|interface)\b", code, re.M):
        add_sym(info, "struct" if m.group(2) == "struct" else "interface", m.group(1), li(m.start()))
    for m in re.finditer(r"^type\s+(\w+)\s+(?!struct|interface)[\w.\[\]*]+", code, re.M):
        add_sym(info, "type", m.group(1), li(m.start()))
    for m in re.finditer(r"^func\s+(?:\(\s*\w*\s*\*?(\w+)(?:\[[^\]]*\])?\s*\)\s*)?(\w+)\s*[\[(]", code, re.M):
        if m.group(1):
            add_sym(info, "method", m.group(2), li(m.start()), m.group(1))
        else:
            add_sym(info, "function", m.group(2), li(m.start()))
    for m in re.finditer(r"""\.(GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|Handle|HandleFunc|Any)\(\s*"([^"]+)"(?:\s*,\s*([\w.]+))?""", code):
        verb, path = m.group(1).upper(), m.group(2)
        if verb in {"HANDLE", "HANDLEFUNC"}:
            parts = path.split(" ", 1)
            verb, path = (parts[0], parts[1]) if len(parts) == 2 else ("ANY", path)
        if path.startswith("/"):
            add_ep(info, verb, path, li(m.start()), (m.group(3) or "").split(".")[-1])
    for sm in re.finditer(r"^type\s+(\w+)\s+struct\s*\{([\s\S]*?)^\}", code, re.M):
        body = sm.group(2)
        if "gorm" in body or "gorm.Model" in body or 'db:"' in body:
            fields = [[t, n] for n, t in re.findall(r"^\s+([A-Z]\w*)\s+([\w.*\[\]]+)", body, re.M)]
            info["entities"][sm.group(1)] = fields[:12]
            info["extra"].setdefault("go_struct_fields", {})[sm.group(1)] = [[t, n] for t, n in fields]
    return finalize_info(info, src, code)


# ---------------------------------------------------------------- Rust


def parse_rust(src: str, rel: str) -> dict[str, Any]:
    info = new_info("rust")
    code = strip_c_comments(src)
    li = LineIndex(code)
    info["purpose"] = purpose_c_like(src) or clean_doc("\n".join(re.findall(r"^//!([^\n]*)", src, re.M)[:4]))
    impl_spans: list[tuple[int, str]] = []
    for m in re.finditer(r"^\s*impl(?:<[^>\n]*>)?\s+(?:([\w:]+)(?:<[^>\n]*>)?\s+for\s+)?(\w+)", code, re.M):
        impl_spans.append((m.start(), m.group(2)))
        if m.group(1):
            add_sym(info, "impl", f"{m.group(1)} for {m.group(2)}", li(m.start()))
    for m in re.finditer(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(struct|enum|trait|type|mod)\s+(\w+)", code, re.M):
        add_sym(info, m.group(1), m.group(2), li(m.start()))
        if m.group(1) == "mod" and re.match(r"[^\n{]*;", code[m.end():m.end() + 5]):
            info["imports"].append(f"mod:{m.group(2)}")
    for m in re.finditer(r"^(\s*)(?:pub(?:\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+\"C\"\s+)?fn\s+(\w+)", code, re.M):
        if m.group(1):
            add_sym(info, "method", m.group(2), li(m.start()), owner_at(impl_spans, m.start()))
        else:
            add_sym(info, "function", m.group(2), li(m.start()))
            if m.group(2) == "main":
                info["tags"].append("entrypoint")
    for m in re.finditer(r"""#\[(get|post|put|delete|patch)\(\s*"([^"]+)\"""", code):
        add_ep(info, m.group(1).upper(), m.group(2), li(m.start()), _next_method_name(code, m.end()))
    for m in re.finditer(r"""\.route\(\s*"([^"]+)"\s*,\s*(get|post|put|delete|patch|any)\(\s*([\w:]+)""", code):
        add_ep(info, m.group(2).upper(), m.group(1), li(m.start()), m.group(3).split("::")[-1])
    return finalize_info(info, src, code)


# ---------------------------------------------------------------- PHP (Laravel / Symfony / plain)


def parse_php(src: str, rel: str) -> dict[str, Any]:
    info = new_info("php")
    code = strip_c_comments(src)
    li = LineIndex(code)
    info["purpose"] = purpose_c_like(re.sub(r"^\s*<\?php\s*", "", src))
    nm = re.search(r"^\s*namespace\s+([\w\\]+)\s*;", code, re.M)
    info["ns"] = nm.group(1) if nm else ""
    info["imports"] = [m.group(1) for m in re.finditer(r"^\s*use\s+([\w\\]+)(?:\s+as\s+\w+)?\s*;", code, re.M)]
    for m in re.finditer(r"""\b(?:require|include)(?:_once)?\s*\(?\s*(?:__DIR__\s*\.\s*)?['"]([^'"]+\.php)['"]""", code):
        info["imports"].append("inc:" + m.group(1))
    spans: list[tuple[int, str]] = []
    for m in re.finditer(r"^\s*(?:(?:abstract|final|readonly)\s+)*(class|interface|trait|enum)\s+(\w+)", code, re.M):
        add_sym(info, m.group(1), m.group(2), li(m.start()))
        spans.append((m.start(), m.group(2)))
    spans.sort()
    for m in re.finditer(r"(?:(?:public|protected|private|static|final|abstract)\s+)*function\s+&?(\w+)\s*\(", code):
        owner = owner_at(spans, m.start())
        add_sym(info, "method" if owner else "function", m.group(1), li(m.start()), owner)
    for m in re.finditer(r"""Route::(get|post|put|patch|delete|any|match|resource|apiResource|view|redirect)\(\s*['"]([^'"]+)['"]\s*(?:,\s*\[?\s*([\w\\]+)::class(?:\s*,\s*['"](\w+)['"])?)?""", code, re.I):
        verb = m.group(1).upper()
        verb = {"APIRESOURCE": "RESOURCE", "RESOURCE": "RESOURCE", "VIEW": "PAGE"}.get(verb, verb)
        handler = (m.group(3) or "").split("\\")[-1] + (f"@{m.group(4)}" if m.group(4) else "")
        add_ep(info, verb, m.group(2), li(m.start()), handler)
    first_type = spans[0][0] if spans else len(code)
    sprefix = ""
    sm = re.search(r"""#\[Route\(\s*['"]([^'"]*)['"]""", code[:first_type])
    if sm:
        sprefix = sm.group(1).rstrip("/")
    for m in re.finditer(r"""#\[Route\(\s*['"]([^'"]*)['"](?:[^\]]*?methods:\s*\[([^\]]*)\])?""", code[first_type:]):
        verbs = ",".join(re.findall(r"['\"](\w+)['\"]", m.group(2) or "")) or "ANY"
        off = first_type + m.end()
        fm = re.search(r"function\s+(\w+)", code[off:off + 400])
        add_ep(info, verbs.upper(), sprefix + m.group(1), li(first_type + m.start()), (fm.group(1) + "()") if fm else "")
    em = re.search(r"class\s+(\w+)\s+extends\s+(?:Model|Authenticatable|Pivot|Eloquent)\b", code)
    if em:
        ent = em.group(1)
        fm = re.search(r"\$fillable\s*=\s*\[([^\]]*)\]", code)
        info["entities"][ent] = [["field", f] for f in re.findall(r"['\"](\w+)['\"]", fm.group(1) if fm else "")][:12]
        for rk, tgt in re.findall(r"->(belongsTo|hasMany|hasOne|belongsToMany|morphMany|hasManyThrough)\(\s*([\w\\]+)::class", code):
            info["relations"].append([ent, tgt.split("\\")[-1], rk])
    if not spans:
        uses_post, uses_get = "$_POST" in code, "$_GET" in code
        if uses_post or uses_get:
            verbs = ",".join(v for v, ok in (("GET", uses_get), ("POST", uses_post)) if ok)
            add_ep(info, verbs, "/" + rel, 1, "(script)")
        if re.search(r"\bnew\s+(?:PDO|mysqli)\b|mysqli_connect\(", code):
            info["tags"].append("db-connection")
        if "$_SESSION" in code:
            info["tags"].append("session")
    return finalize_info(info, src, code)


# ---------------------------------------------------------------- Ruby


def parse_ruby(src: str, rel: str) -> dict[str, Any]:
    info = new_info("ruby")
    code = strip_hash_comments(src)
    li = LineIndex(code)
    spans: list[tuple[int, str]] = []
    for m in re.finditer(r"^\s*(class|module)\s+([\w:]+)", code, re.M):
        add_sym(info, m.group(1), m.group(2), li(m.start()))
        spans.append((m.start(), m.group(2)))
    for m in re.finditer(r"^\s*def\s+(self\.)?(\w+[?!=]?)", code, re.M):
        add_sym(info, "method", m.group(2), li(m.start()), owner_at(spans, m.start()))
    if rel.endswith("routes.rb"):
        for m in re.finditer(r"""^\s*(get|post|put|patch|delete)\s+['"]([^'"]+)['"](?:\s*,\s*to:\s*['"]([^'"]+)['"])?""", code, re.M):
            add_ep(info, m.group(1).upper(), m.group(2), li(m.start()), m.group(3) or "")
        for m in re.finditer(r"^\s*resources?\s+:(\w+)", code, re.M):
            add_ep(info, "RESOURCE", m.group(1), li(m.start()))
    am = re.search(r"class\s+(\w+)\s*<\s*(?:ApplicationRecord|ActiveRecord::Base)", code)
    if am:
        info["entities"][am.group(1)] = []
        for rk, tgt in re.findall(r"^\s*(belongs_to|has_many|has_one|has_and_belongs_to_many)\s+:(\w+)", code, re.M):
            info["relations"].append([am.group(1), singular(tgt).title().replace("_", ""), rk])
    return finalize_info(info, src, code)


# ---------------------------------------------------------------- Data / schema languages


def parse_sql(src: str, rel: str) -> dict[str, Any]:
    info = new_info("sql")
    li = LineIndex(src)
    for m in re.finditer(r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:UNIQUE\s+)?(TABLE|VIEW|FUNCTION|PROCEDURE|TRIGGER|INDEX|TYPE)\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"`\[\]]+)", src, re.I):
        kind = m.group(1).lower()
        name = re.sub(r"[\"`\[\]]", "", m.group(2)).split(".")[-1]
        add_sym(info, "table" if kind == "table" else kind, name, li(m.start()))
        if kind == "table":
            tail = src[m.end(): m.end() + 6000]
            bm = re.search(r"\(([\s\S]*?)\)\s*(?:ENGINE[^;]*)?;", tail)
            cols: list[list[str]] = []
            if bm:
                for line in bm.group(1).splitlines():
                    s = line.strip()
                    if s and not s.upper().startswith(("PRIMARY", "FOREIGN", "CONSTRAINT", "UNIQUE", "KEY", "INDEX", "--", "CHECK")):
                        cm = re.match(r'^["`\[]?(\w+)["`\]]?\s+([A-Za-z]+)', s)
                        if cm:
                            cols.append([cm.group(2).lower(), cm.group(1)])
                    for rm in re.finditer(r"REFERENCES\s+([\w.\"`\[\]]+)", s, re.I):
                        info["relations"].append([name, re.sub(r"[\"`\[\]]", "", rm.group(1)).split(".")[-1], "fk"])
            info["entities"][name] = cols[:12]
    for m in re.finditer(r"ALTER\s+TABLE\s+([\w.\"`\[\]]+)[\s\S]{0,300}?FOREIGN\s+KEY[\s\S]{0,200}?REFERENCES\s+([\w.\"`\[\]]+)", src, re.I):
        a = re.sub(r"[\"`\[\]]", "", m.group(1)).split(".")[-1]
        b = re.sub(r"[\"`\[\]]", "", m.group(2)).split(".")[-1]
        info["relations"].append([a, b, "fk"])
    return finalize_info(info, src)


def parse_prisma(src: str, rel: str) -> dict[str, Any]:
    info = new_info("prisma")
    li = LineIndex(src)
    names = set(re.findall(r"^\s*model\s+(\w+)\s*\{", src, re.M))
    for m in re.finditer(r"^\s*(model|enum)\s+(\w+)\s*\{([\s\S]*?)^\s*\}", src, re.M):
        kind, name = m.group(1), m.group(2)
        add_sym(info, "model" if kind == "model" else "enum", name, li(m.start()))
        if kind != "model":
            continue
        fields: list[list[str]] = []
        for line in m.group(3).splitlines():
            line = line.strip()
            if not line or line.startswith(("//", "@@")):
                continue
            parts = line.split()
            if len(parts) >= 2:
                ftype = parts[1].rstrip("?[]")
                fields.append([ftype, parts[0]])
                if ftype in names and ftype != name:
                    info["relations"].append([name, ftype, "one-to-many" if parts[1].endswith("[]") else "many-to-one"])
        info["entities"][name] = fields[:12]
    return finalize_info(info, src)


def parse_graphql(src: str, rel: str) -> dict[str, Any]:
    info = new_info("graphql")
    li = LineIndex(src)
    for m in re.finditer(r"^\s*(?:extend\s+)?(type|input|enum|interface|union|scalar)\s+(\w+)", src, re.M):
        add_sym(info, m.group(1) if m.group(1) != "input" else "type", m.group(2), li(m.start()))
    for m in re.finditer(r"^\s*(?:extend\s+)?type\s+(Query|Mutation|Subscription)\s*\{([\s\S]*?)\}", src, re.M):
        base = li(m.start())
        for i, line in enumerate(m.group(2).splitlines()):
            fm = re.match(r"\s*(\w+)\s*[(:]", line)
            if fm:
                add_ep(info, m.group(1).upper(), fm.group(1), base + i, fm.group(1))
    return finalize_info(info, src)


def parse_css(src: str, rel: str) -> dict[str, Any]:
    info = new_info("css")
    vars_found = list(dict.fromkeys(re.findall(r"--[\w-]+(?=\s*:)", src)))
    classes = list(dict.fromkeys(re.findall(r"^\s*\.([a-zA-Z_][\w-]*)\s*[{,:]", src, re.M)))
    parts = []
    if vars_found:
        parts.append(f"{len(vars_found)} CSS vars")
    if classes:
        more = f" (+{len(classes) - 7})" if len(classes) > 7 else ""
        parts.append("classes: " + ", ".join(f".{c}" for c in classes[:7]) + more)
    if "@tailwind" in src or '@import "tailwindcss"' in src:
        parts.append("Tailwind entry")
    info["purpose"] = " · ".join(parts)
    return finalize_info(info, src)


def parse_markdown(src: str, rel: str) -> dict[str, Any]:
    info = new_info("markdown")
    li = LineIndex(src)
    body = re.sub(r"(?ms)^(```|~~~).*?^\1", lambda m: _blank(m.group(0)), src)
    for m in re.finditer(r"^(#{1,3})\s+(.+?)\s*#*\s*$", body, re.M):
        add_sym(info, "h" + str(len(m.group(1))), m.group(2)[:70], li(m.start()))
    h1 = re.search(r"^#\s+(.+)$", body, re.M)
    para = re.search(r"^(?!#|\s*[-*>|<!\[]|\s*$)(.{20,})$", body, re.M)
    info["purpose"] = clean_doc((h1.group(1) + ". " if h1 else "") + (para.group(1) if para else "")) if (h1 or para) else ""
    return finalize_info(info, src)


# ---------------------------------------------------------------- Manifests & config files


def parse_config(src: str, rel: str, name: str) -> dict[str, Any]:
    low = name.lower()
    info = new_info("config")
    li = LineIndex(src)

    def line_of(needle: str) -> int:
        i = src.find(needle)
        return li(i) if i >= 0 else 1

    try:
        if low == "package.json":
            data = json.loads(src)
            info["purpose"] = clean_doc(f"{data.get('name', '')}: {data.get('description', '')}".strip(": "))
            for k in data.get("scripts", {}):
                add_sym(info, "script", k, line_of(f'"{k}"'))
            info["extra"]["deps"] = sorted({**data.get("dependencies", {}), **data.get("devDependencies", {})})
        elif low in {"tsconfig.json", "jsconfig.json"} or re.match(r"tsconfig\..+\.json$", low):
            data = load_jsonc(src)
            co = data.get("compilerOptions", {}) if isinstance(data, dict) else {}
            info["extra"]["tsconfig"] = {"baseUrl": co.get("baseUrl", ""), "paths": co.get("paths", {}), "strict": co.get("strict", False)}
        elif low.startswith("appsettings") and low.endswith(".json"):
            data = load_jsonc(src)
            if isinstance(data, dict):
                for k in data:
                    add_sym(info, "key", k, line_of(f'"{k}"'))
        elif low.endswith((".csproj", ".fsproj", ".vbproj")):
            tf = re.search(r"<TargetFrameworks?>([^<]+)<", src)
            pkgs = re.findall(r'<PackageReference\s+Include="([^"]+)"', src)
            refs = re.findall(r'<ProjectReference\s+Include="([^"]+)"', src)
            sdk = re.search(r'<Project\s+Sdk="([^"]+)"', src)
            info["purpose"] = f"{sdk.group(1) if sdk else 'Sdk'} · {tf.group(1) if tf else '?'} · " + ", ".join(p.split(".")[-1] for p in pkgs[:8])
            info["extra"]["csproj"] = {"sdk": sdk.group(1) if sdk else "", "tf": tf.group(1) if tf else "", "pkgs": pkgs, "refs": refs}
            for r in refs:
                info["imports"].append("proj:" + r.replace("\\", "/"))
        elif low == "pom.xml":
            art = re.search(r"<artifactId>([^<]+)</artifactId>", src)
            deps = re.findall(r"<dependency>\s*<groupId>[^<]*</groupId>\s*<artifactId>([^<]+)</artifactId>", src)
            info["purpose"] = f"{art.group(1) if art else 'maven'} · " + ", ".join(deps[:8])
        elif low == "go.mod":
            mm = re.search(r"^module\s+(\S+)", src, re.M)
            info["extra"]["gomod"] = mm.group(1) if mm else ""
            info["purpose"] = f"Go module {info['extra']['gomod']}"
        elif low.startswith("dockerfile") or low.endswith(".dockerfile"):
            for m in re.finditer(r"^(FROM|EXPOSE|CMD|ENTRYPOINT)\s+([^\n]+)", src, re.M | re.I):
                add_sym(info, m.group(1).lower(), m.group(2).strip()[:60], li(m.start()))
        elif re.match(r"(docker-)?compose.*\.ya?ml$", low):
            sm = re.search(r"^services:\s*$", src, re.M)
            if sm:
                for m in re.finditer(r"^  ([\w.-]+):\s*$", src[sm.end():], re.M):
                    add_sym(info, "service", m.group(1), li(sm.end() + m.start()))
        elif "/.github/workflows/" in "/" + rel and low.endswith((".yml", ".yaml")):
            nm = re.search(r"^name:\s*(.+)$", src, re.M)
            info["purpose"] = clean_doc(nm.group(1).strip("'\"")) if nm else ""
            jm = re.search(r"^jobs:\s*$", src, re.M)
            if jm:
                for m in re.finditer(r"^  ([\w-]+):\s*$", src[jm.end():], re.M):
                    add_sym(info, "job", m.group(1), li(jm.end() + m.start()))
        elif low in {"makefile", "justfile"}:
            for m in re.finditer(r"^([A-Za-z][\w.-]*)\s*:(?!=)", src, re.M):
                add_sym(info, "target", m.group(1), li(m.start()))
        elif low in ENV_TEMPLATE_NAMES:
            for m in re.finditer(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]{1,})\s*=", src, re.M):
                add_sym(info, "env", m.group(1), li(m.start()))
        elif low.endswith((".yml", ".yaml")):
            if re.search(r"^(openapi|swagger):", src, re.M):
                pm = re.search(r"^paths:\s*$", src, re.M)
                if pm:
                    cur = ""
                    for m in re.finditer(r"^  (/[^:\s]*):\s*$|^    (get|post|put|patch|delete):", src[pm.end():], re.M):
                        if m.group(1):
                            cur = m.group(1)
                        elif cur:
                            add_ep(info, m.group(2).upper(), cur, li(pm.end() + m.start()), "openapi")
            else:
                for m in list(re.finditer(r"^([A-Za-z_][\w.-]*):", src, re.M))[:15]:
                    add_sym(info, "key", m.group(1), li(m.start()))
    except (ValueError, AttributeError, TypeError):
        pass
    return finalize_info(info, src)


# ---------------------------------------------------------------- Generic fallback


def parse_generic(src: str, rel: str, ext: str) -> dict[str, Any]:
    lang = ext.lstrip(".") or "text"
    info = new_info(lang)
    if ext not in CODE_EXTS:
        return finalize_info(info, src)
    code = strip_c_comments(src) if ext not in {".lua"} else src
    li = LineIndex(code)
    info["purpose"] = purpose_c_like(src)
    for m in re.finditer(r"^\s*(?:(?:pub(?:lic)?|private|internal|open|final|static|export|abstract)\s+)*(class|struct|interface|enum|protocol|extension|mixin|func|fn|def|function|fun)\s+(\w+)", code, re.M):
        kind = {"func": "function", "fn": "function", "def": "function", "fun": "function", "protocol": "interface"}.get(m.group(1), m.group(1))
        add_sym(info, kind, m.group(2), li(m.start()))
    return finalize_info(info, src, code)


# ---------------------------------------------------------------- Dispatcher


def analyze_file(root: Path, rel: str) -> dict[str, Any]:
    path = root / rel
    try:
        raw_bytes = path.read_bytes()
    except OSError:
        return {"skip": True}
    if b"\x00" in raw_bytes[:8192]:
        return {"skip": True}
    src = raw_bytes.decode("utf-8", errors="ignore")
    name = rel.rsplit("/", 1)[-1]
    low = name.lower()
    ext = "." + low.rsplit(".", 1)[-1] if "." in low else ""
    lines = src.count("\n") + (1 if src and not src.endswith("\n") else 0)
    if ext in {".js", ".css", ".mjs"} and lines and len(src) / lines > 300 and lines < 60:
        return {"skip": True}  # minified / bundled

    if low.endswith(".blade.php"):
        info = new_info("blade")
        li = LineIndex(src)
        for m in re.finditer(r"@(extends|section|include|component|livewire)\(\s*['\"]([^'\"]+)['\"]", src):
            add_sym(info, m.group(1), m.group(2), li(m.start()))
        info = finalize_info(info, src)
    elif ext == ".py":
        info = parse_python(src, rel)
    elif ext in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts", ".vue", ".svelte", ".astro"}:
        info = parse_js(src, rel, ext)
    elif ext in {".java", ".kt", ".kts"} and low not in {"build.gradle.kts", "settings.gradle.kts"}:
        info = parse_jvm(src, rel, ext)
    elif ext == ".cs":
        info = parse_csharp(src, rel)
    elif ext in {".cshtml", ".razor"}:
        info = parse_razor(src, rel, ext)
    elif ext == ".go":
        info = parse_go(src, rel)
    elif ext == ".rs":
        info = parse_rust(src, rel)
    elif ext == ".php":
        info = parse_php(src, rel)
    elif ext == ".rb":
        info = parse_ruby(src, rel)
    elif ext == ".sql":
        info = parse_sql(src, rel)
    elif ext == ".prisma":
        info = parse_prisma(src, rel)
    elif ext in {".graphql", ".gql"}:
        info = parse_graphql(src, rel)
    elif ext in {".css", ".scss", ".sass", ".less"}:
        info = parse_css(src, rel)
    elif ext in {".md", ".mdx", ".rst", ".adoc"}:
        info = parse_markdown(src, rel)
    elif (ext in {".json", ".yml", ".yaml", ".toml", ".xml", ".csproj", ".fsproj", ".vbproj", ".mod"}
          or low.startswith("dockerfile") or low in {"makefile", "justfile"} or low in ENV_TEMPLATE_NAMES):
        info = parse_config(src, rel, name)
    else:
        info = parse_generic(src, rel, ext)
    info["lines"] = lines
    return info


# ==============================================================================
# MODULE CLASSIFICATION
# ==============================================================================

_TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "cypress", "playwright", "testing", "integrationtests", "unittests"}
_UTIL_DIRS = {"scripts", "script", "utils", "util", "helpers", "helper", "lib", "libs", "shared", "common", "tools", "extensions"}
_INFRA_DIRS = {".github", "k8s", "kubernetes", "helm", "terraform", "infra", "deploy", "deployment", "docker", "ci", ".circleci", "ansible", "config", "configs", "properties"}
_INFRA_FILES = {
    "package.json", "tsconfig.json", "jsconfig.json", "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle",
    "settings.gradle.kts", "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg", "pipfile", "composer.json",
    "makefile", "justfile", "nginx.conf", ".gitignore", ".dockerignore", ".editorconfig", "vercel.json", "railway.json",
    "netlify.toml", "go.mod", "cargo.toml", "gemfile", "rakefile", "procfile", "global.json", "nuget.config",
    "web.config", "launchsettings.json", ".nvmrc", "renovate.json", "turbo.json", "nx.json", "angular.json",
    "pnpm-workspace.yaml", "lerna.json", "components.json", "manage.py", "artisan", "gradlew", "mvnw",
}
_DATA_DIRS = {"model", "models", "entity", "entities", "dto", "dtos", "schema", "schemas", "repository", "repositories",
              "repo", "repos", "migration", "migrations", "db", "database", "types", "interfaces", "domain", "dao",
              "persistence", "dal", "prisma", "drizzle", "seeders", "seeds", "valueobjects", "aggregates"}
_API_DIRS = {"api", "controller", "controllers", "route", "routes", "router", "routers", "endpoint", "endpoints",
             "websocket", "websockets", "ws", "handlers", "handler", "resolvers", "graphql", "rest", "hubs", "grpc"}
_SERVICE_DIRS = {"service", "services", "hook", "hooks", "composables", "context", "contexts", "store", "stores", "state",
                 "redux", "zustand", "middleware", "middlewares", "usecase", "usecases", "use-cases", "security", "auth",
                 "manager", "managers", "engine", "core", "providers", "application", "features", "jobs", "workers",
                 "listeners", "events", "commands", "queries", "actions", "signals", "infrastructure"}
_UI_DIRS = {"frontend", "client", "ui", "components", "component", "pages", "page", "views", "view", "layouts", "layout",
            "styles", "style", "app", "public", "templates", "screens", "widgets", "scenes", "three", "canvas", "wwwroot"}


def classify_file(rel: str, overrides: list[tuple[str, str]]) -> str:
    for pat, mod in overrides:
        if glob_match(rel, pat):
            return mod
    p = rel.lower()
    parts = p.split("/")
    filename, dirs = parts[-1], parts[:-1]
    ext = "." + filename.rsplit(".", 1)[-1] if "." in filename else ""
    dset = set(dirs)

    if filename.endswith(".blade.php"):
        return "01_frontend_ui"
    if filename in {"claude.md", "agents.md", "gemini.md", "readme.md", "changelog.md", "license", "license.md", "contributing.md"} \
            or ext in {".md", ".mdx", ".rst", ".adoc"} or (ext == ".txt" and "requirements" not in filename):
        if not dset & {"scripts", "tests", "test"}:
            return "07_docs_and_other"
    if dset & _TEST_DIRS or re.search(r"[._-](test|spec|tests|specs)\.[a-z]+$|^test_.*\.py$|_test\.go$|tests?\.(cs|java|kt|php)$|\.stories\.", filename):
        return "06_utils_scripts_tests"
    if (dset & _INFRA_DIRS and ext not in CODE_EXTS) or filename.startswith("dockerfile") or "docker-compose" in filename \
            or filename.startswith("compose.") or filename in ENV_TEMPLATE_NAMES or filename in _INFRA_FILES \
            or filename.startswith(("appsettings", ".eslintrc", ".prettierrc", "eslint.config", "tsconfig.")) \
            or ".config." in filename or ext in {".yml", ".yaml", ".toml", ".ini", ".properties", ".conf", ".sh", ".bat",
                                                  ".ps1", ".cmd", ".tf", ".hcl", ".csproj", ".sln", ".props", ".targets", ".xml", ".gradle"}:
        return "05_infra_config"
    if dset & _UTIL_DIRS or re.search(r"(^|[._-])(utils?|helpers?|validators?|constants?|formatters?)([._-]|$)", filename):
        return "06_utils_scripts_tests"
    if ext in {".sql", ".prisma", ".graphql", ".gql"} or dset & _DATA_DIRS \
            or ("data" in dset and ext in CODE_EXTS - WEBISH_EXTS) \
            or re.search(r"(model|entity|entities|dto|schema|repository|repo|migration|dbcontext|mapper|\.d\.ts$|^types?\.)", filename):
        return "04_data_models_db"
    if dset & _API_DIRS or filename in {"route.ts", "route.js", "main.py", "app.py", "server.ts", "server.js", "server.py",
                                        "program.cs", "wsgi.py", "asgi.py", "views.py", "urls.py", "main.go", "main.rs",
                                        "index.php", "routes.rb", "web.php", "api.php"} \
            or re.search(r"(controller|router|endpoint|resolver|application\.(java|kt)$|handler)", filename):
        return "02_api_controllers"
    if dset & _SERVICE_DIRS or re.search(r"(service|hook|^use[a-z]|context|store|middleware|provider|guard|auth|interceptor|usecase|job|worker)", filename):
        return "03_services_logic"
    if ext in FRONTEND_EXTS or (ext in WEBISH_EXTS and dset & _UI_DIRS):
        return "01_frontend_ui"
    if ext in CODE_EXTS:
        return "03_services_logic"
    if ext in {".json"}:
        return "05_infra_config"
    return "07_docs_and_other"


# ==============================================================================
# PROJECT SCAN (cached) + DEPENDENCY GRAPH
# ==============================================================================


def refine_by_tags(module: str, tags: list[str]) -> str:
    """Framework annotations beat folder names (e.g. an @Entity living in a feature folder)."""
    if module not in {"01_frontend_ui", "03_services_logic"}:
        return module
    t = set(tags)
    if t & {"entity", "ef-entity", "dbcontext"} or any(x.startswith("repo<") for x in t) or "repository" in t:
        return "04_data_models_db"
    if t & {"controller", "signalr-hub"}:
        return "02_api_controllers"
    if "server-actions" in t and module == "01_frontend_ui":
        return "03_services_logic"
    return module


def scan_project(root: Path, out_dir: Path, cfg: dict[str, Any], use_cache: bool = True, tracked_only: bool = False) -> dict[str, Any]:
    rels = discover_files(root, cfg, tracked_only)
    cache = Cache(out_dir, enabled=use_cache)
    overrides = list((cfg.get("modules") or {}).items())
    recs: list[dict[str, Any]] = []
    for rel in rels:
        try:
            st = os.stat(root / rel)
        except OSError:
            continue
        if st.st_size > MAX_FILE_SIZE_BYTES:
            continue
        sig = [st.st_size, int(st.st_mtime_ns // 1_000_000)]
        data = cache.get(rel, sig)
        if data is None:
            data = analyze_file(root, rel)
            cache.put(rel, sig, data)
        if data.get("skip"):
            continue
        rec = dict(data)
        rec["rel"] = rel
        rec["module"] = classify_file(rel, overrides)
        if not any(glob_match(rel, pat) for pat, _ in overrides):
            rec["module"] = refine_by_tags(rec["module"], rec.get("tags", []))
        recs.append(rec)
    cache.save()
    proj = {"root": root, "out": out_dir, "cfg": cfg, "recs": recs, "by_rel": {r["rel"]: r for r in recs},
            "cache_hits": cache.hits}
    build_graph(proj)
    return proj


def _split_ext(path_low: str) -> tuple[str, str]:
    name = path_low.rsplit("/", 1)[-1]
    if name.endswith(".d.ts"):
        return path_low[:-5], ".d.ts"
    if "." in name:
        i = path_low.rfind(".")
        return path_low[:i], path_low[i:]
    return path_low, ""


def build_graph(proj: dict[str, Any]) -> None:
    recs = proj["recs"]
    by_rel = proj["by_rel"]
    by_rel_low = {r["rel"].lower(): r["rel"] for r in recs}
    by_noext: dict[str, tuple[int, str]] = {}
    py_mod: dict[str, str] = {}
    py_suffix: dict[str, list[str]] = defaultdict(list)
    fqn: dict[str, str] = {}
    type_index: dict[tuple[str, str], list[str]] = defaultdict(list)
    go_dirs: dict[str, list[str]] = defaultdict(list)
    go_mods: list[tuple[str, str]] = []
    ts_scopes: list[tuple[str, str, dict[str, list[str]]]] = []
    pkg_roots: set[str] = {""}

    for r in recs:
        rel, low = r["rel"], r["rel"].lower()
        base, ext = _split_ext(low)
        if ext in JS_EXT_PRIORITY or ext == ".d.ts" or ext in {".php"}:
            prio = JS_EXT_PRIORITY.get(ext, 10)
            keys = {base}
            if base.endswith("/index"):
                keys.add(base[:-6])
            for k in keys:
                cur = by_noext.get(k)
                if cur is None or prio < cur[0]:
                    by_noext[k] = (prio, rel)
        if ext == ".py":
            dotted = base.replace("/", ".")
            if dotted.endswith(".__init__"):
                dotted = dotted[:-9]
            py_mod[dotted] = rel
            if dotted.startswith("src."):
                py_mod.setdefault(dotted[4:], rel)
            segs = dotted.split(".")
            for i in range(1, len(segs)):
                py_suffix[".".join(segs[i:])].append(rel)
        fam = IDENT_FAMILY.get(r.get("lang", ""))
        if fam:
            for t in r.get("types", []):
                type_index[(fam, t)].append(rel)
            if r.get("ns") and fam == "jvm":
                for t in r.get("types", []):
                    fqn[f"{r['ns']}.{t}".lower()] = rel
        if r.get("lang") == "go" and not low.endswith("_test.go"):
            go_dirs[posixpath.dirname(low)].append(rel)
        ex = r.get("extra", {})
        if ex.get("gomod"):
            go_mods.append((ex["gomod"], posixpath.dirname(low)))
        if ex.get("tsconfig"):
            d = posixpath.dirname(low)
            tc = ex["tsconfig"]
            basedir = posixpath.normpath(posixpath.join(d, tc.get("baseUrl") or ".")) if (tc.get("baseUrl") or tc.get("paths")) else d
            basedir = "" if basedir == "." else basedir
            ts_scopes.append((d, basedir, {k: v for k, v in (tc.get("paths") or {}).items() if isinstance(v, list)}))
            ts_scopes[-1] = (d, basedir, ts_scopes[-1][2])
            if tc.get("baseUrl"):
                ts_scopes.append((d, basedir, {"*": ["*"]}))
        if low.endswith("package.json"):
            pkg_roots.add(posixpath.dirname(low))
    ts_scopes.sort(key=lambda s: -len(s[0]))

    def lookup_js(path_low: str) -> str | None:
        path_low = posixpath.normpath(path_low) if path_low else "."
        if path_low.startswith("..") or path_low == ".":
            return None
        path_low = path_low.lstrip("/")
        base, ext = _split_ext(path_low)
        for k in (path_low, base if ext in JS_EXT_PRIORITY or ext in {".d.ts", ".js"} else path_low):
            hit = by_noext.get(k)
            if hit:
                return hit[1]
        return None

    def resolve_js(spec: str, src_rel: str) -> str | None:
        src_dir = posixpath.dirname(src_rel.lower())
        s = spec.lower().split("?")[0]
        if s.startswith("."):
            return lookup_js(posixpath.join(src_dir, s))
        if s.startswith("/"):
            return lookup_js(s.lstrip("/"))
        for scope_dir, basedir, paths in ts_scopes:
            if scope_dir and not src_rel.lower().startswith(scope_dir + "/"):
                continue
            for pat, targets in paths.items():
                pat_l = pat.lower()
                if pat_l.endswith("*"):
                    pre = pat_l[:-1]
                    if not s.startswith(pre):
                        continue
                    rest = s[len(pre):]
                elif s == pat_l:
                    rest = ""
                else:
                    continue
                for t in targets:
                    hit = lookup_js(posixpath.join(basedir, t.lower().replace("*", rest)))
                    if hit:
                        return hit
        m = re.match(r"^[@~#]/(.+)$", s)
        if m:
            for pr in sorted(pkg_roots, key=len, reverse=True):
                if pr and not src_rel.lower().startswith(pr + "/"):
                    continue
                for sub in ("src/", "", "app/", "resources/js/"):
                    hit = lookup_js(posixpath.join(pr, sub + m.group(1)))
                    if hit:
                        return hit
        return None

    def resolve_py(imp: str, src_rel: str) -> str | None:
        low = imp.lower()
        if low.startswith("."):
            level = len(low) - len(low.lstrip("."))
            rest = low[level:]
            pkg = src_rel.lower().split("/")[:-1]
            if level > 1:
                if level - 1 > len(pkg):
                    return None
                pkg = pkg[: len(pkg) - (level - 1)]
            dotted = ".".join(pkg + ([rest] if rest else []))
            return py_mod.get(dotted)
        if low in py_mod:
            return py_mod[low]
        cands = py_suffix.get(low, [])
        return cands[0] if len(cands) == 1 else None

    edges: dict[str, dict[str, str]] = defaultdict(dict)  # src -> {dst: kind}

    def add_edge(a: str, b: str | None, kind: str) -> None:
        if b and b != a and b in by_rel:
            if edges[a].get(b) != "imp":
                edges[a][b] = kind

    for r in recs:
        rel, lang = r["rel"], r.get("lang", "")
        if r["module"] == "07_docs_and_other":
            continue
        for imp in r.get("imports", []):
            if lang in {"ts", "js", "vue", "svelte", "astro"}:
                add_edge(rel, resolve_js(imp, rel), "imp")
            elif lang == "python":
                add_edge(rel, resolve_py(imp, rel), "imp")
            elif lang in {"java", "kotlin"}:
                add_edge(rel, fqn.get(imp.lower()), "imp")
            elif lang == "php" and imp.startswith("inc:"):
                target = imp[4:].lower()
                add_edge(rel, by_rel_low.get(posixpath.normpath(posixpath.join(posixpath.dirname(rel.lower()), target)))
                         or by_rel_low.get(target.lstrip("/")), "imp")
            elif lang == "go":
                for mod_path, mod_dir in go_mods:
                    if imp == mod_path or imp.startswith(mod_path + "/"):
                        d = posixpath.normpath(posixpath.join(mod_dir, imp[len(mod_path):].lstrip("/"))).lower()
                        d = "" if d == "." else d
                        for t in go_dirs.get(d, []):
                            add_edge(rel, t, "imp")
            elif lang == "rust" and imp.startswith("mod:"):
                d = posixpath.dirname(rel.lower())
                name = imp[4:]
                add_edge(rel, by_rel_low.get(posixpath.join(d, name + ".rs")) or by_rel_low.get(posixpath.join(d, name, "mod.rs")), "imp")
            elif lang == "config" and imp.startswith("proj:"):
                add_edge(rel, by_rel_low.get(posixpath.normpath(posixpath.join(posixpath.dirname(rel.lower()), imp[5:].lower()))), "imp")
        fam = IDENT_FAMILY.get(lang)
        if fam:
            src_dir = posixpath.dirname(rel)
            for ident in r.get("idents", []):
                targets = type_index.get((fam, ident))
                if not targets:
                    continue
                if len(targets) == 1:
                    add_edge(rel, targets[0], "ref")
                else:
                    same = [t for t in targets if posixpath.dirname(t) == src_dir]
                    if len(same) == 1:
                        add_edge(rel, same[0], "ref")

    redges: dict[str, set[str]] = defaultdict(set)
    module_edges: Counter = Counter()
    for r in recs:
        r["fan_in"] = 0
        r["fan_out"] = 0
    for a, dsts in edges.items():
        by_rel[a]["fan_out"] = len(dsts)
        for b in dsts:
            redges[b].add(a)
            by_rel[b]["fan_in"] += 1
            ma, mb = by_rel[a]["module"], by_rel[b]["module"]
            if ma != mb:
                module_edges[(ma, mb)] += 1
    proj["edges"] = {a: dict(sorted(d.items())) for a, d in edges.items()}
    proj["redges"] = {b: sorted(s) for b, s in redges.items()}
    proj["module_edges"] = module_edges


def find_cycles(proj: dict[str, Any]) -> list[list[str]]:
    """Tarjan SCC over explicit import edges only (type references like entity<->entity are normal)."""
    adj = {a: sorted(b for b, k in d.items() if k == "imp") for a, d in proj["edges"].items()}
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on: set[str] = set()
    stack: list[str] = []
    out: list[list[str]] = []
    counter = 0
    for v in sorted(adj):
        if v in index:
            continue
        work = [(v, iter(adj.get(v, [])))]
        index[v] = low[v] = counter
        counter += 1
        stack.append(v)
        on.add(v)
        while work:
            node, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(adj.get(w, []))))
                    advanced = True
                    break
                if w in on:
                    low[node] = min(low[node], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1:
                    out.append(sorted(comp))
    return sorted(out, key=lambda c: (-len(c), c))


def impact_of(proj: dict[str, Any], rel: str, max_depth: int = 50) -> dict[str, int]:
    """Transitive dependents (blast radius): file -> distance."""
    seen = {rel: 0}
    q = deque([rel])
    while q:
        cur = q.popleft()
        if seen[cur] >= max_depth:
            continue
        for dep in proj["redges"].get(cur, []):
            if dep not in seen:
                seen[dep] = seen[cur] + 1
                q.append(dep)
    seen.pop(rel, None)
    return seen


# ==============================================================================
# STACK, COMMANDS, CONVENTIONS
# ==============================================================================

NODE_DEP_LABELS = [
    ("next", "Next.js"), ("react", "React"), ("@angular/core", "Angular"), ("@ionic/angular", "Ionic"), ("vue", "Vue"),
    ("nuxt", "Nuxt"), ("svelte", "Svelte"), ("@sveltejs/kit", "SvelteKit"), ("astro", "Astro"), ("react-native", "React Native"),
    ("expo", "Expo"), ("electron", "Electron"), ("three", "Three.js"), ("@react-three/fiber", "React Three Fiber"),
    ("gsap", "GSAP"), ("framer-motion", "Framer Motion"), ("typescript", "TypeScript"), ("express", "Express"),
    ("fastify", "Fastify"), ("hono", "Hono"), ("koa", "Koa"), ("@nestjs/core", "NestJS"), ("@trpc/server", "tRPC"),
    ("prisma", "Prisma"), ("@prisma/client", "Prisma"), ("drizzle-orm", "Drizzle"), ("typeorm", "TypeORM"),
    ("sequelize", "Sequelize"), ("mongoose", "MongoDB/Mongoose"), ("pg", "PostgreSQL"), ("mysql2", "MySQL"),
    ("ioredis", "Redis"), ("redis", "Redis"), ("@supabase/supabase-js", "Supabase"), ("firebase", "Firebase"),
    ("tailwindcss", "Tailwind CSS"), ("@tanstack/react-query", "TanStack Query"), ("zustand", "Zustand"),
    ("@reduxjs/toolkit", "Redux Toolkit"), ("zod", "Zod"), ("next-auth", "NextAuth"), ("@auth/core", "Auth.js"),
    ("@clerk/nextjs", "Clerk"), ("socket.io", "Socket.IO"), ("stripe", "Stripe"), ("vite", "Vite"),
]
NODE_TOOLING = [("vitest", "Vitest"), ("jest", "Jest"), ("@playwright/test", "Playwright"), ("cypress", "Cypress"),
                ("@testing-library/react", "Testing Library"), ("eslint", "ESLint"), ("prettier", "Prettier"),
                ("@biomejs/biome", "Biome"), ("husky", "Husky"), ("storybook", "Storybook")]


def detect_stack(proj: dict[str, Any]) -> dict[str, Any]:
    root: Path = proj["root"]
    recs = proj["recs"]
    stack: list[str] = []
    commands: list[str] = []
    tooling: list[str] = []
    env_tpl: list[str] = []
    env_code: set[str] = set()
    workspaces: list[str] = []
    langs: Counter = Counter()
    ts_strict = False

    def cd(rel_dir: str) -> str:
        return f"cd {rel_dir} && " if rel_dir else ""

    def read(rel: str) -> str:
        try:
            return (root / rel).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return ""

    for r in recs:
        if r.get("lang") not in {"config", "markdown", "text", ""}:
            langs[r["lang"]] += r.get("lines", 0)
        env_code.update(r.get("env", []))
    for r in sorted(recs, key=lambda x: (x["rel"].count("/"), x["rel"])):
        rel = r["rel"]
        low = rel.rsplit("/", 1)[-1].lower()
        d = posixpath.dirname(rel)
        ex = r.get("extra", {})
        if low == "package.json":
            text = read(rel)
            try:
                data = json.loads(text)
            except ValueError:
                continue
            deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
            for pkg, label in NODE_DEP_LABELS:
                if pkg in deps:
                    stack.append(label)
            for pkg, label in NODE_TOOLING:
                if pkg in deps:
                    tooling.append(label)
            pm = "npm"
            for lock, name in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun")):
                if (root / d / lock).exists() or (root / lock).exists():
                    pm = name
                    break
            tooling.append(f"pkg manager: {pm}")
            scripts = data.get("scripts", {})
            workspaces.append(f"`{d or '.'}` (Node{': ' + data['name'] if data.get('name') else ''})")
            for key in ("dev", "start", "build", "test", "lint", "typecheck", "type-check", "format", "e2e"):
                if key in scripts:
                    run = f"{pm} run {key}" if pm == "npm" and key not in {"start", "test"} else f"{pm} {key}"
                    commands.append(f"`{cd(d)}{run}` -> {scripts[key][:70]}")
        elif low in {"pom.xml", "build.gradle", "build.gradle.kts"}:
            text = read(rel).lower()
            stack.append("Java/Kotlin" if low.endswith(".kts") else "Java")
            for needle, label in (("spring-boot", "Spring Boot"), ("data-jpa", "Spring Data JPA"), ("spring-boot-starter-security", "Spring Security"),
                                  ("lombok", "Lombok"), ("postgresql", "PostgreSQL"), ("mysql", "MySQL"), ("h2database", "H2"),
                                  ("flyway", "Flyway"), ("liquibase", "Liquibase"), ("apache.poi", "Apache POI"), ("poi-ooxml", "Apache POI"),
                                  ("mapstruct", "MapStruct"), ("kafka", "Kafka"), ("mongodb", "MongoDB")):
                if needle in text:
                    stack.append(label)
            if "junit" in text or "spring-boot-starter-test" in text:
                tooling.append("JUnit")
            workspaces.append(f"`{d or '.'}` (JVM)")
            if low == "pom.xml":
                mvn = "./mvnw" if (root / d / "mvnw").exists() else "mvn"
                commands.append(f"`{cd(d)}{mvn} spring-boot:run` / `{mvn} test` / `{mvn} -q -DskipTests package`")
            else:
                gw = "./gradlew" if (root / d / "gradlew").exists() else "gradle"
                commands.append(f"`{cd(d)}{gw} bootRun` / `{gw} test` / `{gw} build`")
        elif ex.get("csproj"):
            cp = ex["csproj"]
            stack.append(".NET" + (f" ({cp['tf']})" if cp.get("tf") else ""))
            pk = " ".join(cp.get("pkgs", [])).lower()
            if cp.get("sdk", "").endswith(".Web"):
                stack.append("ASP.NET Core")
                commands.append(f"`dotnet run --project {rel}`")
            if cp.get("sdk", "").endswith(".BlazorWebAssembly") or "components.webassembly" in pk:
                stack.append("Blazor")
            for needle, label in (("entityframeworkcore", "EF Core"), ("sqlserver", "SQL Server"), ("npgsql", "PostgreSQL"),
                                  ("pomelo", "MySQL"), ("swashbuckle", "Swagger"), ("mediatr", "MediatR"), ("automapper", "AutoMapper"),
                                  ("fluentvalidation", "FluentValidation"), ("serilog", "Serilog"), ("identity", "ASP.NET Identity"),
                                  ("signalr", "SignalR"), ("dapper", "Dapper"), ("hangfire", "Hangfire"), ("closedxml", "ClosedXML"),
                                  ("epplus", "EPPlus")):
                if needle in pk:
                    stack.append(label)
            for needle, label in (("xunit", "xUnit"), ("nunit", "NUnit"), ("mstest", "MSTest"), ("moq", "Moq")):
                if needle in pk:
                    tooling.append(label)
            if "entityframeworkcore.design" in pk or "entityframeworkcore.tools" in pk:
                commands.append(f"`dotnet ef migrations add <Name> --project {rel}` / `dotnet ef database update --project {rel}`")
            workspaces.append(f"`{rel}` (.NET)")
        elif low.endswith(".sln") or low.endswith(".slnx"):
            commands.append(f"`dotnet build {rel}` / `dotnet test {rel}`")
        elif low in {"requirements.txt", "pyproject.toml", "pipfile", "setup.py"}:
            text = read(rel).lower()
            stack.append("Python")
            for needle, label in (("fastapi", "FastAPI"), ("django", "Django"), ("flask", "Flask"), ("sqlalchemy", "SQLAlchemy"),
                                  ("sqlmodel", "SQLModel"), ("pydantic", "Pydantic"), ("celery", "Celery"), ("alembic", "Alembic"),
                                  ("pandas", "pandas"), ("openpyxl", "openpyxl"), ("langchain", "LangChain"), ("openai", "OpenAI SDK"),
                                  ("anthropic", "Anthropic SDK"), ("streamlit", "Streamlit"), ("selenium", "Selenium"), ("playwright", "Playwright")):
                if needle in text:
                    stack.append(label)
            for needle, label in (("pytest", "pytest"), ("ruff", "Ruff"), ("black", "Black"), ("mypy", "mypy")):
                if needle in text:
                    tooling.append(label)
            if "[tool.poetry]" in text:
                tooling.append("pkg manager: poetry")
            elif (root / d / "uv.lock").exists():
                tooling.append("pkg manager: uv")
            if "pytest" in text:
                commands.append(f"`{cd(d)}pytest -q`")
            workspaces.append(f"`{d or '.'}` (Python)")
        elif low == "manage.py":
            commands.append(f"`{cd(d)}python manage.py runserver` / `python manage.py test` / `python manage.py makemigrations`")
        elif low == "composer.json":
            text = read(rel).lower()
            stack.append("PHP")
            if "laravel/framework" in text:
                stack.append("Laravel")
                commands.append(f"`{cd(d)}php artisan serve` / `php artisan test` / `php artisan migrate`")
            if "symfony/" in text:
                stack.append("Symfony")
                commands.append(f"`{cd(d)}symfony server:start` / `php bin/phpunit`")
            if "phpunit" in text or "pestphp" in text:
                tooling.append("PHPUnit/Pest")
            workspaces.append(f"`{d or '.'}` (PHP)")
        elif low == "go.mod":
            text = read(rel)
            stack.append("Go")
            for needle, label in (("gin-gonic", "Gin"), ("labstack/echo", "Echo"), ("go-chi", "chi"), ("gofiber", "Fiber"), ("gorm.io", "GORM")):
                if needle in text:
                    stack.append(label)
            commands.append(f"`{cd(d)}go run .` / `go test ./...` / `go vet ./...`")
            workspaces.append(f"`{d or '.'}` (Go)")
        elif low == "cargo.toml":
            text = read(rel)
            stack.append("Rust")
            for needle, label in (("axum", "Axum"), ("actix-web", "Actix Web"), ("tokio", "Tokio"), ("sqlx", "SQLx"), ("diesel", "Diesel"), ("tauri", "Tauri")):
                if needle in text:
                    stack.append(label)
            commands.append(f"`{cd(d)}cargo run` / `cargo test` / `cargo clippy`")
            workspaces.append(f"`{d or '.'}` (Rust)")
        elif low == "gemfile":
            stack.append("Ruby")
            if "rails" in read(rel):
                stack.append("Rails")
                commands.append(f"`{cd(d)}bin/rails server` / `bin/rails test`")
        elif low in {"makefile", "justfile"}:
            targets = [s["n"] for s in r.get("symbols", []) if s["k"] == "target"]
            pick = [t for t in targets if t in {"dev", "run", "start", "test", "build", "lint", "up", "migrate", "setup", "install"}]
            if pick:
                tool = "make" if low == "makefile" else "just"
                commands.append(" / ".join(f"`{cd(d)}{tool} {t}`" for t in pick[:6]))
        elif low in ENV_TEMPLATE_NAMES:
            env_tpl.extend(s["n"] for s in r.get("symbols", []) if s["k"] == "env")
        if ex.get("tsconfig", {}).get("strict"):
            ts_strict = True
        app_var = ex.get("app_var")
        if app_var:
            py_roots = sorted({posixpath.dirname(x["rel"]) for x in recs if x["rel"].rsplit("/", 1)[-1].lower()
                               in {"requirements.txt", "pyproject.toml", "pipfile", "setup.py"}}, key=len, reverse=True)
            proot = next((pr for pr in py_roots if pr and rel.startswith(pr + "/")), "")
            modpath = posixpath.splitext(rel[len(proot) + 1:] if proot else rel)[0].replace("/", ".")
            d = proot
            if app_var[1] == "FastAPI":
                commands.append(f"`{cd(d)}uvicorn {modpath}:{app_var[0]} --reload`")
            else:
                commands.append(f"`{cd(d)}flask --app {modpath} run --debug`")

    names = {r["rel"].rsplit("/", 1)[-1].lower() for r in recs}
    if any(n.startswith("dockerfile") for n in names):
        stack.append("Docker")
    if any("docker-compose" in n or n.startswith("compose.") for n in names):
        commands.append("`docker compose up --build`")
    if any(r["rel"].startswith(".github/workflows/") for r in recs):
        stack.append("GitHub Actions")
    if "php" in langs and "PHP" not in stack:
        stack.append("PHP")
        if "index.php" in names and "Laravel" not in stack and "Symfony" not in stack:
            commands.append("`php -S localhost:8000` (plain PHP)")
    if "sql" in langs:
        stack.append("SQL")
    if "python" in langs and "Python" not in stack:
        stack.append("Python")
    if ts_strict:
        tooling.append("TypeScript strict mode")
    total = sum(langs.values()) or 1
    lang_line = ", ".join(f"{k} {v * 100 // total}%" for k, v in langs.most_common(6) if v * 100 // total >= 1)
    return {
        "stack": list(dict.fromkeys(stack)) or ["General Software Project"],
        "commands": list(dict.fromkeys(commands))[:16],
        "tooling": list(dict.fromkeys(tooling)),
        "env_tpl": list(dict.fromkeys(env_tpl))[:60],
        "env_code": sorted(env_code)[:80],
        "workspaces": list(dict.fromkeys(workspaces))[:12],
        "langs": lang_line,
    }


def detect_conventions(proj: dict[str, Any], git_info: dict[str, Any]) -> list[str]:
    recs = proj["recs"]
    out: list[str] = []
    comp = [r["rel"].rsplit("/", 1)[-1] for r in recs if r["rel"].endswith((".tsx", ".jsx", ".vue", ".svelte")) and r["module"] == "01_frontend_ui"]
    comp = [c for c in comp if not c.startswith(("page.", "layout.", "index.", "route.", "loading.", "error.", "not-found."))]
    if len(comp) >= 4:
        pascal = sum(1 for c in comp if re.match(r"^[A-Z][A-Za-z0-9]+\.", c))
        kebab = sum(1 for c in comp if re.match(r"^[a-z0-9]+(-[a-z0-9]+)+\.", c))
        if pascal >= len(comp) * 0.6:
            out.append("UI component files are PascalCase (e.g. `InvoiceTable.tsx`).")
        elif kebab >= len(comp) * 0.6:
            out.append("UI component files are kebab-case (e.g. `invoice-table.tsx`).")
    tests = [r["rel"] for r in recs if r["module"] == "06_utils_scripts_tests" and re.search(r"(test|spec)", r["rel"], re.I)]
    if tests:
        colocated = sum(1 for t in tests if not re.search(r"(^|/)(tests?|__tests__|spec|e2e)/", t))
        out.append(f"Tests ({len(tests)} files) are mostly {'colocated next to sources' if colocated > len(tests) / 2 else 'in dedicated test folders'}"
                   f" — e.g. `{tests[0]}`.")
    else:
        out.append("No automated tests detected — verify changes by building/running and checking the affected flow manually.")
    if git_info.get("conventional"):
        out.append("Commits follow Conventional Commits: `feat(scope): ...`, `fix(scope): ...`, `refactor: ...`.")
    if any(r["rel"].endswith((".ts", ".tsx")) for r in recs) and any(r["rel"].endswith((".js", ".jsx")) for r in recs if r["module"] not in {"05_infra_config", "06_utils_scripts_tests"}):
        out.append("Mixed TS/JS codebase — write new code in TypeScript unless the folder is pure JS.")
    return out


def pick_exemplars(proj: dict[str, Any]) -> list[str]:
    out = []
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in proj["recs"]:
        grouped[r["module"]].append(r)
    for mod in ("01_frontend_ui", "02_api_controllers", "03_services_logic", "04_data_models_db", "06_utils_scripts_tests"):
        items = grouped.get(mod, [])
        exts = Counter(Path(r["rel"]).suffix for r in items if r.get("symbols"))
        if not exts:
            continue
        dom = exts.most_common(1)[0][0]
        cands = [r for r in items if Path(r["rel"]).suffix == dom and 25 <= r.get("lines", 0) <= 350
                 and r.get("symbols") and "generated" not in r.get("tags", [])]
        if not cands:
            continue
        best = max(cands, key=lambda r: (r.get("fan_in", 0) + min(len(r["symbols"]), 8) + (2 if r.get("purpose") else 0), -len(r["rel"]), r["rel"]))
        out.append(f"{MODULES[mod]['short']}: `{best['rel']}`")
    return out


def find_entrypoints(proj: dict[str, Any]) -> list[str]:
    names = {"main.py", "app.py", "manage.py", "wsgi.py", "asgi.py", "program.cs", "startup.cs", "main.go", "main.rs",
             "server.ts", "server.js", "index.php", "artisan", "routes.rb", "web.php", "api.php", "main.tsx", "main.ts",
             "main.jsx", "main.js", "app.tsx", "app.vue", "app.module.ts", "_app.tsx", "middleware.ts"}
    out = []
    for r in proj["recs"]:
        low = r["rel"].lower()
        fname = low.rsplit("/", 1)[-1]
        depth = low.count("/")
        hit = "entrypoint" in r.get("tags", []) or (fname in names and depth <= 3) \
            or re.search(r"(^|/)app/layout\.(t|j)sx$", low) or (fname in {"index.ts", "index.js"} and depth <= 1)
        if hit and r["module"] not in {"06_utils_scripts_tests", "07_docs_and_other"}:
            out.append(r["rel"])
    return out[:14]


# ==============================================================================
# GIT INSIGHTS
# ==============================================================================


def git_insights(root: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"commits": [], "churn": Counter(), "conventional": False}
    log = run_git(root, ["log", "-n", "60", "--no-merges", "--pretty=format:%h|%s"])
    if log:
        subjects = []
        for line in log.splitlines():
            if "|" not in line:
                continue
            sha, msg = line.split("|", 1)
            if "[skip ci]" in msg or "chore(ai-context)" in msg:
                continue
            subjects.append(msg)
            if len(info["commits"]) < 5:
                info["commits"].append(f"`{sha}` {msg.strip()[:100]}")
        if subjects:
            conv = sum(1 for s in subjects if re.match(r"^(feat|fix|chore|docs|refactor|test|perf|build|ci|style|revert)(\(.+\))?!?:", s))
            info["conventional"] = conv >= len(subjects) * 0.6
    names = run_git(root, ["log", "-n", "300", "--no-merges", "--since=180.days", "--name-only", "--pretty=format:"])
    if names:
        info["churn"] = Counter(n.strip() for n in names.splitlines() if n.strip() and not n.startswith(".ai-context/"))
    return info


# ==============================================================================
# FEATURE SLICES, API CONTRACT, ERD
# ==============================================================================

SLICE_STOP = set("""
controller controllers service services repository repositories repo repos entity entities model models dto dtos request
response req res page pages view views component components hook hooks use store stores context contexts provider providers
api apis route routes router routers handler handlers test tests spec specs impl index util utils helper helpers config configs
type types schema schemas mapper mappers validator validators interface interfaces base abstract main app application layout
layouts client server module modules factory factories exception exceptions error errors list form forms item items card cards
detail details create update delete get set new edit add by the and of to for in my data default style styles css scss global
globals root src lib libs core common shared init dao query queries command commands event events listener listeners job jobs
task tasks seed seeder seeders migration migrations mock mocks fixture fixtures story stories d js ts tsx jsx java cs py go rs
php rb kt vue svelte html md json yml yaml xml sql table tables db database public private static asset assets image images
icon icons font fonts test_ middleware middlewares guard guards auth security dashboard admin home ui lib web http rest
endpoint endpoints action actions slice slices state reducer reducers selector selectors constant constants enum enums
loading not found template templates partial partials wrapper wrappers container containers screen screens section sections
modal modals dialog dialogs button buttons input inputs table header footer sidebar nav navbar menu menus main program
startup dbcontext context extension extensions dependency injection setting settings option options properties property
spring boot net dotnet core web mvc razor blazor next react angular vue nuxt express nest fastapi django flask laravel
com org io fr ma main java kotlin src
""".split())


def compute_slices(proj: dict[str, Any], top: int = 30) -> list[dict[str, Any]]:
    token_files: dict[str, set[str]] = defaultdict(set)
    stem_hits: Counter = Counter()
    for r in proj["recs"]:
        if r["module"] in {"07_docs_and_other", "05_infra_config"}:
            continue
        parts = r["rel"].split("/")
        words = set()
        stem = parts[-1].split(".")[0]
        for w in split_words(stem) + [w for p in parts[:-1] for w in split_words(p)]:
            w = singular(w)
            if len(w) >= 3 and w not in SLICE_STOP and not w.isdigit():
                words.add(w)
        for w in words:
            token_files[w].add(r["rel"])
        for w in {singular(x) for x in split_words(stem)}:
            stem_hits[w] += 1
    by_rel = proj["by_rel"]
    slices = []
    total = len(proj["recs"]) or 1
    for w, files in token_files.items():
        mods = {by_rel[f]["module"] for f in files}
        if len(files) >= 3 and len(mods) >= 2 and stem_hits[w] >= 2 and len(files) <= max(12, total * 0.35):
            slices.append({"name": w, "files": sorted(files), "modules": sorted(mods)})
    slices.sort(key=lambda s: (-len(s["modules"]), -len(s["files"]), s["name"]))
    return slices[:top]


def link_api_contract(proj: dict[str, Any]) -> tuple[list[tuple[str, str, str, str]], list[tuple[str, str]]]:
    eps: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for r in proj["recs"]:
        for e in r.get("endpoints", []):
            if e["m"] not in {"PAGE", "MOUNT", "QUERY", "MUTATION", "SUBSCRIPTION"}:
                eps[norm_route(e["p"])].append((r["rel"], f"{e['m']} {e['p']}"))
    links, unmatched = [], []
    for r in proj["recs"]:
        for c in r.get("calls", []):
            n = norm_route(c["p"])
            hit = eps.get(n)
            mark = "="
            if not hit:
                for ep_n, lst in eps.items():
                    shorter = min(ep_n, n, key=len)
                    if len([s for s in shorter.split("/") if s and s != "{}"]) >= 1 and (ep_n.endswith(n) or n.endswith(ep_n)) and ep_n != "/":
                        hit, mark = lst, "~"
                        break
            if hit:
                for f, ep in hit[:2]:
                    links.append((r["rel"], f"{c['m']} {c['p']}", f, f"{mark} {ep}"))
            else:
                unmatched.append((f"{r['rel']}:L{c['l']}", f"{c['m']} {c['p']}"))
    return links, unmatched


def build_er_diagram(proj: dict[str, Any]) -> str:
    entities: dict[str, list[list[str]]] = {}
    display: dict[str, str] = {}
    relations: list[tuple[str, str, str]] = []

    alias: dict[str, str] = {}

    def canon(n: str) -> str:
        c = singular(re.sub(r"[^a-z0-9]", "", n.lower()))
        return alias.get(c, c)

    for r in proj["recs"]:
        for cls, table in r.get("extra", {}).get("table_name", {}).items():
            alias[canon(table)] = canon(cls)

    def add_entity(name: str, fields: list[list[str]]) -> None:
        c = canon(name)
        if not c:
            return
        if c not in display or (name[:1].isupper() and not display[c][:1].isupper()):
            display[c] = name
        if len(fields) > len(entities.get(c, [])):
            entities[c] = fields
        entities.setdefault(c, [])

    dbsets: set[str] = set()
    for r in proj["recs"]:
        dbsets.update(r.get("extra", {}).get("dbsets", []))
    for name in sorted(dbsets):
        add_entity(name, [])
    for r in proj["recs"]:
        for ent, fields in r.get("entities", {}).items():
            add_entity(ent, fields)
        for a, b, k in r.get("relations", []):
            relations.append((a, b, k))
        props = r.get("extra", {}).get("props", {})
        for cls, plist in props.items():
            if cls in dbsets or ("ef-entity" in r.get("tags", []) and cls in r.get("types", [])):
                add_entity(cls, [[t, n] for t, n in plist])
    # EF Core navigation properties
    for r in proj["recs"]:
        for cls, plist in r.get("extra", {}).get("props", {}).items():
            if canon(cls) not in entities:
                continue
            for t, n in plist:
                coll = re.match(r"(?:I?Collection|I?List|IEnumerable|HashSet|ICollection)<\s*(\w+)\s*>", t)
                base = (coll.group(1) if coll else t).rstrip("?")
                if canon(base) in entities and canon(base) != canon(cls):
                    relations.append((cls, base, "OneToMany" if coll else "ManyToOne"))
        for st, fl in r.get("extra", {}).get("go_struct_fields", {}).items():
            for t, n in fl:
                base = t.lstrip("[]*")
                if canon(base) in entities and canon(base) != canon(st):
                    relations.append((st, base, "OneToMany" if t.startswith("[]") else "ManyToOne"))
    if len(entities) < 2:
        return ""
    rel_count: Counter = Counter()
    clean_rel = []
    seen = set()
    for a, b, k in relations:
        ca, cb = canon(a), canon(b)
        if ca == cb or ca not in entities or cb not in entities or (ca, cb) in seen:
            continue
        seen.add((ca, cb))
        clean_rel.append((ca, cb, k))
        rel_count[ca] += 1
        rel_count[cb] += 1
    chosen = sorted(entities, key=lambda c: (-rel_count[c], c))[:24]
    chosen_set = set(chosen)
    lines = [f"{FENCE}mermaid", "erDiagram"]
    for c in sorted(chosen):
        lines.append(f"    {sanitize_er(display[c])} {{")
        for t, f in entities[c][:7]:
            ft = re.sub(r"[^A-Za-z0-9_]", "", t.split("<")[0])[:16] or "field"
            ff = re.sub(r"[^A-Za-z0-9_]", "_", f)
            if ff:
                lines.append(f"        {ft} {ff}")
        lines.append("    }")
    arrows = {"onetomany": "||--o{", "hasmany": "||--o{", "one-to-many": "||--o{", "has_many": "||--o{",
              "onetoone": "||--||", "one-to-one": "||--||", "hasone": "||--||", "has_one": "||--||",
              "manytomany": "}o--o{", "many-to-many": "}o--o{", "belongstomany": "}o--o{"}
    for ca, cb, k in clean_rel:
        if ca in chosen_set and cb in chosen_set:
            arrow = arrows.get(k.lower(), "}o--||")
            lines.append(f'    {sanitize_er(display[ca])} {arrow} {sanitize_er(display[cb])} : "{sanitize_mermaid(k)}"')
    if len(entities) > len(chosen):
        lines.append(f"    %% +{len(entities) - len(chosen)} more entities not drawn")
    lines.append(FENCE)
    return "\n".join(lines)


# ==============================================================================
# RENDERING
# ==============================================================================


def fmt_sym(s: dict[str, Any]) -> str:
    return f"{s['k']} `{s['n']}` :L{s['l']}"


def fmt_ep(e: dict[str, Any]) -> str:
    h = f" -> `{e['h']}`" if e.get("h") else ""
    return f"`{e['m']} {e['p']}`{h} :L{e['l']}"


def symbols_summary(r: dict[str, Any], limit: int = 10) -> str:
    syms = r.get("symbols", [])
    methods: dict[str, list[str]] = defaultdict(list)
    for s in syms:
        if s.get("p"):
            methods[s["p"]].append(s["n"])
    out = []
    for s in syms:
        if s.get("p") and s["p"] in {x["n"] for x in syms if not x.get("p")}:
            continue
        txt = fmt_sym(s)
        ms = methods.get(s["n"])
        if ms and s["k"] in TYPE_KINDS | {"impl"}:
            txt += f" ({', '.join(ms[:6])}{', ...' if len(ms) > 6 else ''})"
        out.append(txt)
        if len(out) >= limit:
            break
    rest = len([s for s in syms if not s.get("p")]) - len(out)
    if rest > 0:
        out.append(f"+{rest} more")
    return ", ".join(out)


def build_tree(paths: list[str], max_lines: int) -> str:
    tree: dict[str, Any] = {"d": {}, "f": []}
    for p in paths:
        node = tree
        parts = p.split("/")
        for part in parts[:-1]:
            node = node["d"].setdefault(part, {"d": {}, "f": []})
        node["f"].append(parts[-1])

    def count(node: dict[str, Any]) -> int:
        return len(node["f"]) + sum(count(c) for c in node["d"].values())

    def render(max_depth: int, file_cap: int) -> list[str]:
        lines = ["."]

        def rec(node: dict[str, Any], prefix: str, depth: int) -> None:
            entries: list[tuple[str, Any]] = [(k, v) for k, v in sorted(node["d"].items(), key=lambda kv: kv[0].lower())]
            files = sorted(node["f"], key=str.lower)
            shown = files[:file_cap]
            entries += [(f, None) for f in shown]
            more = len(files) - len(shown)
            for i, (name, child) in enumerate(entries):
                last = i == len(entries) - 1 and more <= 0
                conn = "└── " if last else "├── "
                if child is None:
                    lines.append(f"{prefix}{conn}{name}")
                elif depth >= max_depth:
                    lines.append(f"{prefix}{conn}{name}/ ({count(child)} files)")
                else:
                    lines.append(f"{prefix}{conn}{name}/")
                    rec(child, prefix + ("    " if last else "│   "), depth + 1)
            if more > 0:
                lines.append(f"{prefix}└── ... +{more} more files")

        rec(tree, "", 1)
        return lines

    lines: list[str] = []
    for depth, cap in ((12, 40), (6, 25), (5, 15), (4, 10), (3, 8), (2, 6), (1, 6)):
        lines = render(depth, cap)
        if len(lines) <= max_lines:
            break
    if len(lines) > max_lines:
        lines = lines[:max_lines] + ["... (tree truncated — use `outline`/`find` or the module files)"]
    return "\n".join(lines)


def build_global_mermaid(grouped: dict[str, list[dict[str, Any]]], module_edges: Counter) -> str:
    active = [m for m in MODULES if grouped.get(m)]
    lines = [f"{FENCE}mermaid", "flowchart TD"]
    for mod in active:
        loc = sum(f.get("lines", 0) for f in grouped[mod])
        lines.append(f'    M{mod[:2]}["{sanitize_mermaid(MODULES[mod]["short"])}<br/>{len(grouped[mod])} files · {loc} LOC"]')
    real = [(k, v) for k, v in module_edges.items() if k[0] in active and k[1] in active and k[0] != "07_docs_and_other"]
    if real:
        for (a, b), w in sorted(real, key=lambda kv: (-kv[1], kv[0]))[:22]:
            lines.append(f"    M{a[:2]} -->|{w}| M{b[:2]}")
    else:
        for a, b, lbl in (("01_frontend_ui", "02_api_controllers", "HTTP"), ("02_api_controllers", "03_services_logic", "invokes"),
                          ("03_services_logic", "04_data_models_db", "persists"), ("05_infra_config", "02_api_controllers", "configures")):
            if a in active and b in active:
                lines.append(f"    M{a[:2]} -.->|{lbl}| M{b[:2]}")
    lines.append(FENCE)
    return "\n".join(lines)


def build_module_mermaid(mod: str, items: list[dict[str, Any]]) -> str:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        dirs = it["rel"].split("/")[:-1]
        folder = "/".join(dirs) if len(dirs) <= 2 else f"{dirs[0]}/…/{dirs[-1]}"
        buckets[folder or "(root)"].append(it)
    if len(buckets) < 2:
        return ""
    lines = [f"{FENCE}mermaid", "flowchart LR"]
    rid = f"R{mod[:2]}"
    lines.append(f'    {rid}["{sanitize_mermaid(MODULES[mod]["short"])}"]')
    for i, (folder, files) in enumerate(sorted(buckets.items())[:14]):
        loc = sum(f.get("lines", 0) for f in files)
        lines.append(f'    {rid}_{i}["{sanitize_mermaid(folder)}<br/>{len(files)} files · {loc} LOC"]')
        lines.append(f"    {rid} --> {rid}_{i}")
    if len(buckets) > 14:
        lines.append(f'    {rid}_more["+{len(buckets) - 14} more folders"]')
        lines.append(f"    {rid} --> {rid}_more")
    lines.append(FENCE)
    return "\n".join(lines)


def is_protected(rel: str, cfg: dict[str, Any]) -> bool:
    return any(glob_match(rel, g) for g in cfg.get("protected") or [])


def project_name(root: Path, cfg: dict[str, Any]) -> str:
    """Stable name: config > git origin repo name > folder name (CI checkouts may use another folder name)."""
    if cfg.get("name"):
        return str(cfg["name"])
    url = (run_git(root, ["remote", "get-url", "origin"], timeout=5) or "").strip()
    if url:
        name = re.sub(r"\.git$", "", url.rstrip("/")).replace("\\", "/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
        if name:
            return name
    return root.resolve().name


def render_outputs(proj: dict[str, Any], git_info: dict[str, Any], max_tokens: int) -> dict[str, str]:
    recs = sorted(proj["recs"], key=lambda r: r["rel"])
    cfg = proj["cfg"]
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in recs:
        grouped[r["module"]].append(r)
    outputs: dict[str, str] = {}
    meta = detect_stack(proj)
    er = build_er_diagram(proj)
    manifest = []

    for mod, mm in MODULES.items():
        items = grouped.get(mod, [])
        if not items:
            continue
        rows = []
        for it in items:
            badges = []
            if it.get("fan_in", 0) >= 3:
                badges.append(f"HUB←{it['fan_in']}")
            badges += [t for t in it.get("tags", []) if t not in {"entrypoint"}][:3]
            if "entrypoint" in it.get("tags", []):
                badges.insert(0, "ENTRY")
            if is_protected(it["rel"], cfg):
                badges.insert(0, "PROTECTED")
            badge = f" `{' · '.join(badges)}`" if badges else ""
            purpose = f"_{md_cell(it['purpose'])}_ — " if it.get("purpose") else ""
            syms = symbols_summary(it) or "_(no symbols)_"
            deg = f"←{it.get('fan_in', 0)} →{it.get('fan_out', 0)}"
            rows.append((it, f"| `{it['rel']}`{badge} | {it.get('lines', 0)} | {deg} | {purpose}{md_cell(syms)} |"))
        chunks: list[list[tuple[dict[str, Any], str]]] = []
        cur: list[tuple[dict[str, Any], str]] = []
        cur_t = 450
        for pair in rows:
            t = est_tokens(pair[1]) + sum(est_tokens(fmt_ep(e)) for e in pair[0].get("endpoints", [])[:20])
            if cur and cur_t + t > max_tokens:
                chunks.append(cur)
                cur, cur_t = [pair], 450 + t
            else:
                cur.append(pair)
                cur_t += t
        if cur:
            chunks.append(cur)
        deps_out = Counter()
        deps_in = Counter()
        for (a, b), w in proj["module_edges"].items():
            if a == mod:
                deps_out[b] += w
            if b == mod:
                deps_in[a] += w
        dep_line = ""
        if deps_out or deps_in:
            dep_line = ("> **Depends on:** " + (", ".join(f"{MODULES[k]['short']} ({v})" for k, v in deps_out.most_common()) or "—")
                        + " | **Used by:** " + (", ".join(f"{MODULES[k]['short']} ({v})" for k, v in deps_in.most_common()) or "—"))
        total = len(chunks)
        for idx, chunk in enumerate(chunks, 1):
            suffix = f"_part{idx}" if total > 1 else ""
            label = f" (Part {idx}/{total})" if total > 1 else ""
            fname = f"modules/{mod}{suffix}.md"
            citems = [c[0] for c in chunk]
            loc = sum(i.get("lines", 0) for i in citems)
            md = [f"# {mm['title']}{label}", "",
                  f"> **Files:** `{len(citems)}` | **LOC:** `{loc}` | **Scope:** {mm['description']}"]
            if dep_line:
                md.append(dep_line)
            md.append("> Legend: `←in →out` = imported-by / imports count · `:L42` = line · `HUB` = high-impact file (run `impact` before editing).")
            md.append("")
            mer = build_module_mermaid(mod, citems)
            if mer:
                md += ["## Folder Layout", "", mer, ""]
            if mod == "04_data_models_db" and idx == 1 and er:
                md += ["## Entity-Relationship Schema (auto-detected)", "", er, ""]
            eps = [f"- `{it['rel']}`: " + ", ".join(fmt_ep(e) for e in it["endpoints"][:20]) for it in citems if it.get("endpoints")]
            if eps:
                md += ["## Routes & Endpoints", "", *eps, ""]
            md += ["## Files & Line-Indexed Signatures", "", "| File | LOC | Deps | Purpose — Key Symbols |",
                   "| :--- | ---: | :---: | :--- |", *[c[1] for c in chunk], ""]
            content = "\n".join(md)
            outputs[fname] = content
            manifest.append({"short": mm["short"] + label, "desc": mm["description"], "file": f".ai-context/{fname}",
                             "count": len(citems), "loc": loc, "tokens": est_tokens(content)})

    slices = compute_slices(proj)
    if slices:
        md = ["# Feature Slices (vertical cuts across layers)", "",
              f"> Each slice = files whose name/folder shares a domain word. Use `{CMD} slice <word>` for one slice.", ""]
        for s in slices:
            md.append(f"## `{s['name']}` — {len(s['files'])} files")
            by_mod: dict[str, list[str]] = defaultdict(list)
            for f in s["files"]:
                by_mod[proj["by_rel"][f]["module"]].append(f)
            for m in MODULES:
                if by_mod.get(m):
                    md.append(f"- **{MODULES[m]['short']}:** " + ", ".join(f"`{f}`" for f in by_mod[m]))
            md.append("")
        outputs["slices.md"] = "\n".join(md)

    # -------------------------------------------------------------- MASTER MAP
    root_name = project_name(proj["root"], cfg)
    total_loc = sum(r.get("lines", 0) for r in recs)
    md = [f"# Project Master Map — `{root_name}`", "",
          f"> **Stack:** {', '.join(meta['stack'])}",
          f"> **Scale:** `{len(recs)}` files · `{total_loc}` LOC" + (f" · **Languages:** {meta['langs']}" if meta["langs"] else ""),
          f"> Generated by AI Context Engine v{VERSION} — never edit by hand.", "",
          "## 0. How to Use This Map (agents: read this first)", "",
          f"1. Task reading list: `{CMD} brief \"<task in a few words>\"` → ranked files + line numbers.",
          f"2. Locate code: `find <Name>` · peek a file without opening it: `outline <path>` · feature across layers: `slice <word>`.",
          f"3. Before editing a shared file: `impact <path>` (blast radius). Routes: `routes [filter]`. Recent churn: `hotspots`.",
          "4. Open source files only at the line ranges you need. Never `ls -R` / repo-wide grep.", ""]

    md += ["## 1. Stack, Commands & Conventions", ""]
    if meta["workspaces"] and len(meta["workspaces"]) > 1:
        md.append("**Sub-projects:** " + ", ".join(meta["workspaces"]))
        md.append("")
    if meta["commands"]:
        md.append("**Run / build / test:**")
        md += [f"- {c}" for c in meta["commands"]]
        md.append("")
    if meta["tooling"]:
        md.append("**Tooling:** " + ", ".join(meta["tooling"]))
        md.append("")
    conv = detect_conventions(proj, git_info)
    for n in cfg.get("notes") or []:
        conv.append(str(n))
    if conv:
        md.append("**Conventions:**")
        md += [f"- {c}" for c in conv]
        md.append("")
    ex = pick_exemplars(proj)
    if ex:
        md.append("**Pattern exemplars (copy their style for new code in that layer):** " + " · ".join(ex))
        md.append("")
    prot = [g for g in cfg.get("protected") or []]
    gen = [r["rel"] for r in recs if "generated" in r.get("tags", [])][:8]
    if prot or gen:
        md.append("**Protected — ask the human before editing:** " + ", ".join(f"`{g}`" for g in prot + gen))
        md.append("")

    eps_entry = find_entrypoints(proj)
    if eps_entry:
        md += ["## 2. Entrypoints", "", *[f"- `{e}`" + (f" — {proj['by_rel'][e]['purpose']}" if proj["by_rel"][e].get("purpose") else "") for e in eps_entry], ""]

    md += ["## 3. Architecture & Module Dependencies", "",
           "> Arrows = number of resolved imports/type references between layers.", "",
           build_global_mermaid(grouped, proj["module_edges"]), ""]

    md += ["## 4. Module Index (progressive disclosure — open only the 1-2 you need)", "",
           "| Module | Scope | Files | LOC | ~Tokens | Context File |", "| :--- | :--- | ---: | ---: | ---: | :--- |"]
    for e in manifest:
        md.append(f"| **{e['short']}** | {e['desc']} | {e['count']} | {e['loc']} | {e['tokens']} | `{e['file']}` |")
    md.append("")

    if slices:
        md += ["## 5. Feature Slices (top)", "", f"> Full list: `.ai-context/slices.md`.", ""]
        for s in slices[:12]:
            mods = Counter(proj["by_rel"][f]["module"] for f in s["files"])
            md.append(f"- `{s['name']}` — {len(s['files'])} files: " + ", ".join(f"{MODULES[m]['short'].split(' /')[0]} {c}" for m, c in sorted(mods.items())))
        md.append("")

    md += ["## 6. Hotspots", ""]
    hubs = sorted([r for r in recs if r.get("fan_in", 0) > 0], key=lambda r: (-r["fan_in"], -r.get("lines", 0), r["rel"]))[:10]
    if hubs:
        md.append("**Core hubs (most depended-on — change carefully):**")
        for h in hubs:
            blast = len(impact_of(proj, h["rel"]))
            md.append(f"- `{h['rel']}` — used by **{h['fan_in']}** files, blast radius **{blast}** ({h.get('lines', 0)} LOC)")
        md.append("")
    cycles = find_cycles(proj)
    if cycles:
        md.append(f"**Circular imports ({len(cycles)}):**")
        for c in cycles[:6]:
            md.append("- " + " ↔ ".join(f"`{x}`" for x in c[:5]) + (f" (+{len(c) - 5})" if len(c) > 5 else ""))
        md.append("")
    large = sorted([r for r in recs if r["module"] != "07_docs_and_other"], key=lambda r: (-r.get("lines", 0), r["rel"]))[:6]
    if large:
        md.append("**Largest files (use `outline` + line ranges, don't read whole):** " + ", ".join(f"`{r['rel']}` ({r.get('lines', 0)})" for r in large))
        md.append("")
    todo_total = sum(len(r.get("todos", [])) for r in recs)
    if todo_total:
        md.append(f"**Open markers:** {todo_total} TODO/FIXME/HACK → `{CMD} todos`")
        md.append("")

    all_eps = [r for r in recs if r.get("endpoints")]
    if all_eps:
        md += ["## 7. Routes & Endpoints", ""]
        lines_ep = [f"- `{r['rel']}` → " + ", ".join(f"`{e['m']} {e['p']}`" for e in r["endpoints"][:5]) + (f" +{len(r['endpoints']) - 5}" if len(r["endpoints"]) > 5 else "") for r in all_eps]
        md += lines_ep[:45]
        if len(lines_ep) > 45:
            md.append(f"- _(+{len(lines_ep) - 45} more files — `{CMD} routes`)_")
        links, unmatched = link_api_contract(proj)
        if links or unmatched:
            md.append("")
            md.append(f"**API contract:** {len(links)} frontend→backend calls linked to routes" + (f", **{len(unmatched)} unmatched** (external, baseURL-prefixed, or broken):" if unmatched else "."))
            md += [f"- `{w}` calls `{c}`" for w, c in unmatched[:8]]
        md.append("")

    if meta["env_tpl"] or meta["env_code"]:
        md += ["## 8. Environment Variables (names only — values are never read)", ""]
        if meta["env_tpl"]:
            md.append("**From templates:** " + ", ".join(f"`{v}`" for v in meta["env_tpl"]))
        missing = [v for v in meta["env_code"] if v not in set(meta["env_tpl"]) and v not in {"NODE_ENV", "PORT", "CI", "HOME", "PATH"}]
        if missing:
            md.append(f"**Used in code but missing from a template:** " + ", ".join(f"`{v}`" for v in missing[:30]))
        md.append("")

    md += ["## 9. Directory Tree", "", f"{FENCE}text", build_tree([r["rel"] for r in recs], int(cfg.get("tree_max_lines") or 220)), FENCE, "",
           "---", f"_Auto-maintained by `{SCRIPT_REL}` (local hook + CI). Do not edit manually._", ""]
    outputs["00_MASTER_MAP.md"] = "\n".join(md)
    return outputs


def commit_outputs(out_dir: Path, outputs: dict[str, str]) -> tuple[int, list[str]]:
    changed = 0
    for rel, content in sorted(outputs.items()):
        if write_if_changed(out_dir / rel, content):
            changed += 1
    removed = []
    for p in sorted(out_dir.rglob("*.md")):
        relp = p.relative_to(out_dir).as_posix()
        if relp.startswith(".cache/"):
            continue
        if relp not in outputs:
            p.unlink()
            removed.append(relp)
            changed += 1
    return changed, removed


def stale_outputs(out_dir: Path, outputs: dict[str, str]) -> list[str]:
    stale = []
    for rel, content in outputs.items():
        p = out_dir / rel
        try:
            if p.read_text(encoding="utf-8") != content:
                stale.append(rel)
        except (OSError, UnicodeDecodeError):
            stale.append(rel)
    for p in out_dir.rglob("*.md"):
        relp = p.relative_to(out_dir).as_posix()
        if not relp.startswith(".cache/") and relp not in outputs:
            stale.append(relp + " (obsolete)")
    return sorted(stale)


# ==============================================================================
# QUERY COMMANDS
# ==============================================================================


def _resolve_user_path(proj: dict[str, Any], q: str) -> str | None:
    q = q.replace("\\", "/").lstrip("./")
    if q in proj["by_rel"]:
        return q
    low = q.lower()
    cands = [r for r in proj["by_rel"] if r.lower().endswith(low) or r.lower() == low]
    if not cands:
        cands = [r for r in proj["by_rel"] if low in r.lower()]
    exact = [c for c in cands if c.rsplit("/", 1)[-1].lower().split(".")[0] == low.rsplit("/", 1)[-1].split(".")[0]]
    if len(exact) == 1:
        return exact[0]
    if len(cands) == 1:
        return cands[0]
    if cands:
        print(f"Ambiguous '{q}':")
        for c in cands[:15]:
            print(f"  {c}")
        return None
    print(f"No indexed file matches '{q}'.")
    return None


def cmd_find(proj: dict[str, Any], query: str, limit: int = 40) -> None:
    q = query.lower()
    hits = []
    for r in proj["recs"]:
        for s in r.get("symbols", []):
            n = s["n"].lower()
            full = f"{s.get('p', '')}.{s['n']}".lower()
            if q == n or q == full:
                score = 0
            elif n.startswith(q):
                score = 1
            elif q in n or q in full:
                score = 2
            else:
                continue
            hits.append((score, -r.get("fan_in", 0), r["rel"], s))
        for e in r.get("endpoints", []):
            if q in e["p"].lower() or q == (e.get("h") or "").lower().rstrip("()"):
                hits.append((3, 0, r["rel"], {"k": e["m"], "n": e["p"], "l": e["l"]}))
    if not hits:
        print(f"No symbol matching '{query}'. Try a shorter name, or `brief \"{query}\"`.")
        return
    hits.sort(key=lambda h: (h[0], h[1], h[2], h[3]["l"]))
    for _, _, rel, s in hits[:limit]:
        owner = f"{s['p']}." if s.get("p") else ""
        print(f"{rel}:L{s['l']}  {s['k']} {owner}{s['n']}")
    if len(hits) > limit:
        print(f"... +{len(hits) - limit} more")


def cmd_outline(proj: dict[str, Any], q: str) -> None:
    rel = _resolve_user_path(proj, q)
    if not rel:
        return
    r = proj["by_rel"][rel]
    print(f"# {rel}  [{MODULES[r['module']]['short']}] {r.get('lines', 0)} LOC  ←{r.get('fan_in', 0)} →{r.get('fan_out', 0)}"
          + (f"  tags: {', '.join(r['tags'])}" if r.get("tags") else ""))
    if is_protected(rel, proj["cfg"]):
        print("!! PROTECTED path — ask the human before editing.")
    if r.get("purpose"):
        print(f"purpose: {r['purpose']}")
    if r.get("endpoints"):
        print("endpoints:")
        for e in r["endpoints"]:
            print(f"  L{e['l']}  {e['m']} {e['p']}" + (f" -> {e['h']}" if e.get("h") else ""))
    if r.get("symbols"):
        print("symbols:")
        for s in r["symbols"]:
            indent = "    " if s.get("p") else "  "
            print(f"{indent}L{s['l']}  {s['k']} {s['n']}")
    if r.get("calls"):
        print("calls API: " + ", ".join(f"{c['m']} {c['p']} (L{c['l']})" for c in r["calls"][:12]))
    deps = proj["edges"].get(rel, {})
    if deps:
        print("imports (internal): " + ", ".join(sorted(deps)[:25]))
    users = proj["redges"].get(rel, [])
    if users:
        print(f"used by ({len(users)}): " + ", ".join(users[:25]) + (" ..." if len(users) > 25 else ""))
    if r.get("todos"):
        print("todos: " + " | ".join(f"L{l} {t}" for l, t in r["todos"][:6]))


def cmd_deps(proj: dict[str, Any], q: str, reverse: bool) -> None:
    rel = _resolve_user_path(proj, q)
    if not rel:
        return
    items = proj["redges"].get(rel, []) if reverse else sorted(proj["edges"].get(rel, {}).items())
    label = "used by" if reverse else "depends on"
    print(f"{rel} {label} {len(items)} file(s):")
    for it in items:
        if reverse:
            print(f"  {it}")
        else:
            print(f"  {it[0]}  ({'import' if it[1] == 'imp' else 'type ref'})")


def cmd_impact(proj: dict[str, Any], q: str) -> None:
    rel = _resolve_user_path(proj, q)
    if not rel:
        return
    imp = impact_of(proj, rel)
    if not imp:
        print(f"{rel}: no internal dependents — safe to change locally.")
        return
    print(f"Blast radius of {rel}: {len(imp)} file(s)")
    by_d: dict[int, list[str]] = defaultdict(list)
    for f, d in imp.items():
        by_d[d].append(f)
    for d in sorted(by_d):
        fs = sorted(by_d[d])
        print(f"  depth {d} ({len(fs)}): " + ", ".join(fs[:30]) + (" ..." if len(fs) > 30 else ""))
    tests = [f for f in imp if proj["by_rel"][f]["module"] == "06_utils_scripts_tests" and re.search(r"test|spec", f, re.I)]
    if tests:
        print("  tests to run: " + ", ".join(sorted(tests)[:15]))


def cmd_routes(proj: dict[str, Any], filt: str) -> None:
    links, unmatched = link_api_contract(proj)
    callers: dict[tuple[str, str], list[str]] = defaultdict(list)
    for caller, _call, f, ep in links:
        callers[(f, ep.split(" ", 1)[1])].append(caller)
    f_low = (filt or "").lower()
    n = 0
    for r in sorted(proj["recs"], key=lambda x: x["rel"]):
        for e in r.get("endpoints", []):
            line = f"{e['m']:<7} {e['p']}"
            if f_low and f_low not in line.lower() and f_low not in r["rel"].lower():
                continue
            n += 1
            who = callers.get((r["rel"], f"{e['m']} {e['p']}"), [])
            print(f"{line:<55} {r['rel']}:L{e['l']}" + (f" -> {e['h']}" if e.get("h") else "") + (f"  <= {', '.join(sorted(set(who))[:4])}" if who else ""))
    if not n:
        print("No routes found" + (f" matching '{filt}'." if filt else "."))
    if unmatched and not filt:
        print(f"\nUnmatched frontend calls ({len(unmatched)}):")
        for w, c in unmatched[:20]:
            print(f"  {c:<45} {w}")


def cmd_slice(proj: dict[str, Any], word: str) -> None:
    w = singular(strip_accents(word.lower()))
    files = [r for r in proj["recs"] if w in {singular(x) for x in split_words(r["rel"])}
             or any(w in {singular(x) for x in split_words(s["n"])} for s in r.get("symbols", []) if not s.get("p"))]
    if not files:
        print(f"No files for slice '{word}'.")
        return
    by_mod: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in files:
        by_mod[r["module"]].append(r)
    print(f"Slice '{w}': {len(files)} files")
    for m in MODULES:
        if by_mod.get(m):
            print(f"[{MODULES[m]['short']}]")
            for r in sorted(by_mod[m], key=lambda x: x["rel"]):
                key = [s for s in r.get("symbols", []) if w in s["n"].lower()][:3] or r.get("symbols", [])[:2]
                print(f"  {r['rel']}  " + ", ".join(f"L{s['l']} {s['n']}" for s in key))


def cmd_todos(proj: dict[str, Any]) -> None:
    n = 0
    for r in sorted(proj["recs"], key=lambda x: x["rel"]):
        for l, t in r.get("todos", []):
            print(f"{r['rel']}:L{l}  {t}")
            n += 1
    if not n:
        print("No TODO/FIXME/HACK markers.")


BRIEF_STOP = set("""a an the to in on at for of and or with from into by is are be it this that these those as please
le la les un une des de du et ou pour dans sur avec par au aux est sont ce cette qui que mon ma mes notre
l d w f b dyal dial fi had li bach""".split())


def cmd_brief(proj: dict[str, Any], task: str, limit: int = 12) -> None:
    q_words = [singular(w) for w in split_words(task) if w not in BRIEF_STOP and len(w) > 1]
    q_words = list(dict.fromkeys(q_words))
    if not q_words:
        print("Describe the task with a few concrete words (feature, entity, page, endpoint...).")
        return
    recs = [r for r in proj["recs"] if "generated" not in r.get("tags", [])]
    want_docs = any(w in {"doc", "readme", "documentation"} for w in q_words)
    want_tests = any(w in {"test", "spec", "e2e"} for w in q_words)
    feats: dict[str, dict[str, set[str]]] = {}
    df: Counter = Counter()
    for r in recs:
        f = {
            "path": word_set(r["rel"]),
            "sym": set().union(*[word_set(s["n"]) for s in r.get("symbols", [])]) if r.get("symbols") else set(),
            "purp": word_set(r.get("purpose", "")),
            "ep": set().union(*[word_set(e["p"] + " " + (e.get("h") or "")) for e in r.get("endpoints", [])]) if r.get("endpoints") else set(),
        }
        feats[r["rel"]] = f
        for w in set().union(*f.values()):
            df[w] += 1
    n = len(recs) or 1

    def idf(w: str) -> float:
        return math.log(1 + n / (1 + df.get(w, 0)))

    scores = []
    for r in recs:
        f = feats[r["rel"]]
        s = 0.0
        why = []
        for w in q_words:
            wt = idf(w)
            local = 0.0
            for key, weight in (("path", 3.0), ("sym", 2.0), ("ep", 2.0), ("purp", 1.0)):
                if w in f[key]:
                    local += weight
                elif len(w) >= 4 and any(x.startswith(w) or (len(x) >= 4 and w.startswith(x)) for x in f[key]):
                    local += weight * 0.5
            if local:
                why.append(w)
            s += wt * local
        if not s:
            continue
        coverage = len(why) / len(q_words)
        s *= 0.5 + coverage
        s *= 1 + 0.08 * math.log1p(r.get("fan_in", 0))
        if r["module"] == "07_docs_and_other" and not want_docs:
            s *= 0.3
        if r["module"] == "06_utils_scripts_tests" and re.search(r"test|spec", r["rel"], re.I) and not want_tests:
            s *= 0.5
        if r["module"] == "05_infra_config":
            s *= 0.5
        scores.append((s, r, why))
    if not scores:
        print(f"Nothing matched {q_words}. Try domain words that appear in file/class names, or read .ai-context/00_MASTER_MAP.md §4.")
        return
    scores.sort(key=lambda x: (-x[0], x[1]["rel"]))
    top = scores[:limit]
    print(f'# Brief for: "{task}"  (keywords: {", ".join(q_words)})')
    print("Read in this order; open only the listed line ranges, stop when you have enough:\n")
    top_rels = set()
    for i, (s, r, why) in enumerate(top, 1):
        top_rels.add(r["rel"])
        flags = []
        if r.get("fan_in", 0) >= 3:
            flags.append(f"HUB←{r['fan_in']}: run impact before editing")
        if is_protected(r["rel"], proj["cfg"]):
            flags.append("PROTECTED")
        print(f"{i:>2}. {r['rel']}  [{MODULES[r['module']]['short']}, {r.get('lines', 0)} LOC]  match: {', '.join(why)}" + (f"  ({'; '.join(flags)})" if flags else ""))
        if r.get("purpose"):
            print(f"    {r['purpose']}")
        rel_syms = [x for x in r.get("symbols", []) if word_set(x["n"]) & set(why)] or r.get("symbols", [])[:3]
        eps = [e for e in r.get("endpoints", []) if word_set(e["p"]) & set(why)][:3]
        bits = [f"L{x['l']} {x['k']} {x.get('p', '') + '.' if x.get('p') else ''}{x['n']}" for x in rel_syms[:4]]
        bits += [f"L{e['l']} {e['m']} {e['p']}" for e in eps[:2]]
        if bits:
            print("    " + " · ".join(bits))
    related: Counter = Counter()
    for _, r, _ in top[:6]:
        for d in list(proj["edges"].get(r["rel"], {})) + list(proj["redges"].get(r["rel"], [])):
            if d not in top_rels and proj["by_rel"][d]["module"] != "07_docs_and_other":
                related[d] += 1
    if related:
        print("\nConnected files (1 hop from the top hits — check if your change ripples):")
        for d, c in sorted(related.items(), key=lambda kv: (-kv[1], kv[0]))[:8]:
            print(f"  - {d}  [{MODULES[proj['by_rel'][d]['module']]['short']}]")
    mods = Counter(r["module"] for _, r, _ in top[:8])
    print("\nModule context files worth skimming: " + ", ".join(f".ai-context/modules/{m}.md" for m, _ in mods.most_common(2)))
    meta = detect_stack(proj)
    verify = [c for c in meta["commands"] if re.search(r"test|lint|build|typecheck|vet|check", c)]
    if verify:
        print("Verify with: " + " | ".join(verify[:3]))


# ==============================================================================
# BOOTSTRAP (agent rules, Claude Code hooks/commands, Antigravity, CI)
# ==============================================================================

MARK_START = "<!-- ai-context:start — managed by scripts/generate_ai_context.py; edits inside this block are overwritten -->"
MARK_END = "<!-- ai-context:end -->"

PROTOCOL = f"""# AI Agent Operating Manual

This repo ships a pre-computed, always-fresh map of itself in `.ai-context/` and a zero-dependency query CLI.
Use them instead of exploring blindly: it is faster and costs a fraction of the tokens.
(Windows: replace `python3` with `python`.)

## 1. Orient — max 2 steps
1. Read `.ai-context/00_MASTER_MAP.md` (stack, commands, conventions, entrypoints, architecture, modules, hotspots, routes, tree).
2. Run `{CMD} brief "<task in a few words>"` → ranked files with exact line numbers for THIS task.

## 2. Navigate surgically
- Do NOT run `ls -R`, `find .`, `tree`, repo-wide `grep`, or open whole large files "to get a feel".
- Symbol → location: `{CMD} find <Name>`
- File card without opening it: `{CMD} outline <path>` (purpose, symbols + lines, imports, dependents). Then read only the needed line range.
- Feature across layers (UI → API → service → DB): `{CMD} slice <word>`
- Endpoints + which frontend files call them: `{CMD} routes [filter]`
- Use grep only for string literals / config values the index does not cover.

## 3. Change safely
- Before editing a `HUB` file or anything others import: `{CMD} impact <path>`; keep its public API compatible or update every dependent listed.
- Copy the structure of the "pattern exemplar" for that layer (master map §1) instead of inventing a new style.
- Never edit "Protected" paths (master map §1) without asking the human first.
- Minimal, scoped diffs: no drive-by refactors, renames or reformatting of untouched code.
- Never read, print, create or commit real secrets (`.env`, keys, credentials). New env vars go into the template (e.g. `.env.example`) with a placeholder.
- No new dependency unless the task needs it; use the package manager shown in §1.

## 4. Before saying "done"
- Run the build / test / lint commands from master map §1 that cover what you touched; fix what you broke.
- If you added, moved, renamed or deleted files, run `{CMD}` so the map stays true (CI also refreshes it on push).
- Commit messages: follow the convention in §1.
- Final message: files changed, how you verified, and anything you could not verify.

## 5. `.ai-context/` is generated — never edit it by hand.
"""

HUMAN_NOTES = """
## Project Notes (human-maintained — the generator never touches this section)
- Business rules, gotchas and "don't touch X because Y" go here. Keep it short: agents read it on every task.
"""

CLAUDE_EXTRA = f"""@AGENTS.md

## Claude Code specifics
- The map refreshes automatically at session start (SessionStart hook in `.claude/settings.json`).
- `/brief <task>` runs the task router; prefer the query CLI over broad Glob/Grep/Explore to locate code.
"""

GEMINI_EXTRA = """@AGENTS.md
"""

CURSOR_HEADER = """---
description: Project map & token-efficient navigation protocol
alwaysApply: true
---
"""

ANTIGRAVITY_WORKFLOW = f"""---
description: Refresh the AI context map and get a reading list for the current task
---
1. Run `{CMD}` to refresh `.ai-context/`.
2. Run `{CMD} brief "<the current task>"` and read only the files/line ranges it lists.
3. Before editing any HUB file, run `{CMD} impact <path>`.
"""

CLAUDE_BRIEF_CMD = f"""---
description: Ranked reading list (files + line numbers) for a task, from the project map
argument-hint: <task description>
allowed-tools: Bash(python3 {SCRIPT_REL}:*), Bash(python {SCRIPT_REL}:*)
---
Run `{CMD} brief "$ARGUMENTS"`, then read only the files and line ranges needed, then do the task: $ARGUMENTS
"""

WORKFLOW_YAML = f"""name: AI Context Map

on:
  push:
    branches: [main, master, develop]
    paths-ignore:
      - ".ai-context/**"
  workflow_dispatch:

permissions:
  contents: write

concurrency:
  group: ai-context-${{{{ github.ref }}}}
  cancel-in-progress: true

jobs:
  refresh:
    runs-on: ubuntu-latest
    if: >-
      github.actor != 'github-actions[bot]' &&
      !contains(github.event.head_commit.message, '[skip ci]')
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 300

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Generate AI context map
        run: python3 {SCRIPT_REL} --no-cache --tracked-only

      - name: Commit & push if changed
        run: |
          if [ -n "$(git status --porcelain .ai-context)" ]; then
            git config user.name "github-actions[bot]"
            git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
            git add .ai-context
            git commit -m "chore(ai-context): refresh project map [skip ci]"
            git pull --rebase --autostash origin "${{GITHUB_REF_NAME}}"
            git push origin "HEAD:${{GITHUB_REF_NAME}}"
          else
            echo "Map already up to date."
          fi
"""

GIT_HOOK = f"""#!/bin/sh
# ai-context: refresh .ai-context/ before every commit (you or any AI agent),
# so the map is always pushed together with the code. Never blocks a commit.
ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || exit 0
cd "$ROOT" || exit 0
[ -f {SCRIPT_REL} ] || exit 0
for PY in python3 python py; do
  if command -v "$PY" >/dev/null 2>&1 && "$PY" -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >/dev/null 2>&1; then
    "$PY" {SCRIPT_REL} --quiet --tracked-only && git add .ai-context
    break
  fi
done
exit 0
"""
HOOKS_DIR = ".githooks"


def setup_hooks_path(root: Path) -> str:
    """Point git at the versioned .githooks/ folder (unless the repo already uses another hooks folder)."""
    if not (root / ".git").exists():
        return "no .git folder — run `git init` then re-run install to enable the commit hook"
    cur = (run_git(root, ["config", "--get", "core.hooksPath"]) or "").strip()
    if cur and cur.rstrip("/") != HOOKS_DIR:
        return (f"core.hooksPath is already `{cur}` (e.g. husky) — add this line to its pre-commit hook: "
                f"`python3 {SCRIPT_REL} --quiet && git add .ai-context`")
    if not cur:
        run_git(root, ["config", "core.hooksPath", HOOKS_DIR])
    return "ok"


def upsert_block(path: Path, block: str, header: str = "", extra_tail: str = "") -> bool:
    managed = f"{MARK_START}\n{block.strip()}\n{MARK_END}"
    key = "<!-- ai-context:start"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if key not in text and "AI Agent Navigation & Token-Efficiency Protocol" in text:
            text = ""  # file written by v2 of this tool: replace it entirely
            path.write_text("", encoding="utf-8")
        if not text.strip():
            return write_if_changed(path, header + managed + "\n" + extra_tail)
        if key in text and MARK_END in text:
            start = text.index(key)
            end = text.index(MARK_END) + len(MARK_END)
            new = text[:start] + managed + text[end:]
        elif header and text.startswith(header):
            new = header + managed + "\n\n" + text[len(header):].lstrip("\n")
        else:
            new = header + managed + "\n\n" + text
    else:
        new = header + managed + "\n" + extra_tail
    return write_if_changed(path, new)


def merge_claude_settings(path: Path) -> bool:
    data: dict[str, Any] = {}
    if path.exists():
        try:
            data = load_jsonc(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print(f"[WARN] {path} is not valid JSON — skipped (add the SessionStart hook manually).")
            return False
    hooks = data.setdefault("hooks", {})
    ss = hooks.setdefault("SessionStart", [])
    cmd = (f'cd "$CLAUDE_PROJECT_DIR" && (git config --get core.hooksPath >/dev/null 2>&1 || git config core.hooksPath {HOOKS_DIR} 2>/dev/null); '
           f'(python3 {SCRIPT_REL} --quiet --hint || python {SCRIPT_REL} --quiet --hint) 2>/dev/null || true')
    entry = {"hooks": [{"type": "command", "command": cmd, "timeout": 120}]}
    ours = [i for i, h in enumerate(ss) if "generate_ai_context.py" in json.dumps(h)]
    if ours:
        ss[ours[0]] = entry
    else:
        ss.append(entry)
    perms = data.setdefault("permissions", {})
    allow = perms.setdefault("allow", [])
    for rule in (f"Bash(python3 {SCRIPT_REL}:*)", f"Bash(python {SCRIPT_REL}:*)"):
        if rule not in allow:
            allow.append(rule)
    return write_if_changed(path, json.dumps(data, indent=2) + "\n")


def cmd_bootstrap(root: Path, agents: set[str], workflow: bool, hooks: bool, git_hook: bool) -> list[str]:
    written: list[str] = []

    def mark(p: Path, changed: bool) -> None:
        if changed:
            written.append(p.relative_to(root).as_posix())

    me = Path(__file__).resolve()
    target = root / SCRIPT_REL
    if me != target.resolve():
        target.parent.mkdir(parents=True, exist_ok=True)
        mark(target, write_if_changed(target, me.read_text(encoding="utf-8")))

    p = root / "AGENTS.md"
    mark(p, upsert_block(p, PROTOCOL, extra_tail=HUMAN_NOTES))
    if "claude" in agents:
        p = root / "CLAUDE.md"
        mark(p, upsert_block(p, CLAUDE_EXTRA))
        if hooks:
            p = root / ".claude" / "settings.json"
            mark(p, merge_claude_settings(p))
            p = root / ".claude" / "commands" / "brief.md"
            mark(p, write_if_changed(p, CLAUDE_BRIEF_CMD))
    if "gemini" in agents:
        p = root / "GEMINI.md"
        mark(p, upsert_block(p, GEMINI_EXTRA))
    if "antigravity" in agents:
        p = root / ".agent" / "rules" / "ai-context.md"
        mark(p, upsert_block(p, PROTOCOL))
        p = root / ".agent" / "workflows" / "refresh-context.md"
        mark(p, write_if_changed(p, ANTIGRAVITY_WORKFLOW))
    if "cursor" in agents:
        p = root / ".cursor" / "rules" / "ai-context.mdc"
        mark(p, upsert_block(p, PROTOCOL, header=CURSOR_HEADER))
    if "copilot" in agents:
        p = root / ".github" / "copilot-instructions.md"
        mark(p, upsert_block(p, PROTOCOL))
    if workflow:
        old = root / ".github" / "workflows" / "update-ai-context.yml"
        p = old if old.exists() else root / ".github" / "workflows" / "ai-context.yml"
        mark(p, write_if_changed(p, WORKFLOW_YAML))
    if git_hook:
        p = root / HOOKS_DIR / "pre-commit"
        if not p.exists() or "ai-context" in p.read_text(encoding="utf-8", errors="ignore"):
            mark(p, write_if_changed(p, GIT_HOOK))
            ga = root / HOOKS_DIR / ".gitattributes"
            mark(ga, write_if_changed(ga, "* text eol=lf\n"))  # Windows autocrlf must not break the sh hook
            try:
                os.chmod(p, 0o755)
            except OSError:
                pass
            run_git(root, ["update-index", "--chmod=+x", f"{HOOKS_DIR}/pre-commit"])
            status = setup_hooks_path(root)
            if status != "ok":
                print(f"[WARN] {status}")
        else:
            print(f"[WARN] {HOOKS_DIR}/pre-commit exists and is not ours — add: python3 {SCRIPT_REL} --quiet && git add .ai-context")
    cfg = root / CONFIG_FILE
    if not cfg.exists():
        sample = {"ignore": [], "modules": {}, "protected": [], "notes": [], "max_tokens_per_module": DEFAULT_MAX_TOKENS, "tree_max_lines": 220}
        mark(cfg, write_if_changed(cfg, json.dumps(sample, indent=2) + "\n"))
    return written


# ==============================================================================
# MAIN
# ==============================================================================

COMMANDS = {"gen", "check", "brief", "find", "outline", "deps", "usedby", "impact", "routes", "slice", "todos", "watch",
            "bootstrap", "install", "stats", "hotspots"}


def find_root(arg: str | None) -> Path:
    if arg:
        return Path(arg).resolve()
    top = run_git(Path.cwd(), ["rev-parse", "--show-toplevel"], timeout=5)
    if top and top.strip():
        return Path(top.strip()).resolve()
    here = Path(__file__).resolve().parent
    if here.name == "scripts" and (here.parent / ".git").exists():
        return here.parent
    return Path.cwd().resolve()


def generate(root: Path, out_dir: Path, cfg: dict[str, Any], args: argparse.Namespace, check: bool = False) -> int:
    t0 = time.time()
    proj = scan_project(root, out_dir, cfg, use_cache=not args.no_cache, tracked_only=getattr(args, "tracked_only", False))
    git_info = git_insights(root)
    max_tokens = args.max_tokens or int(cfg.get("max_tokens_per_module") or DEFAULT_MAX_TOKENS)
    outputs = render_outputs(proj, git_info, max_tokens)
    if check:
        stale = stale_outputs(out_dir, outputs)
        if stale:
            print("[STALE] .ai-context is out of date: " + ", ".join(stale))
            print(f"        run: {CMD}")
            return 1
        print("[OK] .ai-context is up to date.")
        return 0
    changed, removed = commit_outputs(out_dir, outputs)
    if not args.quiet:
        total_tok = sum(est_tokens(c) for c in outputs.values())
        master_tok = est_tokens(outputs["00_MASTER_MAP.md"])
        print(f"[OK] {len(proj['recs'])} files indexed in {time.time() - t0:.2f}s "
              f"(cache hits {proj['cache_hits']}) -> {len(outputs)} context files, {changed} changed"
              + (f", {len(removed)} removed" if removed else ""))
        print(f"     master map ~{master_tok} tokens · all context ~{total_tok} tokens")
        for name in sorted(outputs):
            print(f"     - .ai-context/{name} (~{est_tokens(outputs[name])} tok)")
    if args.hint:
        print(f"[ai-context] Project map refreshed. Read .ai-context/00_MASTER_MAP.md first, then run: {CMD} brief \"<task>\"")
    return 0


def main() -> int:
    try:
        import signal
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # quiet `| head` on POSIX
    except (ImportError, AttributeError, ValueError):
        pass
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    argv = sys.argv[1:]
    if argv and not argv[0].startswith("-") and argv[0] not in COMMANDS:
        print(f"Unknown command '{argv[0]}'. Commands: {', '.join(sorted(COMMANDS))}")
        return 2

    def add_common(p: argparse.ArgumentParser, suppress: bool) -> None:
        d = (lambda v: argparse.SUPPRESS) if suppress else (lambda v: v)
        p.add_argument("--root", default=d(None), help="Project root (default: git toplevel or cwd)")
        p.add_argument("--out", default=d(".ai-context"), help="Output dir relative to root")
        p.add_argument("--max-tokens", type=int, default=d(0), help="Max est. tokens per module file before splitting")
        p.add_argument("--no-cache", action="store_true", default=d(False), help="Re-parse every file")
        p.add_argument("--quiet", action="store_true", default=d(False))
        p.add_argument("--hint", action="store_true", default=d(False), help="Print a one-line reminder (for agent session hooks)")
        p.add_argument("--tracked-only", action="store_true", default=d(False), help="Index only files known to git (used by the commit hook and CI)")
        p.add_argument("--bootstrap", action="store_true", default=d(False), help="(v2 compat) run bootstrap, then generate")
        p.add_argument("--force-bootstrap", action="store_true", default=d(False), help="(v2 compat) same as --bootstrap")

    common = argparse.ArgumentParser(add_help=False)
    add_common(common, suppress=True)
    ap = argparse.ArgumentParser(prog="generate_ai_context.py", description=f"AI Context Engine v{VERSION} (default command: gen)")
    add_common(ap, suppress=False)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("gen", parents=[common], help="(default) generate/refresh .ai-context")
    sub.add_parser("check", parents=[common], help="exit 1 if .ai-context is stale (CI)")
    b = sub.add_parser("brief", parents=[common], help="ranked reading list for a task")
    b.add_argument("task", nargs="+")
    f = sub.add_parser("find", parents=[common], help="find a symbol / route")
    f.add_argument("name")
    for name in ("outline", "deps", "usedby", "impact"):
        p = sub.add_parser(name, parents=[common])
        p.add_argument("path")
    r = sub.add_parser("routes", parents=[common], help="list endpoints (+ frontend callers)")
    r.add_argument("filter", nargs="?", default="")
    s = sub.add_parser("slice", parents=[common], help="files of one feature across layers")
    s.add_argument("word")
    sub.add_parser("todos", parents=[common])
    sub.add_parser("stats", parents=[common])
    w = sub.add_parser("watch", parents=[common], help="regenerate on change")
    w.add_argument("--interval", type=float, default=2.0)
    sub.add_parser("hotspots", parents=[common], help="recent commits + files edited most (from git)")
    for name, hlp in (("install", "install everything into a project: install <path-to-project>"),
                      ("bootstrap", "same as install, for the current/--root project")):
        bs = sub.add_parser(name, parents=[common], help=hlp)
        bs.add_argument("path", nargs="?" if name == "bootstrap" else None, default=None, help="project folder")
        bs.add_argument("--agents", default="claude,gemini,antigravity",
                        help="comma list: claude,gemini,antigravity,cursor,copilot or 'all' (AGENTS.md is always written)")
        bs.add_argument("--no-workflow", action="store_true", help="skip the GitHub Action")
        bs.add_argument("--no-hooks", action="store_true", help="skip .claude/settings.json hook + /brief command")
        bs.add_argument("--no-git-hook", action="store_true", help="skip the versioned pre-commit hook (.githooks/)")
        bs.add_argument("--git-hook", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    if getattr(args, "path", None) and args.cmd in {"install", "bootstrap"}:
        target = Path(args.path).expanduser().resolve()
        if not target.is_dir():
            print(f"[ERROR] Not a folder: {target}")
            return 2
        args.root = str(target)
    root = find_root(args.root)
    out_dir = root / args.out
    cfg = load_config(root)
    cmd = args.cmd or "gen"

    if cmd in {"bootstrap", "install"} or (cmd == "gen" and (args.bootstrap or args.force_bootstrap)):
        agents_arg = getattr(args, "agents", "claude,gemini,antigravity")
        agents = {"claude", "gemini", "antigravity", "cursor", "copilot"} if agents_arg == "all" else {a.strip() for a in agents_arg.split(",")}
        print(f"[..] Installing AI Context Engine v{VERSION} into {root}")
        written = cmd_bootstrap(root, agents, not getattr(args, "no_workflow", False), not getattr(args, "no_hooks", False),
                                not getattr(args, "no_git_hook", False))
        print("[OK] Written: " + (", ".join(written) if written else "everything already in place"))
        cfg = load_config(root)
        rc = generate(root, out_dir, cfg, args)
        if rc == 0:
            print()
            print("Next step — commit & push once, then it maintains itself:")
            print(f'  cd "{root}"')
            print('  git add -A && git commit -m "chore: add AI context map" && git push')
            print("From now on: every commit (you or an agent) refreshes .ai-context via .githooks/pre-commit,")
            print("and the GitHub Action re-checks on every push to main/master/develop.")
        return rc
    if cmd == "gen":
        return generate(root, out_dir, cfg, args)
    if cmd == "check":
        args.no_cache = True
        return generate(root, out_dir, cfg, args, check=True)
    if cmd == "watch":
        print(f"[watch] polling every {args.interval}s — Ctrl+C to stop")
        last = None
        try:
            while True:
                sig = []
                for rel in discover_files(root, cfg):
                    try:
                        st = os.stat(root / rel)
                        sig.append((rel, st.st_size, st.st_mtime_ns))
                    except OSError:
                        pass
                if sig != last:
                    generate(root, out_dir, cfg, args)
                    last = sig
                time.sleep(args.interval)
        except KeyboardInterrupt:
            return 0

    proj = scan_project(root, out_dir, cfg, use_cache=not args.no_cache)
    if cmd == "brief":
        cmd_brief(proj, " ".join(args.task))
    elif cmd == "find":
        cmd_find(proj, args.name)
    elif cmd == "outline":
        cmd_outline(proj, args.path)
    elif cmd == "deps":
        cmd_deps(proj, args.path, reverse=False)
    elif cmd == "usedby":
        cmd_deps(proj, args.path, reverse=True)
    elif cmd == "impact":
        cmd_impact(proj, args.path)
    elif cmd == "routes":
        cmd_routes(proj, args.filter)
    elif cmd == "slice":
        cmd_slice(proj, args.word)
    elif cmd == "todos":
        cmd_todos(proj)
    elif cmd == "hotspots":
        gi = git_insights(root)
        if gi["commits"]:
            print("Recent commits:")
            for c in gi["commits"]:
                print(f"  {c.replace('`', '')}")
        risky = []
        for rel, c in (gi["churn"] or Counter()).items():
            r = proj["by_rel"].get(rel)
            if r and r["module"] not in {"07_docs_and_other"}:
                risky.append((c * (1 + r.get("fan_in", 0)), c, rel, r.get("fan_in", 0)))
        risky.sort(key=lambda x: (-x[0], x[2]))
        if risky:
            print("Change-risk (edits in last 180 days × dependents):")
            for _, c, rel, fi in risky[:15]:
                print(f"  {rel}  — {c} edits, used by {fi}")
        if not gi["commits"] and not risky:
            print("No git history available.")
    elif cmd == "stats":
        mods = Counter(r["module"] for r in proj["recs"])
        langs = Counter(r.get("lang") for r in proj["recs"])
        edges = sum(len(d) for d in proj["edges"].values())
        print(f"files {len(proj['recs'])} · internal edges {edges} · cache hits {proj['cache_hits']}")
        print("modules: " + ", ".join(f"{k} {v}" for k, v in sorted(mods.items())))
        print("langs: " + ", ".join(f"{k} {v}" for k, v in langs.most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
