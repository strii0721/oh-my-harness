---
name: skill-transfer
description: "Migrate or reproduce skills from any external skill library into this agent's skill store — discovery, transferability classification (public-tool surface vs source-agent-bound), frontmatter normalization, source-reference neutralization, and validation. Use whenever you are copying, porting, or reproducing a collection of skills from another agent, framework, or repository."
license: MIT
---

# Skill Transfer

## What this is

A repeatable method to port a collection of skills from a **source** skill library
(another agent / framework / repo) into a **target** agent's skill store, so the
transferred skills actually *load and run* in the target — reproducibly and verifiably.

It is deliberately **agent-agnostic**: the source and target can be any two systems
that speak the Agent Skills standard (`SKILL.md` + frontmatter). It captures the
*general* decision logic, not a recipe for any specific library.

## The root criterion (the whole problem in one sentence)

> A skill transfers cleanly **iff its instructions depend only on agent-agnostic
> surface** — public libraries, CLIs, files, and REST APIs — and **not on the source
> agent's proprietary invocation primitives, path conventions, or hosted backend
> services.**

Everything below is just operationalizing that distinction. If you remember nothing
else, remember this sentence.

## Why a naive copy usually fails (or silently misleads)

- **Source-agent tool names** (`write_file`, `patch`, `search_files`) don't exist in
  the target → the skill loads but its steps are unrunnable.
- **Source path variables** (`${HERMES_HOME}`) / **source CLI invocations**
  (`<source> ...`) → broken or misleading.
- **Source-hosted backends** (a "research graph", vendor dashboard sync,
  `app.<vendor>.ai` credential injection) → unreachable from the target.
- **Frontmatter that isn't valid YAML**, or is missing `name`/`description` → the
  loader *silently drops* the skill.
- **Leftover prose** ("run from `<source>` CLI", "auto-injected by `<source>`") → the
  target agent tries a command that doesn't exist.
- **Malformed progress tables** (a stray `|`) → your audit trail renders wrong.

## Procedure (general, target-agnostic)

1. **Establish target facts first.** Locate the target's skill store and its loader
   rules *before* touching anything:
   - How does it discover skills? (recursive? max depth? does a category folder
     need its own `SKILL.md`?)
   - What frontmatter does it *require*? (typically `name` + `description`; unknown
     fields are usually ignored).
   - How is a skill activated? (`/reload`, restart, etc.)
   Capture these — later steps depend on them.

2. **Inventory the source.** Enumerate every `SKILL.md`. Note the layout: are
   categories plain grouping folders (no `SKILL.md` of their own) or nested skills?

3. **Classify each skill** (rubric in `references/classification.md`):
   - ✅ **Transferable** — content uses only public surface.
   - ⚠️ **Conditional** — works, but needs a third-party account/key the user supplies.
   - ❌ **Not transferable** — depends on the source agent's proprietary CLI/backend.
   Record this in a survey doc (template: `references/survey-template.md`).

