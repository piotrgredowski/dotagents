# Global Model Routing & Token-Saving Playbook (T3 Code Subagents)

## 1. Scope & Core Principle

- **T3 Code only:** Apply this playbook **only** when running inside **T3 Code** (where `orchestrator_capabilities` and `delegate_task` are available). Ignore this file in all other harnesses, IDEs, or CLIs.
- **Subagents only:** All provider pools, Role IDs (T1–T6), effort/thinking overrides, quota rules, and communication rules in this file apply exclusively to subagents delegated from the T3 main thread. Do not use this file to select or change the main thread model. Pass `target.providerInstanceId`, `target.model`, and `target.options` to `delegate_task`, or use a native subagent when staying on the main thread's provider with inherited settings.

Balance subagent work across independent provider pools so tight subscription limits (`Claude Pro`, `OpenAI Plus`) last longer.

- **Reserve constrained subagent roles (`SOLVER_MAX`, `ARCHITECT`, `AUDITOR`, `CODER_HIGH`) for high-leverage work:** Specifications, architecture, critical logic, and diff reviews.
- **Feed curated briefs, never raw repo tours:** Run `RESEARCHER` first when needed and pass a tight brief to high-cost subagent roles. The main thread can scan directly.
- **Offload routine execution:** Route routine subagent tasks (coding, research, and boilerplate) to medium, low, micro, and free roles (zero sensitive data on free/contributor pools).

---

## 2. Providers & Role Registry (Single Source of Truth)

> Edit provider guardrails in **Section 2.1** and model/option mappings in **Section 2.2** only. Sections **3–5** reference Role IDs, never raw provider or model strings. `Provider`, `Model`, and `Default Options` map to T3 Code `delegate_task` fields (`target.providerInstanceId`, `target.model`, `target.options`), verified via `orchestrator_capabilities`.

### 2.1 Provider Pools & Guardrails

| Provider | Pool | Guardrails & Quota Notes |
|---|---|---|
| `antigravity` | Antigravity | Subagent fallback pool. Use only the models listed in the Role Registry. |
| `codex` | OpenAI Plus (tight $20 quota) | Avoid `xhigh`, `max`, and `ultra`. Never use `SOLVER_MAX` for routine planning ($8.00 / $40.00 per 1M vs. $2.00 / $10.00 for `AUDITOR`). |
| `claudeAgent` | Claude Pro (tight $20 quota) | Avoid `ultrathink` and `ultracode: true` unless genuinely needed. Keep `ARCHITECT` at `effort: medium` unless the module is truly large. |
| `acpRegistry_glm_agent` | GLM Coding Lite | Defaults to `thought_level: max`. Always pass an explicit `thought_level` (`low`, `medium`, or `high`; `xhigh` only for budget critical-bug fallback). |
| `pi` | OpenCode Go / Pi | `opencode-go/*` mirrors spare `$20` OpenAI and Claude rate-limit windows. `openai-codex/*` shares OpenAI account quota (does not spare OpenAI Plus). Do **not** use `opencode-go/deepseek-v4-pro`. Free/contributor models carry the hard zero-sensitive-data rule. |
| `acpRegistry_mistral_vibe` | Free / Mistral Vibe ($0) | **Hard Security Rule:** NEVER send secrets, credentials, API keys, PII, customer data, or proprietary/confidential business logic or code. |

### 2.2 Role Registry

**Naming & ordering convention:**
1. The main thread is outside this registry. `T1` (strongest) down to `T6` (weakest / $0) are subagent roles delegated from it.
2. Primary roles use functional names (`SOLVER_MAX`, `ARCHITECT`, `AUDITOR`, `RESEARCHER`) and the coding ladder `CODER_HIGH` → `CODER_MEDIUM` → `CODER_LOW` → `CODER_MICRO` → `CODER_FREE`.
3. Fallbacks appear directly under their primary role as `<ROLE>_FALLBACK` (or `<ROLE>_FALLBACK_1`, `<ROLE>_FALLBACK_2` in preference order).

