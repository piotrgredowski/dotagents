# Global Model Routing & Token-Saving Playbook (T3 Code Subagents)

## 1. Scope & Core Principle

- **T3 Code only:** Apply this playbook **only** when running inside **T3 Code** (where `orchestrator_capabilities` and `delegate_task` are available). Ignore this file in all other harnesses, IDEs, or CLIs.
- **Subagents only:** All provider pools, Role IDs (T1–T6), effort/thinking overrides, quota rules, and communication rules in this file apply exclusively to subagents delegated from the T3 main thread. Do not use this file to select or change the main thread model. Pass `target.providerInstanceId`, `target.model`, and `target.options` to `delegate_task`, or use a native subagent when staying on the main thread's provider with inherited settings.

Balance subagent work across independent provider pools so tight subscription limits (`Claude Pro`, `OpenAI Plus`) last longer.

- **Reserve constrained subagent roles (`SOLVER_MAX`, `ARCHITECT`, `AUDITOR`) strictly for very complex, high-risk tasks or escalations after lower tiers stall:** Never use `T1` or `T2` for routine planning, standard specs, or ordinary diff reviews. Route routine planning to `PLANNER` (or the main thread) and routine coding, debugging, and reviews to `T3–T6`.
- **Feed curated briefs, never raw repo tours:** Run `RESEARCHER` first when needed and pass a tight brief to planning, coding, or audit subagents. The main thread can scan directly.
- **Offload routine execution:** Route routine subagent tasks (coding, research, standard reviews, and boilerplate) to `T3–T6` roles (zero sensitive data on free/contributor pools).

---

## 2. Providers & Role Registry (Single Source of Truth)

> Edit provider guardrails in **Section 2.1** and model/option mappings in **Section 2.2** only. Sections **3–5** reference Role IDs, never raw provider or model strings. `Provider`, `Model`, and `Default Options` map to T3 Code `delegate_task` fields (`target.providerInstanceId`, `target.model`, `target.options`), verified via `orchestrator_capabilities`.

### 2.1 Provider Pools & Guardrails

| Provider | Pool | Guardrails & Quota Notes |
|---|---|---|
| `antigravity` | Antigravity | Subagent fallback pool. Use only the models listed in the Role Registry. |
| `codex` | OpenAI Plus (tight $20 quota) | Avoid `xhigh`, `max`, and `ultra`. Never use `SOLVER_MAX` for routine planning ($8.00 / $40.00 per 1M vs. $2.00 / $10.00 for `AUDITOR`). `AUDITOR` is strictly for very complex/high-risk audits, reviews, and critical debugging; use `CODER_MEDIUM_FALLBACK_1` for standard Codex coding/reviews when Codex is needed. |
| `claudeAgent` | Claude Pro (tight $20 quota) | Avoid `ultrathink` and `ultracode: true` unless genuinely needed. `ARCHITECT` is strictly for very complex architecture, irreversible/high-risk specs, and critical debugging — never simple or standard planning. Keep `ARCHITECT` at `effort: medium` unless the module is truly large. |
| `acpRegistry_glm_agent` | GLM Coding Lite | Defaults to `thought_level: max`. Always pass an explicit `thought_level` (`low`, `medium`, or `high`; `xhigh` only for budget critical-bug fallback). |
| `opencode` | OpenCode Go | `opencode-go/*` models use the OpenCode provider and mirror spare `$20` OpenAI and Claude rate-limit windows. `openai-codex/*` shares OpenAI account quota (does not spare OpenAI Plus). Do **not** use `opencode-go/deepseek-v4-pro`. Free/contributor models carry the hard zero-sensitive-data rule. |
| `acpRegistry_mistral_vibe` | Free / Mistral Vibe ($0) | **Hard Security Rule:** NEVER send secrets, credentials, API keys, PII, customer data, or proprietary/confidential business logic or code. |

### 2.2 Role Registry

**Naming & ordering convention:**
1. The main thread is outside this registry. `T1` (strongest) down to `T6` (weakest / $0) are subagent roles delegated from it.
2. Primary roles use functional names (`SOLVER_MAX`, `ARCHITECT`, `AUDITOR`, `PLANNER`, `RESEARCHER`) and the coding ladder `CODER_HIGH` → `CODER_MEDIUM` → `CODER_LOW` → `CODER_MICRO` → `CODER_FREE`.
3. Fallbacks appear directly under their primary role as `<ROLE>_FALLBACK` (or `<ROLE>_FALLBACK_1`, `<ROLE>_FALLBACK_2` in preference order).

