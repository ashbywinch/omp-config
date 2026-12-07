---
name: scaffold-language-layers
description: |
  The per-stack toolchain layers for skill://new-repo-scaffold — Python
  (uv/ruff/pytest), JS/TS (npm/vitest/eslint), Rust (cargo/clippy/rustfmt),
  other — materialized into a new repo's docs/coding-standards.md copy. The generic rules live in the General
  layer of skill://new-repo-scaffold and the standards docs; each layer fills
  in the toolchain implementation of those rules for one stack.
---

## Language layers

Every language layer fills in the toolchain for the **generic rules** — it never
creates a rule with no generic equivalent. The generic rules are in the General
layer of `skill://new-repo-scaffold` and in the standards docs; the language
layer is the toolchain implementation of those rules for one stack. The pattern
each layer covers:
runtime pin (CI + local same version), lint + formatter wired into make
(§1, §1b), **type checker configured and gated** (§1), test runner + coverage
wired into make test/coverage (§1), fast commit hooks with **lint + typecheck
+ secrets scan** (§4), semantic-type library choices (quantities, Money —
the generic rules are in the global standard), repo self-checks (§3b:
docs links + architecture layers), and materialization of the layer's
conventions into the repo's `docs/coding-standards.md` copy. A new language
layer is complete only when every generic rule has its toolchain filled in —
and every toolchain-specific rule it introduces points back at a generic
equivalent.

### Python (books_to_anki, chat-workflow, energy_envelope, houses)