| Tier | Role | Kind | Provider | Model | Default Options | Role Scope & Notes |
|---|---|---|---|---|---|---|
| T1 · Peak / Blocker | `SOLVER_MAX` | Primary | `codex` | `gpt-6.2-astra` | `reasoningEffort: high` | Hardest blockers only; last resort, very high quota burn. |
| T2 · Plan & Audit | `ARCHITECT` | Primary | `claudeAgent` | `claude-opus-5-5` | `effort: medium` (`high` on huge modules / critical bugs) | Primary planner, spec writer, and critical-logic debugger. |
| T2 · Plan & Audit | `ARCHITECT_FALLBACK_1` | Fallback (quota) | `antigravity` | `gemini-4-neon` | `thought_level: high` | Quota-saving planning fallback for `ARCHITECT`. |
| T2 · Plan & Audit | `ARCHITECT_FALLBACK_2` | Fallback (rate limit) | `antigravity` | `claude-opus-5-5` | default | Rate-limit fallback for `ARCHITECT` under Antigravity pool. |
| T2 · Plan & Audit | `AUDITOR` | Primary | `codex` | `gpt-6.2-sol` | `reasoningEffort: medium \| high` | Primary spec auditor, cross-provider diff reviewer, and critical-logic debugger. |
| T3 · Hard Coding | `CODER_HIGH` | Primary | `claudeAgent` | `claude-sonnet-5-5` | `effort: medium \| high` (`ultracode: true` only if needed) | Hard features, high-precision UI/architecture escalation, secondary reviewer. |
| T3 · Hard Coding | `CODER_HIGH_FALLBACK` | Fallback (rate limit) | `antigravity` | `claude-sonnet-5-5` | default | Rate-limit fallback for `CODER_HIGH` under Antigravity pool. |
| T4 · Medium Coding | `CODER_MEDIUM` | Primary | `acpRegistry_glm_agent` | `glm-5.4` | `thought_level: medium \| high` (`xhigh` budget critical-bug only) | Primary standard/medium coder, review fixes, budget critical-bug fallback. |
| T4 · Medium Coding | `CODER_MEDIUM_FALLBACK_1` | Fallback / Overflow (direct quota) | `codex` | `gpt-6.1-terra` | `reasoningEffort: medium \| high` | First-line parallel medium coder and overflow on Codex (consumes tight quota). |
| T4 · Medium Coding | `CODER_MEDIUM_FALLBACK_2` | Fallback / Overflow (mirror) | `pi` | `opencode-go/gpt-6-luna` | `thinking: medium \| high` | Mirror-pool fallback for medium coding, simple fan-out, and review fixes (spares tight quota). |
| T5 · Research & Light | `RESEARCHER` | Primary | `pi` | `opencode-go/deepseek-v4.1-flash` | `thinking: low \| high` | Pre-planning repo context/briefs, light fan-out, routine review fixes. |
| T5 · Research & Light | `CODER_LOW` | Primary (mirror) | `pi` | `opencode-go/claude-haiku-5-5` | default | Lightweight simple fan-out/overflow via mirror pool. |
| T5 · Research & Light | `CODER_LOW_FALLBACK` | Fallback (direct quota) | `claudeAgent` | `claude-haiku-5-5` | default | Direct-pool fallback for `CODER_LOW` (consumes tight quota). |
| T5 · Research & Light | `CODER_MICRO` | Primary | `acpRegistry_glm_agent` | `glm-5.3-flash` | `thought_level: low \| high` | Very simple tasks (lowest-cost paid tier). |
| T6 · Free ($0) | `CODER_FREE` | Primary | `acpRegistry_mistral_vibe` | `zai-glm-5-3-flash-vibe-free` | default | $0 trivial tasks, simple docs, boilerplate. **Zero sensitive data.** |
| T6 · Free ($0) | `CODER_FREE_FALLBACK` | Fallback | `pi` | `opencode-go/iceman-contributor-free` | default | $0 fallback for `CODER_FREE`. **Zero sensitive data.** |

---

## 3. Subagent Routing by Task Type

### 3.1 Repository Context & Research (Pre-Planning)
- **Primary:** `RESEARCHER` (`low` or `high`).
- **Fallback:** The main thread can scan directly.
- **Behavior:** Scan the codebase with a research subagent and return a short brief (exact file paths, relevant symbols, existing patterns, and constraints) before invoking a planning or specification subagent.

### 3.2 Planning Large Chunks & Writing Specifications (PRD / RFC / Plan)
- **Primary:** `ARCHITECT` (`medium`; escalate to `high` only for truly large or complex modules).
- **Quota-saving fallback:** `ARCHITECT_FALLBACK_1`.
- **Rate-limit fallback:** `ARCHITECT_FALLBACK_2`.
- **Avoid for routine planning:** Never use `SOLVER_MAX` for routine planning.

### 3.3 Specification Audit ("Second Pair of Eyes")
- **Primary:** `AUDITOR` (`medium` or `high`, chosen by the orchestrator based on scope and risk).
- **Fallback:** `CODER_HIGH` (`medium`).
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

### 3.5 Medium Features (Multi-File, Moderate Logic)
Start from a clear step-by-step plan so the subagent does not guess architecture.
- **First line:** `CODER_MEDIUM` (`high`) or `CODER_MEDIUM_FALLBACK_1` (`medium` or `high`); use `CODER_MEDIUM_FALLBACK_2` (`medium` or `high`) when sparing tight quota.
- **Escalation (high UI or architectural precision needed):** `CODER_HIGH` (`medium` or `high`).

