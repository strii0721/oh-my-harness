#!/usr/bin/env python3
"""Validate SKILL.md frontmatter across a skills tree.

Usage:
    python3 validate_skills.py <skills-root> [--json]

For every SKILL.md found recursively, checks:
  - frontmatter is present (file starts with `---`)
  - frontmatter parses as valid YAML (uses PyYAML when available; otherwise a
    structural fallback that still catches missing name/description)
  - `name` matches ^[a-z0-9-]{1,64}$
  - `description` is non-empty and <= 1024 chars
  - reports any non-standard frontmatter fields

Standard fields (Agent Skills spec):
    name, description, license, compatibility, allowed-tools,
    disable-model-invocation, metadata

Anything else (category, tags, version, author, dependencies, source, ...) is
reported as non-standard so you can strip it during transfer.

Exit code is non-zero if any skill has issues.
"""
import os
import re
import sys
import glob
import argparse

try:
    import yaml  # type: ignore
    HAVE_YAML = True
except Exception:
    HAVE_YAML = False

STANDARD = {
    "name", "description", "license", "compatibility",
    "allowed-tools", "disable-model-invocation", "metadata",
}
NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
FM_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def check(path):
    issues = []
    raw = open(path, encoding="utf-8", errors="ignore").read()
    m = FM_RE.match(raw)
    if not m:
        return ["no frontmatter (file must start with '---')"]

    fm = m.group(1)
    if not HAVE_YAML:
        # Structural fallback: require name:/description: key-value lines.
        name = re.search(r"^name:\s*(.+)$", fm, re.MULTILINE)
        desc = re.search(r"^description:\s*(.+)$", fm, re.MULTILINE)
        issues.append("PyYAML not installed: strict YAML check skipped")
        if not name or not NAME_RE.match(name.group(1).strip().strip('"').strip("'")):
            issues.append("name missing or invalid (^[a-z0-9-]{1,64}$)")
        if not desc or not desc.group(1).strip():
            issues.append("description missing or empty")
        return issues

    try:
        data = yaml.safe_load(fm) or {}
    except Exception as e:
        return [f"invalid YAML: {e}"]
    if not isinstance(data, dict):
        return ["frontmatter is not a mapping"]

    name = data.get("name")
    desc = data.get("description")
    if not name or not NAME_RE.match(str(name)):
        issues.append("name missing or invalid (^[a-z0-9-]{1,64}$)")
    if desc is None or str(desc).strip() == "":
        issues.append("description missing or empty")
    elif len(str(desc)) > 1024:
        issues.append(f"description too long ({len(str(desc))} > 1024)")

    nonstd = [k for k in data if k not in STANDARD]
    if nonstd:
        issues.append("non-standard fields: " + ", ".join(sorted(nonstd)))
    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="skills root directory to scan")
    ap.add_argument("--json", action="store_true", help="emit JSON report")
    args = ap.parse_args()

    if not os.path.isdir(args.root):
        sys.stderr.write(f"not a directory: {args.root}\n")
        sys.exit(2)

    files = sorted(glob.glob(os.path.join(args.root, "**", "SKILL.md"), recursive=True))
    results = {}
    total = bad = 0
    for f in files:
        total += 1
        iss = check(f)
        if iss:
            bad += 1
        results[f] = iss

    if args.json:
        import json
        print(json.dumps(results, indent=2, ensure_ascii=False))
        sys.exit(1 if bad else 0)

    for f, iss in results.items():
        if iss:
            print(f"FAIL {f}")
            for i in iss:
                print(f"   - {i}")
    print(f"\n{total} SKILL.md checked, {bad} with issues, {total - bad} clean.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