- **Web servers default to FastAPI + uvicorn** (houses; the Loft moved in
  2026-08-06). The framework owns request parsing — query decoding,
  cookies, JSON bodies, redirects — which a hand-rolled HTTP server
  reimplements wrong one at a time (the auth bug class: a percent-encoded
  query param, a `session=`-prefixed cookie header, a JSON body). If the
  app has any HTTP surface beyond `make serve` for static files, that
  surface is FastAPI. Tests exercise the real HTTP stack (uvicorn on an
  ephemeral port, or the framework's TestClient) so the framework's
  decode/cookie/redirect behavior is covered — unit tests of the flow
  logic miss it.
- Toolchain: **uv** (`uv sync`), `.python-version` pinned to the **current stable** at scaffold time — find it via `uv python list` (cross-check python.org); never guess from training data, never a beta. Pin the newest stable the project's critical deps support (books_to_anki pins `==3.9.*` for spacy — the cautionary tale). Metadata `requires-python` is `>=X.Y` unbounded; ruff `target-version` tracks the pin. `make deps` is `uv sync`: it builds `.venv` from the pin and rebuilds it when the pin moves. Never hand-roll venv creation or add a version check — uv refuses a pin below `requires-python` itself, with the fix in its message. CI installs uv and Python, the latter from the same file (`python-version-file: .python-version`).
- **ruff** (lint + format): `select = ["E","F","I","UP","B","SIM","N"]`, `line-length = 120`, `quote-style = "double"`. The scaffold does NOT carry `ignore = ["UP046","UP047"]` (PEP 695 type-parameter syntax). If a new repo hits a real reflection incompatibility, fix the reflection, don't ignore the rule.
- **pytest**: `testpaths = ["tests"]`, tests mirror package layout; `pytest-cov` for coverage. Default for everything — fixtures, `parametrize`, plugins. Deviation is justified only for eval/API harnesses that need module-level discovery with a custom runner: chat-workflow runs `python -m unittest discover tests/evals/` under a timeout wrapper for exactly that. That's a niche — before choosing unittest, check whether a thin wrapper around pytest gives the same control.
- **Semantic types, the library choices** (the generic rules are in the global standard — `docs/coding-standards.md`): **pint** for quantities (`pint.Quantity`, never bare `float`/`int` for distances, durations, speeds), and a **Money type with currency** for money (houses uses `money.Money`; never bare `float`, never bare `Decimal` in signatures). Houses' conventions: turn numeric literals into quantities by *multiplying by a one-unit `Quantity` constant* (`KM = 1.0 * ureg.km; radius = 4.0 * KM`), never by calling the `Quantity` constructor with a literal unit string; define the constants once per package from a single `UnitRegistry` (pint forbids mixing registries); wire formats stay unit-named bare numbers (pint has no JSON representation).
- **Materialization.** These Python conventions — the library choices above, the ruff/pyrefly gates, pytest conventions, the three-LSP standard, the flat layout — are appended to the repo's `docs/coding-standards.md` as a "Python conventions" section when scaffolding. The review bot reads only `repo_context_files`; a toolchain rule that stays only in this skill is invisible to review (a fresh repo would pass review while violating the semantic-type rules).
- Layout: flat package at repo root `<pkg>/` (newer repos) with `[tool.setuptools.packages.find] include = ["<pkg>*"]`; use `src/` layout only when distributing on PyPI (books_to_anki — it forces `pip install -e .` before tests, catching packaging bugs). Flat is the converged house style for internal tools. A CLI needs `<pkg>/__main__.py` — the run target (`python -m <pkg>`) fails with "No module named <pkg>.__main__" without it.
- **CLI: Typer** (the chat-workflow choice) when the repo exposes operational commands. Add `typer` to dependencies, expose `[project.scripts] <tool> = "<pkg>.cli:app"`, and make every operation a `@app.command()`; `--help` is then the command index. `python -m <pkg>` calls the same app for the `run` target. Do **not** put tool subcommands in the Makefile or a hand-kept command list in README — the CLI's help is the source. A library or service with no operational commands needs no CLI.
- Type checker: **pyrefly** — the only accepted type checker. **Decision
  (2026-08-26): pyrefly alone** — one checker to configure, gate, and
  support; previously "recommended" with basedpyright/mypy alternatives
  (legacy repos keep what they have). Gated via `make typecheck` inside
  `make test`; ~15x faster on real code than the alternatives with
  comparable strictness.

  **pyrefly config — standalone `pyrefly.toml` uses TOP-LEVEL keys, no `[pyrefly]` wrapper.** The `[pyrefly]` header belongs in pyproject.toml's `[tool.pyrefly]`; in a standalone pyrefly.toml it is silently IGNORED (the file is parsed as already-pyrefly — a `[pyrefly]` section shows a "Extra keys found in config: pyrefly" warning and preset + errors do nothing). Correct standalone shape:
  ```toml
  preset = "default"
  [errors]
  missing-override-decorator = true   # default-off; enable deliberately
  missing-super-call = true
  ```
  Presets: `default` ≈ basedpyright's `standard`. `strict`/`all` may produce IDENTICAL error sets (their extra codes don't trigger on a given codebase — verify, don't assume). `--check-all` is the real strictness jump (~13x errors, mostly unannotated-internals noise like `bad-function-definition`) — not a sane gate. Enable strictness via the `[errors]` table instead: `missing-override-decorator` (every override must carry `@override` — a real correctness guard for structurally-typed frameworks like a DAG node base class) and `missing-super-call` (`__init__` must call `super().__init__()`). Both are default-off; enabling them + baselining adds real findings.

  **The baseline lock is YOURS to build — pyrefly's built-in baseline is one-way.** Pyrefly's `baseline` suppresses errors that match it but NEVER flags a stale entry (an error the code no longer produces) — the exact regression that broke houses' CI: a code fix removed a diagnostic without refreshing the baseline, and the stale entry passed silently (exit 0, "0 errors (N suppressed)"). basedpyright's lock mode (the reference behavior this wrapper replicates) fails on drift in BOTH directions (new error OR stale baseline) — that property is why the gate matters. Restore it with a small wrapper — **working file: `examples/python/scripts/pyrefly-lock.py`** (copy + `make typecheck`/`typecheck-update-baseline` targets from `examples/python/Makefile`):
  - run `pyrefly check --output-format json` WITHOUT a baseline (the JSON has `{"errors": [{path, line, column, name, …}]}` — want every error, suppressed or not)
  - diff against the committed `.pyrefly-baseline.json` by `(path, line, column, name)`:
    - current-not-in-baseline → fail `NEW error(s)`
    - baseline-not-in-current → fail `STALE baseline entry — run update-baseline`
    - identical → exit 0
  - `update-baseline` writes the committed contract (sorted by path/line/column for diff-friendliness)
  Error keys are the same schema pyrefly's own baseline uses, so the wrapper's output is directly reusable. Wire `check` into `make typecheck` and a `typecheck-update-baseline` target; the pre-push hook runs `make check` (see General §1).


  **Bringing an existing repo into house shape** (not greenfield): bare `dict` annotations fail the strict checkers — use `dict[str, Any]`; pytest fixture params need explicit annotations (`tmp_path: Path`); DI fakes must SUBCLASS the real classes — plain `cast` fails with `reportInvalidCast` when the types don't overlap.

- **Three-LSP standard** (Python, all repos): three language servers run side
  by side in the editor — **ruff** (lint: undefined names F821, unused
  imports, formatting, import sorting), **pyrefly** (type checking), and
  **lucidlint** (the house gate-findings linter). Each owns one job and
  none re-implements another's. Name diagnostics partition by class:
  never-defined names are ruff F821's (pyrefly's `unknown-name` is OFF in
  the sample config), while possibly-unbound-across-flows is pyrefly's
  `unbound-name` — ruff does not cover that class — so each class shows
  exactly one diagnostic, from the right server, at the moment of typing.
  The standard is only real when the harness starts the servers. OpenCode
  disables LSP unless `lsp` is set (an omitted key means no servers at all;
  an object also enables the built-ins), and omp reads its own config — a
  repo that states the standard in `docs/coding-standards.md` and configures
  neither silently runs none. Name the repo's own binaries in the harness
  config so the editor runs the versions the gate runs:

  ```json
  "lsp": {
    "pyright": { "disabled": true },
    "ruff": { "command": [".venv/bin/ruff", "server"], "extensions": [".py"] },
    "pyrefly": { "command": [".venv/bin/pyrefly", "lsp"], "extensions": [".py"] },
    "lucidlint": { "command": [".tools/lucidlint/bin/lucidlint", "--lsp"], "extensions": [".py"] },
    "marksman": { "command": ["marksman"], "extensions": [".md"] }
  }
  ```

  Disable the built-in `pyright` or it re-reports pyrefly's class. Marksman
  is the Markdown server: outside the Python partition, inside the same
  block. Relative commands resolve from the workspace root. The editor's
  lucidlint and the gate must name one release — point the editor at the
  repo's pinned `.tools/lucidlint/`, and treat a global install as the
  fallback for repos that pin nothing. Verify with a diagnostics request on a
  file carrying one deliberate finding per language; a config that names a
  server is not proof it started.