### 3.6 Hard Features, Critical Logic & Heavy Debugging
- **Decompose first (mandatory):** Always split hard features into smaller, bounded tasks before invoking high-cost subagent roles.
- **Hard implementation:** `CODER_HIGH` (`high`; enable `ultracode: true` only when genuinely needed; rate-limit fallback `CODER_HIGH_FALLBACK`).
- **Critical logic & heavy debugging:**
  - **Strong roles:** `ARCHITECT` (`high`), `AUDITOR` (`high`), or `SOLVER_MAX` (`high`, last resort only).
  - **Budget-conscious option:** `CODER_MEDIUM` (`high` or `xhigh`).

### 3.7 Code Review & Quality Gate (Cross-Provider)
- **Cross-provider rule:** Always review with a subagent role from a different provider than the implementation author (check the `Provider` column in Section 2.2).
- **Input rule:** Pass only `git diff` plus the specification or acceptance criteria.
- **Reviewers:** `AUDITOR` (`medium` or `high`) or `CODER_HIGH` (`medium`).
- **Fixes after review:** The main thread applies trivial fixes directly; send routine review fixes back to `CODER_MEDIUM`, `RESEARCHER`, or `CODER_MEDIUM_FALLBACK_2`.

---

## 4. Quick Reference Table

| Task | Primary Role & Level | Fallback / Escalation | Notes |
|---|---|---|---|
| **Repo context / research** | `RESEARCHER` (`low` / `high`) | Main thread direct scan | Return short brief before planning |
| **Large plan / spec** | `ARCHITECT` (`medium`) | `ARCHITECT_FALLBACK_1` (`high`); `ARCHITECT_FALLBACK_2` on rate limit | Use `ARCHITECT` `high` only on huge modules; see Section 2.1 |
| **Spec audit** | `AUDITOR` (`medium` / `high`) | `CODER_HIGH` (`medium`) | Pass spec + brief only |
| **Very simple feature** | `CODER_MICRO` (`low` / `high`) | `CODER_FREE` / `CODER_FREE_FALLBACK` (non-sensitive only) | Override default `max` (see Section 2.1) |
| **Simple feature / fan-out** | `CODER_MEDIUM` (`medium` / `high`) | `RESEARCHER`, `CODER_MEDIUM_FALLBACK_2`, `CODER_LOW` (`CODER_MEDIUM_FALLBACK_1` / `CODER_LOW_FALLBACK` direct fallback) | Prefer mirror roles over direct-quota fallbacks |
| **Trivial / docs ($0)** | `CODER_FREE` | `CODER_FREE_FALLBACK` | **Zero sensitive data** |
| **Medium feature** | `CODER_MEDIUM` (`high`) or `CODER_MEDIUM_FALLBACK_1` (`medium` / `high`) | `CODER_MEDIUM_FALLBACK_2` (mirror); `CODER_HIGH` (`medium` / `high`) | Start from clear step-by-step plan; see Section 2.1 |
| **Hard feature** | Decompose → `CODER_HIGH` (`high`) | `CODER_HIGH_FALLBACK` on rate limit; `ultracode: true` if needed | Always split large work first |
| **Critical logic / bug** | `ARCHITECT` (`high`) or `AUDITOR` (`high`) | `CODER_MEDIUM` (`high` / `xhigh`); `SOLVER_MAX` (`high`) last resort | Keep `SOLVER_MAX` for hard blockers only |
| **Code review (diff)** | `AUDITOR` (`medium` / `high`) | `CODER_HIGH` (`medium`) | Must differ from author provider (Section 2.2) |

---

## 5. Quota-Saving Rules (Always Apply)

Apply these rules to every T3 Code subagent delegation:

1. **Briefs over repo tours:** Run `RESEARCHER` when needed before invoking `ARCHITECT`, `CODER_HIGH`, or `AUDITOR`. The main thread can prepare the brief. Never send high-cost roles to explore a repository blindly.
2. **Override expensive defaults:** Follow provider guardrails in Section 2.1 (override default `max` on `CODER_MEDIUM` / `CODER_MICRO` pool, avoid `ultrathink` / `ultracode: true` unless needed, avoid `xhigh` / `max` / `ultra` on `AUDITOR` / `SOLVER_MAX` pool).
3. **Prefer mirror roles over direct-quota fallbacks:** Use `CODER_MEDIUM_FALLBACK_2` over `CODER_MEDIUM_FALLBACK_1` and `CODER_LOW` over `CODER_LOW_FALLBACK` when conserving tight subscription rate-limit windows; heed the shared-quota note in Section 2.1.
4. **Emergency rate-limit fallbacks:** Switch `CODER_HIGH` to `CODER_HIGH_FALLBACK` and `ARCHITECT` to `ARCHITECT_FALLBACK_2` if the primary subscription pool hits a rate limit.
5. **Send review fixes back to cheap workers:** Route routine review fixes to `CODER_MEDIUM`, `RESEARCHER`, or `CODER_MEDIUM_FALLBACK_2` instead of spending another review-role turn.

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