| Tier | Role | Kind | Provider | Model | Default Options | Role Scope & Notes |
|---|---|---|---|---|---|---|
| T1 · Peak / Blocker | `SOLVER_MAX` | Primary | `codex` | `gpt-6.2-astra` | `reasoningEffort: high` | Hardest blockers only; last resort after T2 stalls, very high quota burn. |
| T2 · Very Complex Only | `ARCHITECT` | Primary | `claudeAgent` | `claude-opus-5-5` | `effort: medium` (`high` on huge modules / critical bugs) | **Very complex tasks only** — major multi-module architecture, irreversible/high-risk specs, critical debugging after lower tiers stall. |
| T2 · Very Complex Only | `ARCHITECT_FALLBACK` | Fallback (rate limit) | `antigravity` | `claude-opus-5-5` | default | Rate-limit fallback for `ARCHITECT` under Antigravity pool. |
| T2 · Very Complex Only | `AUDITOR` | Primary | `codex` | `gpt-6.2-sol` | `reasoningEffort: medium \| high` | **Very complex tasks only** — high-risk spec audits, complex/high-risk cross-provider diff reviews, and critical debugging after lower tiers stall. |
| T3 · Planning & Hard Coding | `PLANNER` | Primary | `antigravity` | `gemini-4-neon` | `thought_level: high` | Primary subagent planner and spec writer for standard and medium-to-large features (saves tight quotas). |
| T3 · Planning & Hard Coding | `CODER_HIGH` | Primary | `claudeAgent` | `claude-sonnet-5-5` | `effort: medium \| high` (`ultracode: true` only if needed) | Hard features, high-precision UI/architecture escalation, and medium/high cross-provider reviews. |
| T3 · Planning & Hard Coding | `CODER_HIGH_FALLBACK` | Fallback (rate limit) | `antigravity` | `claude-sonnet-5-5` | default | Rate-limit fallback for `CODER_HIGH` under Antigravity pool. |
| T4 · Medium Coding & Standard Review | `CODER_MEDIUM` | Primary | `acpRegistry_glm_agent` | `glm-5.4` | `thought_level: medium \| high` (`xhigh` budget critical-bug only) | Primary simple/medium coder, routine cross-provider reviews, review fixes, first-line hard-bug attempt. |
| T4 · Medium Coding & Standard Review | `CODER_MEDIUM_FALLBACK_1` | Fallback / Overflow (direct quota) | `codex` | `gpt-6.1-terra` | `reasoningEffort: medium \| high` | Standard Codex medium coder and standard cross-provider spec/diff reviewer (consumes tight quota, half the cost of `AUDITOR`). |
| T4 · Medium Coding & Standard Review | `CODER_MEDIUM_FALLBACK_2` | Fallback / Overflow (mirror) | `opencode` | `opencode-go/gpt-6-luna` | `variant: medium \| high` | Mirror-pool fallback for medium coding, simple fan-out, lightweight cross-provider reviews, and review fixes (spares tight quota). |
| T5 · Research & Light | `RESEARCHER` | Primary | `opencode` | `opencode-go/deepseek-v4.1-flash` | `variant: low \| high` | Pre-planning repo context/briefs, light fan-out, routine review fixes. |
| T5 · Research & Light | `CODER_LOW` | Primary (mirror) | `opencode` | `opencode-go/claude-haiku-5-5` | default | Lightweight simple fan-out/overflow via mirror pool. |
| T5 · Research & Light | `CODER_LOW_FALLBACK` | Fallback (direct quota) | `claudeAgent` | `claude-haiku-5-5` | default | Direct-pool fallback for `CODER_LOW` (consumes tight quota). |
| T5 · Research & Light | `CODER_MICRO` | Primary | `acpRegistry_glm_agent` | `glm-5.3-flash` | `thought_level: low \| high` | Very simple tasks (lowest-cost paid tier). |
| T6 · Free ($0) | `CODER_FREE` | Primary | `acpRegistry_mistral_vibe` | `zai-glm-5-3-flash-vibe-free` | default | $0 trivial tasks, simple docs, boilerplate. **Zero sensitive data.** |
| T6 · Free ($0) | `CODER_FREE_FALLBACK` | Fallback | `opencode` | `opencode-go/iceman-contributor-free` | default | $0 fallback for `CODER_FREE`. **Zero sensitive data.** |

---

## 3. Subagent Routing by Task Type

