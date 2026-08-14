# Skill Transfer Survey Template

Copy this skeleton per transfer job. One row per **source** skill. Tick `done` only
after the skill passes `scripts/validate_skills.py` **and** is activated in the
target. This is your audit trail. (For a single-skill migration the full table is
optional — just record its classification and the neutralization applied.)

```markdown
# Skill Transfer Survey — <SOURCE_LIBRARY> → <TARGET_AGENT>

## 1. Target facts (fill first)
- Skill store path: <path>
- Discovery: recursive? max depth? category folders need own SKILL.md? <...>
- Required frontmatter: <name + description; unknown fields ignored?>
- Activation: </reload / restart / ...>

## 2. Summary
- Total skills: <N>
- ✅ Transferable: <n>
- ⚠️ Conditional (needs account/key): <n>
- ❌ Not transferable: <n>

## 3. Inventory (one row per source skill)
| skill | transferability | notes | done |
|---|---|---|---|
| <category>/<name> | ✅ | public libs/APIs, copy+normalize | |
| <category>/<name> | ⚠️ | needs <PROVIDER> API key | |
| <category>/<name> | ❌ | depends on <SOURCE> CLI/backend | |

## 4. Adapted primitives (only for ⚠️/❌ you chose to port)
| source primitive | target primitive | note |
|---|---|---|
| <source> write_file | write | verb-only mapping |
| ${<SOURCE>_HOME} | <target path var> | path convention |

## 5. Excluded (❌) — why
- <category>/<name>: <one-line reason, e.g. needs <SOURCE> hosted backend>
```

### Conventions
- `transferability` uses ✅ / ⚠️ / ❌ exactly as in `references/classification.md`.
- `done` is an empty cell until complete, then a single ✅. **Never emit `||`** — a
  double pipe breaks the table. A correct ticked row looks like:
  `| cat/name | ✅ | notes | ✅ |`
  A broken one looks like:
  `| cat/name | ✅ | notes || ✅ |`   ← wrong, do not do this.
- Keep the source's category subpath in the `skill` column so the audit trail shows
  where each skill came from.