4. **Transfer the ✅ set.**
   - **Place each skill flat under the target skills root**:
     `<skills-root>/<skill-name>/SKILL.md`. Do **not** replicate the source's
     category subpaths — deep nesting is unnecessary (the target discovers skills
     recursively). *Optional:* for a very large batch you may group under one
     category folder for organization, but flat is the default.
   - **Normalize frontmatter**: keep only standard fields — `name`, `description`,
     `license`, plus standard-optional `compatibility` / `allowed-tools` /
     `disable-model-invocation` / `metadata`. **Strip everything else** — common
     non-standard fields include `category`, `tags`, `version`, `author`,
     `dependencies`, `source`, `prerequisites`, `platforms`, `metadata.<vendor>`.
     Before stripping, **fold any useful content into the body** (e.g. the required
     CLI from `prerequisites.commands`, supported OS from `platforms`) so it isn't
     lost. Stripping also removes the most common future breakage (e.g. invalid
     `dependencies: [foo[bar]]` YAML that a strict parser chokes on).
   - **Neutralize source references in the body**. Source skills routinely wrap
     public CLI usage in source-agent framing; rewrite these predictable patterns:
       - **Source tool parameter syntax inside code** — e.g.
         `terminal(command="...", pty=true)`, or `pty=true` + `background` + `process
         tool`. These are one agent's tool flags; rewrite to the target's equivalent
         (e.g. "run in an interactive terminal") or a generic phrasing.
       - **Source-named section headers** — `## <SOURCE> Integration Notes` →
         `## Usage Notes`.
       - **Inline source phrasing** — "from `<SOURCE>`", "use this from `<SOURCE>`"
         → drop the clause.
       - **Descriptive comparison paragraphs** — "this skill is separate from
         `<SOURCE>`'s X feature" → condense to one generic sentence.
       - **Source CLI / hosted references** — `<source> ...` invocations,
         "auto-injected by `<source>`", "restart `<source>`", source-hosted URLs →
         generic equivalents or "configure via the provider's env var or CLI".
       - **Source env vars** — `<SOURCE>_SKILLS_DIR` → a generic name.
     **Leave public-tool names alone** (W&B, Ray, public model names, `himalaya`,
     etc.).

5. **Adapt the ⚠️/❌ set only if it's worth it.** For source-agent-bound skills you
   still want: map each source primitive to a target primitive (build a before→after
   table), rewrite, and validate. If it needs an unreachable hosted backend, skip and
   note why.

6. **Validate** with `scripts/validate_skills.py <skills-root>` after *every* batch.
   It parses frontmatter with a real YAML parser (not a regex) and reports: invalid
   YAML, missing/invalid `name`, missing/empty/over-long `description`, and any
   leftover non-standard fields. A skill that fails this will not load reliably in a
   strict loader. Fix until clean.

7. **Activate & document.** Trigger the target's reload. Tick the `done` column in the
   survey only after a skill passes validation *and* is activated.

## Adaptation-mapping pattern (the concrete rewrite step)

When a source skill calls a **source-agent primitive**, you have three options, in
order of preference:

1. **Map to a target primitive** — same semantics, different verb
   (e.g. `write_file` → `write`, `read_file` → `read`, `search_files` → `grep`,
   agent `patch` → `edit`). Change only the verb.
2. **Replace with a public equivalent** — source CLI → the target's own install path,
   or a plain shell/`pip`/`gh` command.
3. **Drop the step** if it only configures the source environment and has no public
   equivalent; note it.

Always verify each mapping against the **target's actual** tool/command list, never
by memory.

## Validation loop (do this — don't skip)

Run the validator after each batch:

```bash
python3 scripts/validate_skills.py /path/to/target/skills/root
```

It reports, per file: invalid YAML, missing/invalid `name`, missing/empty/over-long
`description`, and leftover non-standard fields. Zero issues = safe to activate.

## Survey / checklist convention (for traceability)

Maintain one markdown doc: one row per source skill with columns
`skill | transferability (✅/⚠️/❌) | notes | done`. Tick `done` **only** after the
skill passes validation and is activated. This is your audit trail for
"what was moved, and why". See `references/survey-template.md`.

## Pitfalls (learned the hard way)

- **Invalid YAML in `dependencies`**: `dependencies: [foo[bar]]` breaks strict YAML
  parsers → the skill silently fails to load. Quote such values or strip the field.
- **Missing frontmatter**: some skills ship with none. Add a minimal
  `name` + `description` block.
- **Double-pipe in progress tables**: when ticking a column, never emit `||` — it
  breaks markdown rendering and hides your progress.
- **Leftover source prose**: "run from `<source>` CLI", "credentials auto-injected by
  `<source>`" — benign-looking but misleads the target agent. Neutralize.
- **Assuming copy == compliant**: a skill loads only if the *target's* loader accepts
  it. Always validate against the target's actual rules, not the source's.