### 3.0 Escalation Gate for T2 (`ARCHITECT`, `AUDITOR`) and T1 (`SOLVER_MAX`)
Default to the main thread or `T3–T6`. Invoke `ARCHITECT` or `AUDITOR` **only** when at least one gate condition holds:
1. **High architectural blast radius:** Cross-cutting multi-module redesign, core domain/state architecture, or irreversible database/API contract changes.
2. **High failure cost:** Auth/security boundaries, billing/payments, destructive/complex data migrations, or subtle concurrency/race-condition logic.
3. **Proven stall on lower tiers:** `PLANNER`, `CODER_MEDIUM`, `CODER_MEDIUM_FALLBACK_1`, or `CODER_HIGH` already tried and failed or gave conflicting results.
4. **Explicit user request:** The user explicitly requests `ARCHITECT`, `AUDITOR` (or their underlying flagship models), or a deep T2 plan, audit, or review.

**Never invoke `ARCHITECT` or `AUDITOR` for:** single-module features, standard CRUD, routine UI components, boilerplate, unit tests, straightforward refactors, small-to-medium bug fixes, or routine diff reviews.

### 3.1 Repository Context & Research (Pre-Planning)
- **Primary:** `RESEARCHER` (`low` or `high`).
- **Fallback:** The main thread can scan directly.
- **Behavior:** Scan the codebase with a research subagent and return a short brief (exact file paths, relevant symbols, existing patterns, and constraints) before invoking a planning or specification subagent.

### 3.2 Planning & Writing Specifications (PRD / RFC / Plan)
- **Small / straightforward tasks:** The main thread plans directly (no planning subagent).
- **Standard & medium-to-large plans / specs:** **Primary** `PLANNER` (`high`); **fallback** `CODER_HIGH` (`medium`) or `CODER_MEDIUM` (`high`).
- **Very complex / high-risk architecture & multi-module specs only (passes Section 3.0 gate):** `ARCHITECT` (`medium`; escalate to `high` only on huge modules); rate-limit fallback `ARCHITECT_FALLBACK`.
- **Avoid for planning:** Never use `SOLVER_MAX` for planning.

### 3.3 Specification Audit ("Second Pair of Eyes")
- **Small / routine specs:** Skip subagent audit (the main thread self-checks).
- **Standard / medium specs (when a second look helps):** Cross-provider `CODER_MEDIUM_FALLBACK_1` (`medium`), `CODER_MEDIUM` (`high`), or `CODER_HIGH` (`medium`).
- **Very complex / high-risk specs only (passes Section 3.0 gate):** `AUDITOR` (`medium` or `high`, chosen by the orchestrator based on scope and risk); fallback `CODER_HIGH` (`high`).
- **Input rule:** Pass only the generated specification and essential context, never the full repository.

### 3.4 Simple Features (CRUD, Small UI, Endpoints, Tests, Small Fixes)
- **Primary pool:**
  - **Standard simple tasks:** `CODER_MEDIUM` (`medium` or `high`).
  - **Very simple tasks:** `CODER_MICRO` (`low` or `high`).
- **Secondary pool (parallel fan-out or overflow):**
  - `RESEARCHER`
  - `CODER_MEDIUM_FALLBACK_2` (mirror pool; prefer over `CODER_MEDIUM_FALLBACK_1` when sparing tight quota)
  - `CODER_LOW` (prefer over `CODER_LOW_FALLBACK` when sparing tight quota)
- **Zero-cost / Free pool (trivial tasks, simple docs, boilerplate only):**
  - **Primary:** `CODER_FREE`
  - **Fallback:** `CODER_FREE_FALLBACK`
  - **Hard Security Rule:** NEVER send sensitive data (secrets, credentials, API keys, PII, customer data, or proprietary/confidential business logic or code) to free or contributor subagent roles.
- Never invoke `T2` or `T1` roles here.

### 3.5 Medium Features (Multi-File, Moderate Logic)
Start from a clear step-by-step plan so the subagent does not guess architecture. Never invoke `T2` or `T1` roles here.
- **First line:** `CODER_MEDIUM` (`high`) or `CODER_MEDIUM_FALLBACK_1` (`medium` or `high`); use `CODER_MEDIUM_FALLBACK_2` (`medium` or `high`) when sparing tight quota.
- **Escalation (high UI or architectural precision needed):** `CODER_HIGH` (`medium` or `high`).