- **lucidlint gate, no baseline** (working file: `examples/python/Makefile`).
  lucidlint is a **self-contained release bundle, not a pip dependency**.
  `make install-lucidlint` downloads the pinned release and verifies its
  version marker against the SHA256, so a stale `.tools/lucidlint/` cannot
  gate-keep an old rule set. `make lucidlint` runs it. Add both to `setup`,
  `check`, and `test`; gitignore `.tools/`. **Never commit a `lucidlint.json` baseline** —
  every finding is work to do. A rule the house standard intentionally
  permits gets a documented `.lucidlint.toml` config ignore with a why a
  reviewer can check (the standard's suppression rule), never a debt ledger.
  The gate runs the same pinned binary in CI and locally.
- Dev deps in PEP 735 `[dependency-groups] dev`: pytest, pytest-cov, ruff, **pyrefly**, and **archunitpython** for the architecture-layer self-check (§3b). `uv sync` installs them by default. No plain-pip support, so extras (`[project.optional-dependencies]`) are not used. Never split deps across both mechanisms — chat-workflow does, which is a smell. **Working file: `examples/python/pyproject.toml`** — copy it, edit the CHANGE points.
- Git hooks: **raw `scripts/pre-commit` + `scripts/pre-push`** (working
  files: `examples/python/scripts/pre-commit` + `examples/python/scripts/pre-push`),
  installed by `make install-hooks` (via `make setup`). The pre-commit hook
  runs `make lint-check` + a gitleaks secrets scan on the staged diff; the
  pre-push hook runs `make check` — the exact gate CI runs — so hook and CI
  can never drift; check targets depend on `deps`, never `install-hooks`
  (the pre-push deadlock). Fast checks only, never a test hook.
  `.gitleaksignore` whitelists intentional test fixtures (kilocode's
  pattern). Gitleaks is a one-time install (`go install
  github.com/gitleaks/gitleaks/v8@latest` or brew); the hook fails loudly
  when it is missing, so the secrets scan never silently disappears. (A
  repo that prefers the pre-commit framework can wire
  ruff/pyrefly/gitleaks through `facebook/pyrefly-pre-commit` instead —
  pitfall: the hook's `include` scope silently turns OFF checking outside
  the include — but the shipped example is one mechanism: raw scripts.)

**Working file: `examples/python/pyproject.toml`** — copy it, edit the CHANGE points. The critical bits, with the reasoning (also in the file's comments):

- `[tool.ruff.lint] select = ["E","F","I","UP","B","SIM","N"]`, `line-length = 120`, quote-style double. **No `ignore` list** — don't cargo-cult chat-workflow/energy_envelope's UP046/UP047 skip (a reflection constraint there, not a general practice).
- `[tool.pyrefly]` (or standalone `pyrefly.toml` — top-level keys, no `[pyrefly]` wrapper): `preset = "default"` + the two default-off `[errors]` rules (`missing-override-decorator`, `missing-super-call`) and `unknown-name = false` (three-LSP: ruff owns F821). The baseline lock lives in `scripts/pyrefly-lock.py` (see the type-checker bullet) — pyrefly's OWN baseline is one-way and misses stale entries.

### JS/TS (side-by-side, houses/frontend, kilocode)

Template: `skill://scaffold-language-layers/examples/js/Makefile` — the one-shots, `install-hooks`
(which fails when husky did not set `core.hooksPath`), `merge-markers`, `workflows` (the
`.github/` parse + placeholder guard — language-agnostic, in every layer), the `check` composition, and `deps` prerequisites on every check target so `make test` works on a fresh clone.

- **Script names, coverage reporters, TS flags and the eslint/prettier ordering are files, not prose:**
  `skill://scaffold-language-layers/examples/js/` ships `package.json` (scripts mirroring the make
  targets), `vitest.config.ts` (istanbul + clover + the coverage thresholds), `tsconfig.json` (strict
  plus the three no-* flags), `eslint.config.js` (prettier last) and `.nvmrc`. Copy them; do not
  re-derive them from this list.
- Choose, don't assume: vitest over jest unless the repo already runs jest; oxlint `typeAware: true`
  only where the repo wants speed over plugin coverage (kilocode); a Vue repo gates types with
  `vue-tsc -b` inside `build` and uses solution-style project references for mixed configs.
- Node pinned in CI (`actions/setup-node@v4`, `node-version: 22.x`, `cache: npm`) AND locally via `.nvmrc` containing the same version — local dev must match CI (no repo does this yet; side-by-side/houses pin CI only, kilocode pins bun via `packageManager`). `engines` in package.json is an optional extra.
- Dev server scheme (vite, houses 2026-08): **plain HTTP by default — do NOT set `server.https`** unless you have a trusted cert. Vite's `server.https` REPLACES http on the port (it doesn't add https): every http bookmark/URL then gets `ERR_EMPTY_RESPONSE` (browser connects, vite doesn't speak HTTP, connection closed). For phone access via a hostname like `*.sslip.io`, keep `server.allowedHosts` for the wildcard and serve plain http — a phone browser in HTTPS-First mode tries https, sees a plain-http server, and falls back to http (the designed behavior); if it hard-fails, that's the browser's "Always use secure connections" setting, not the app. Real trusted HTTPS for the dev box means a reverse proxy (Caddy/nginx), not a self-signed cert in vite.
- Releases (monorepos): `.changeset` with restricted access, baseBranch main (kilocode).
- One-shot install: `install: setup tools`, where `tools` provisions anything the repo's own scripts
  need into gitignored `.tools/` — a pinned-interpreter venv for a maintainer script (secrets,
  releases), a CLI fetched into `.tools/bin`. Nothing calls the system interpreter; `uv` bootstraps
  into `.tools/bin` when absent so CI needs no extra step. An ad-hoc environment outside the repo
  leaves no reproducible command behind.
- husky must be a declared `devDependencies` entry, not only a `"prepare": "husky"` script: without the
  dependency npm installs nothing, `core.hooksPath` stays unset, and every push is ungated while the
  tree looks guarded. Prove it: `git config core.hooksPath` after a clean install, then block a staged
  lint error.
- Git hooks: husky pre-commit running lint + typecheck + **gitleaks** (kilocode's pre-push adds a toolchain-version check against `packageManager`). Fast checks only.
- **Materialization.** These JS/TS conventions — vitest/istanbul, the eslint/oxlint + prettier setup, `strict: true` + `vue-tsc` gate, the Node pin — are appended to the repo's `docs/coding-standards.md` as a "JS/TS conventions" section when scaffolding. The review bot reads only `repo_context_files`; a toolchain rule that stays only in this skill is invisible to review.

### Rust (build-tools — the house's reference Rust repo)

- **Toolchain pin: `rust-toolchain.toml`** — the Rust analog of
  `.python-version`/`.nvmrc`: CI (`dtolnay/rust-toolchain@stable`, which
  reads the file) and local rustup use the SAME exact channel. Pin the
  current stable at scaffold time (`rustc --version` — never guess from
  training data). **Working file: `examples/rust/rust-toolchain.toml`** —
  components `clippy`, `rustfmt`, and `llvm-tools` (the last is what
  `cargo llvm-cov` needs). The exact pin also makes clippy deterministic,
  which is why the lint gate needs no baseline lock (the generic rule's
  baseline exists for checkers whose diagnostics drift across environments;
  a pinned toolchain does not — state that reasoning in the Makefile).
- **Lint + format: `cargo fmt` (rustfmt) + `cargo clippy --all-targets --
  -D warnings`** — the formatter is rustfmt with `max_width = 120`
  (matching the house `.editorconfig` 120 — the "max_line_length must
  match the formatter" rule); one formatter per artifact (§1b — generated
  code is excluded via rustfmt.toml `ignore` or owned by its generator,
  never re-formatted). The anti-fragile rule maps to clippy: an
  `#[allow(...)]` carries a reason comment, mirroring `# type: ignore`.
  **Working files: `examples/rust/rustfmt.toml`**.
- **The type gate: `cargo check --all-targets`** (the borrow checker IS the
  type checker — rustc's errors are deterministic for the pinned toolchain,
  so the gate needs no error-count baseline; it is a bare gate by
  construction). Wired into `make test` before the tests, like the Python
  typecheck target.
- **Test + coverage: `cargo test`; `cargo llvm-cov --cobertura --output-path
  cobertura.xml`** (tarpaulin is the fallback; llvm-cov is the modern default).
  CI consumes `cobertura.xml` with the same `irongut/CodeCoverageSummary`
  action (it reads Cobertura format) — fail below floor, track the goal.
- **CI: the Rust workflow variant (`examples/rust/.github/workflows/ci.yml`)** —
  `dtolnay/rust-toolchain@stable` (reads the pin — never a separate
  toolchain-install line that can drift) + `taiki-e/install-action` for
  `cargo-llvm-cov`; steps are exactly make targets.
- **.gitignore: `target/` + `cobertura.xml`** — `cargo build` writes
  `target/`, `make coverage` writes `cobertura.xml`; both belong in the
  repo's `.gitignore` (the general layer's §4 set covers the Python/JS
  artifacts — reference it rather than restate the pattern list).
- **Git hooks: raw `scripts/pre-commit` + `scripts/pre-push`** — the same
  mechanism as Python (they delegate to make, so hook and CI can't drift);
  the watch scope is `*.rs Cargo.toml Cargo.lock rust-toolchain.toml
  rustfmt.toml` (a toolchain change alters the clippy diagnostic set).
  Gitleaks on any staged change, failing loudly when missing.
- **Semantic types, Rust-native** (the generic rules are in the global
  standard): newtype wrappers over primitives are the default (`struct
  Meters(f64)` + derive — the "types over primitives" rule IS the Rust
  idiom); quantities via newtypes with unit-named types, or the `uom`
  crate when real unit arithmetic is needed; a Money newtype (never bare
  float — the generic Money rule). Units in the type name, conversions at
  the boundary.
- **Repo self-checks (§3b)**: the docs-links check ships as a std-only
  `#[test]` (walk `docs/**/*.md` + `AGENTS.md`, resolve relative markdown
  links, fail on a target that doesn't exist — the houses pattern, no
  deps); the architecture-layer check is a std-only `#[test]` that reads
  `src/**/*.rs` and asserts the forbidden `use` paths are absent per layer
  (the archunitpython intent, Rust-native: the module system plus a
  source-scan test — no house Rust archunit exists yet, and the vacuous-
  pass trap from `skill://archunitpython-glob-rules` applies to any glob-
  based variant, so assert on exact paths).
- **Materialization.** These Rust conventions — the toolchain pin, the
  clippy `-D warnings` + rustfmt 120 gates, `cargo check` as the type gate,
  llvm-cov coverage, newtype semantics, the self-check tests — are appended
  to the repo's `docs/coding-standards.md` as a "Rust conventions" section
  when scaffolding. The review bot reads only `repo_context_files`; a
  toolchain rule that stays only in this skill is invisible to review.

### Other languages

- Apply the general layer verbatim; only the toolchain lines in the Makefile change. cv (LaTeX) is the pattern: Makefile with a real dependency graph (`sample.pdf: sample.tex resume.cls` → `lualatex -halt-on-error`), `install`/`uninstall` targets to `~/.local/bin`, `make` = build + smoke test.
- Services: docker-compose with layered files for optional stacks (core `docker-compose.yml` + optional overlay), per-service Dockerfile, shared `env_file`, version-tagged images (spark-local-env).
