# Transferability Classification Rubric

Classify every source `SKILL.md` into one of three buckets **before** you copy
anything. The decision is driven by the root criterion: does the skill's *content*
depend only on public, agent-agnostic surface, or does it reach into the **source
agent's** proprietary primitives / path conventions / hosted backends?

## ✅ Transferable — copy + normalize + validate

Mark ✅ when the body only references:

- Public libraries / packages (`pip install`, `npm install`, language stdlib).
- Public CLIs (`git`, `gh`, `ffmpeg`, `curl`, cloud CLIs the user can install).
- Public REST/GraphQL APIs reachable with a user-supplied key.
- Local files / paths the skill creates or reads itself.
- Generic agent actions that map 1:1 to the target (read/write/edit/search a file).

These need **no source-specific logic** — at most a frontmatter cleanup and a pass to
neutralize stray "<source>" mentions.

**Benign vs binding — a source name in prose is NOT disqualifying.** A skill may
mention the source agent's name (or a sibling source feature) in *descriptive* context
— e.g. "this skill is separate from `<SOURCE>`'s gateway adapter", a "`<SOURCE>
Integration Notes" header, or "run this from `<SOURCE>`". Those are explanatory
wrappers around otherwise-public commands and only need *neutralization* (transfer
step 4). Classify ✅ as long as *execution* depends only on public surface. The skill
only becomes ⚠️/❌ when execution actually *requires* a source primitive or backend (an
invocation or hosted service) — not merely because the source's name appears in the
text.

## ⚠️ Conditional — works, but needs user-supplied credentials

Mark ⚠️ when the skill is fundamentally public but:

- Requires a third-party account/API key the user must obtain (e.g. a hosted LLM
  provider, a vector DB, a model-hub token).
- The *call* is public, but auth is external.

Disposition: still transferable; note in `notes` which key is required. Optionally
neutralize "auto-injected by `<source>`" prose to "set the API key via env var / the
provider's CLI".

## ❌ Not transferable — depends on the source agent

Mark ❌ when the body depends on something the target cannot provide:

- Invokes the **source agent's own CLI** by name (e.g. `<source> skill add|list`,
  `<source> run`), where `<source>` is not a public tool.
- Depends on the source agent's **hosted backend / private service** (a "research
  graph", a sync dashboard, a vendor platform that injects credentials, a private
  beta requiring an account).
- Hard-codes the source agent's **path conventions / env vars** with no public
  equivalent, and the step is essential (not just convenience).
- Ships as a plugin/extension format tied to the source (e.g. `.claude-plugin` +
  dashboard sync).

Disposition: skip, or adapt only if you can fully re-implement the missing primitive
against the target. Otherwise document *why* it was excluded.

## Quick signal checklist (grep the source tree)

These patterns are strong "source-agent-bound" signals — inspect any hit:

- Invocation of a non-public CLI: `<source> ` followed by a subcommand, or
  `<source>-bridge`, `<source>-cli`.
- Hosted-platform URLs: `app.<vendor>.ai`, `<source>://`, `dashboard` sync.
- Source path vars: `${<SOURCE>_HOME}`, `<SOURCE>_SKILLS_DIR`, source-specific
  `source`/`.` includes.
- "auto-injected by `<source>`", "restart `<source>`", "connected via the `<source>`
  dashboard".
- Plugin formats / manifest files tied to the source agent.

Absence of all of the above ⇒ almost certainly ✅. Presence ⇒ classify by the rubric
above, not by reflex.