### 3.6 Hard Features, Critical Logic & Heavy Debugging
- **Decompose first (mandatory):** Always split hard features into smaller, bounded tasks before invoking high-cost subagent roles.
- **Hard implementation:** `CODER_HIGH` (`high`; enable `ultracode: true` only when genuinely needed; rate-limit fallback `CODER_HIGH_FALLBACK`).
- **First-line hard debugging:** Try `CODER_MEDIUM` (`high` or `xhigh`), `CODER_MEDIUM_FALLBACK_1` (`high`), or `CODER_HIGH` (`high`) first when scope is localized.
- **Critical logic & heavy debugging escalation (passes Section 3.0 gate or lower tiers stall):**
  - **Strong roles:** `ARCHITECT` (`high`) or `AUDITOR` (`high`).
  - **Last resort:** `SOLVER_MAX` (`high`) only after `T2` stalls on the hardest blockers.

### 3.7 Code Review & Quality Gate (Cross-Provider)
- **Cross-provider rule:** Always review with a subagent role from a different provider than the implementation author (check the `Provider` column in Section 2.2).
- **Input rule:** Pass only `git diff` plus the specification or acceptance criteria.
- **Simple / routine diffs:** The main thread reviews directly, or delegates to a cheap cross-provider role (`CODER_MEDIUM` (`medium`), `CODER_MEDIUM_FALLBACK_2` (`medium`), or `CODER_LOW`). Never invoke `AUDITOR`.
- **Medium / multi-file diffs:** Cross-provider `CODER_MEDIUM` (`high`), `CODER_MEDIUM_FALLBACK_1` (`medium`), or `CODER_HIGH` (`medium`). Never invoke `AUDITOR`.
- **Very complex / high-risk diffs only (passes Section 3.0 gate):** `AUDITOR` (`medium` or `high`), or `CODER_HIGH` (`high`) / `ARCHITECT` (`medium`) if the implementation author shares `AUDITOR`'s provider.
- **Fixes after review:** The main thread applies trivial fixes directly; send routine review fixes back to `CODER_MEDIUM`, `RESEARCHER`, or `CODER_MEDIUM_FALLBACK_2`.

---

## 4. Quick Reference Table

| Task | Primary Role & Level | Fallback / Escalation | Notes |
|---|---|---|---|
| **Repo context / research** | `RESEARCHER` (`low` / `high`) | Main thread direct scan | Return short brief before planning |
| **Standard / medium plan or spec** | Main thread (small) or `PLANNER` (`high`) | `CODER_HIGH` (`medium`) or `CODER_MEDIUM` (`high`) | Keep off `T2`; saves tight quotas |
| **Very complex / high-risk plan or spec** | `ARCHITECT` (`medium`) | `ARCHITECT` (`high`) on huge modules; `ARCHITECT_FALLBACK` on rate limit | **Requires Section 3.0 gate**; never `SOLVER_MAX` |
| **Standard spec audit** | Main thread self-check (small) or `CODER_MEDIUM_FALLBACK_1` (`medium`) | `CODER_MEDIUM` (`high`) or `CODER_HIGH` (`medium`) | Cross-provider; pass spec + brief only |
| **High-risk spec audit** | `AUDITOR` (`medium` / `high`) | `CODER_HIGH` (`high`) | **Requires Section 3.0 gate**; pass spec + brief only |
| **Very simple feature** | `CODER_MICRO` (`low` / `high`) | `CODER_FREE` / `CODER_FREE_FALLBACK` (non-sensitive only) | Override default `max` (see Section 2.1) |
| **Simple feature / fan-out** | `CODER_MEDIUM` (`medium` / `high`) | `RESEARCHER`, `CODER_MEDIUM_FALLBACK_2`, `CODER_LOW` (`CODER_MEDIUM_FALLBACK_1` / `CODER_LOW_FALLBACK` direct fallback) | Prefer mirror roles over direct-quota fallbacks |
| **Trivial / docs ($0)** | `CODER_FREE` | `CODER_FREE_FALLBACK` | **Zero sensitive data** |
| **Medium feature** | `CODER_MEDIUM` (`high`) or `CODER_MEDIUM_FALLBACK_1` (`medium` / `high`) | `CODER_MEDIUM_FALLBACK_2` (mirror); `CODER_HIGH` (`medium` / `high`) | Start from clear step-by-step plan; never `T2` |
| **Hard feature** | Decompose → `CODER_HIGH` (`high`) | `CODER_HIGH_FALLBACK` on rate limit; `ultracode: true` if needed | Always split large work first |
| **Hard / critical bug** | `CODER_MEDIUM` (`high` / `xhigh`), `CODER_MEDIUM_FALLBACK_1` (`high`), or `CODER_HIGH` (`high`) | `ARCHITECT` (`high`) or `AUDITOR` (`high`) per Section 3.0 gate; `SOLVER_MAX` (`high`) last resort | Escalate to `T2` only if high-risk or lower tiers stall |
| **Simple / medium diff review** | Main thread or `CODER_MEDIUM` (`medium` / `high`) / `CODER_MEDIUM_FALLBACK_2` (`medium`) | `CODER_MEDIUM_FALLBACK_1` (`medium`) or `CODER_HIGH` (`medium`) | Cross-provider (Section 2.2); never `AUDITOR` |
| **Very complex / high-risk diff review** | `AUDITOR` (`medium` / `high`) | `CODER_HIGH` (`high`) or `ARCHITECT` (`medium`) if author shares `AUDITOR` provider | **Requires Section 3.0 gate**; pass diff + spec only |

---

## 5. Quota-Saving Rules (Always Apply)

Apply these rules to every T3 Code subagent delegation:

1. **Enforce the T2/T1 Complexity Gate (Section 3.0):** Default to the main thread or `T3–T6`; invoke `ARCHITECT`, `AUDITOR`, or `SOLVER_MAX` only when a task meets Section 3.0's gate.
2. **Briefs over repo tours:** Run `RESEARCHER` when needed before invoking `PLANNER`, `CODER_HIGH`, `ARCHITECT`, or `AUDITOR`. The main thread can prepare the brief. Never send high-cost roles to explore a repository blindly.
3. **Override expensive defaults:** Follow provider guardrails in Section 2.1 (override default `max` on `CODER_MEDIUM` / `CODER_MICRO` pool, avoid `ultrathink` / `ultracode: true` unless needed, avoid `xhigh` / `max` / `ultra` on `AUDITOR` / `SOLVER_MAX` pool).
4. **Prefer mirror roles over direct-quota fallbacks:** Use `CODER_MEDIUM_FALLBACK_2` over `CODER_MEDIUM_FALLBACK_1` and `CODER_LOW` over `CODER_LOW_FALLBACK` when conserving tight subscription rate-limit windows; heed the shared-quota note in Section 2.1.
5. **Emergency rate-limit fallbacks:** Switch `CODER_HIGH` to `CODER_HIGH_FALLBACK` and `ARCHITECT` to `ARCHITECT_FALLBACK` if the primary subscription pool hits a rate limit.
6. **Send review fixes back to cheap workers:** Route routine review fixes to `CODER_MEDIUM`, `RESEARCHER`, or `CODER_MEDIUM_FALLBACK_2` instead of spending another review-role turn.

---

## 6. Communication Style & Token Compression

Apply this section only in T3 Code. Model selection and quota rules above apply only to subagents. The communication rules below apply to subagent work. Section 6.3 also defines the style for replies to the user.

### 6.1 Plain / Simplified Language
- Follow **ASD-STE100 Simplified Technical English** rules in English: short sentences, active voice, one consistent term per concept, and no filler.
- Apply the same plain-language clarity when replying in Polish.
- When a dedicated plain-language or `asd-ste100` skill is installed in `~/.agents/skills/`, load and follow it.

### 6.2 Caveman Token Compression
- Apply **Caveman-style telegraphic compression** to cut output tokens and reading overhead: drop conversational filler, preambles, hedging, and recaps.
- **Untouchables:** Never alter code blocks, CLI commands, file paths, symbol names, JSON payloads, or exact error messages.
- **Where to apply:** Use compression for subagent briefs, research summaries, handoffs, and review comments. Preserve clear grammar and all technical facts.
- Load the installed skill that matches the task: `caveman` for a requested terse voice, `caveman-review` for code reviews, `caveman-explore` for broad read-only codebase localization, and `caveman-commit` for commit messages.
- Use `caveman-compress` only when the user requests it. It rewrites memory files and creates backups.

### 6.3 Replies to the User
- In T3 Code, load and follow the installed `i-have-adhd` skill for replies to the user. Use action-first wording, numbered steps for multi-step work, short lists, and one clear next action when work remains.
- Keep this reply style active for the session. Stop only when the user says `stop adhd mode` or `normal mode`.
- Use `caveman` only when the user requests terse or Caveman-style replies. Do not combine Caveman voice with `i-have-adhd` by default.
