#!/usr/bin/env python3
"""KGBSD-IT shared repository checks.

Read-only. Standard library only (PyYAML is used when installed). No network.
Run from the root of the repository being checked:

    python3 repo_checks.py [--require FILE ...] [--base REF]

Checks:
  required   listed files exist (default: README.md AGENTS.md CLAUDE.md)
  links      relative Markdown links point to files that exist in the repo
  json/yaml  tracked .json/.yml/.yaml files parse
  shell      tracked .sh files pass `bash -n`
  secrets    no high-confidence credential patterns in tracked text files
  inventory  if inventory/hosts.yaml exists: entries have the required fields
             and allowed values, and names are unique
  authors    with --base: commits in BASE..HEAD are not authored with an
             assistant vendor address (agents commit as the account owner)

Limits: heading anchors, reference-style links and remote URLs are not
checked. The secret scan is a backstop, not a guarantee; it does not replace
review or GitHub secret scanning.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_REQUIRED = ["README.md", "AGENTS.md", "CLAUDE.md"]

# Patterns are assembled from parts so this file does not match itself.
SECRET_PATTERNS = {
    "private key": re.compile("-----BEGIN (?:OPENSSH |RSA |EC |DSA |ENCRYPTED )?" + "PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_" + r"[A-Za-z0-9]{36,}\b"),
    "GitHub fine-grained token": re.compile(r"\bgithub_pat_" + r"[A-Za-z0-9_]{40,}\b"),
    "AWS access key": re.compile(r"\bAKIA" + r"[0-9A-Z]{16}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-" + r"[A-Za-z0-9-]{20,}\b"),
    "OpenAI/Anthropic key": re.compile(r"\bsk-(?:ant-|proj-|svcacct-)?" + r"[A-Za-z0-9_-]{32,}\b"),
    "Proxmox API token secret": re.compile(
        r"PVEAPIToken=[^\s=]+=" + r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"),
}
BLOCKED_AUTHOR_DOMAINS = ("anthropic.com", "openai.com")
LINK_RE = re.compile(r"\]\(([^\s)]+)(?:\s+\"[^\"]*\")?\)")


def tracked(root: Path) -> list[str]:
    out = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    return [n for n in out.decode().split("\0") if n]


def check_required(root: Path, required: list[str]) -> list[str]:
    return [f"required: missing {name}" for name in required if not (root / name).exists()]


def check_links(root: Path, names: list[str]) -> list[str]:
    errors = []
    for name in names:
        if not name.endswith(".md"):
            continue
        path = root / name
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeError, OSError):
            continue
        # Ignore fenced code blocks.
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        for target in LINK_RE.findall(text):
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path or target.startswith("#"):
                continue
            dest = (path.parent / unquote(parsed.path)).resolve()
            try:
                dest.relative_to(root.resolve())
            except ValueError:
                errors.append(f"links: {name}: points outside the repository: {target}")
                continue
            if not dest.exists():
                errors.append(f"links: {name}: missing target: {target}")
    return errors


def check_structured(root: Path, names: list[str]) -> list[str]:
    errors = []
    for name in names:
        path = root / name
        if name.endswith(".json"):
            try:
                json.loads(path.read_text(encoding="utf-8"))
            except (ValueError, UnicodeError) as exc:
                errors.append(f"json: {name}: {exc}")
        elif name.endswith((".yml", ".yaml")) and yaml is not None:
            try:
                list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
            except Exception as exc:  # noqa: BLE001 - report any parse error
                errors.append(f"yaml: {name}: {str(exc).splitlines()[0]}")
    return errors


def check_shell(root: Path, names: list[str]) -> list[str]:
    errors = []
    for name in names:
        if not name.endswith(".sh"):
            continue
        result = subprocess.run(["bash", "-n", name], cwd=root, capture_output=True, text=True)
        if result.returncode:
            errors.append(f"shell: {name}: {result.stderr.strip().splitlines()[0] if result.stderr else 'syntax error'}")
    return errors


def check_secrets(root: Path, names: list[str]) -> list[str]:
    errors = []
    for name in names:
        try:
            text = (root / name).read_text(encoding="utf-8")
        except (UnicodeError, OSError):
            continue
        for label, pattern in SECRET_PATTERNS.items():
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                errors.append(f"secrets: {name}:{line}: possible {label} (value not shown)")
    return errors


INVENTORY_FIELDS = ("name", "role", "kind", "platform", "address", "owner_repo", "page", "status", "verified")
INVENTORY_VALUES = {"kind": {"physical", "vm"}, "status": {"active", "planned", "retired"}}


def check_inventory(root: Path) -> list[str]:
    path = root / "inventory" / "hosts.yaml"
    if not path.exists():
        return []
    if yaml is None:
        return ["inventory: PyYAML is required to check inventory/hosts.yaml"]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as exc:  # noqa: BLE001
        return [f"inventory: cannot parse: {str(exc).splitlines()[0]}"]
    errors, seen = [], set()
    for i, host in enumerate(data.get("hosts") or []):
        label = host.get("name", f"entry {i + 1}") if isinstance(host, dict) else f"entry {i + 1}"
        if not isinstance(host, dict):
            errors.append(f"inventory: {label}: not a mapping")
            continue
        for field in INVENTORY_FIELDS:
            if field not in host:
                errors.append(f"inventory: {label}: missing field {field}")
        for field, allowed in INVENTORY_VALUES.items():
            if field in host and host[field] not in allowed:
                errors.append(f"inventory: {label}: {field} must be one of {sorted(allowed)}")
        if label in seen:
            errors.append(f"inventory: duplicate host {label}")
        seen.add(label)
    if not data.get("hosts"):
        errors.append("inventory: no hosts listed")
    return errors


def check_authors(root: Path, base: str) -> list[str]:
    try:
        out = subprocess.check_output(
            ["git", "log", "--format=%H %ae", f"{base}..HEAD"], cwd=root, text=True)
    except subprocess.CalledProcessError as exc:
        return [f"authors: cannot read commits {base}..HEAD ({exc.returncode})"]
    errors = []
    for line in out.splitlines():
        sha, _, email = line.partition(" ")
        if email.lower().endswith(BLOCKED_AUTHOR_DOMAINS):
            errors.append(f"authors: {sha[:10]} authored as {email}; agents commit as the account owner")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--require", nargs="*", default=None, help="files that must exist")
    parser.add_argument("--base", help="base ref for the commit author check")
    args = parser.parse_args()

    root = Path.cwd()
    names = tracked(root)
    required = DEFAULT_REQUIRED if args.require is None else args.require
    sections = {
        "required": check_required(root, required),
        "links": check_links(root, names),
        "json/yaml": check_structured(root, names),
        "shell": check_shell(root, names),
        "secrets": check_secrets(root, names),
        "inventory": check_inventory(root),
    }
    if args.base:
        sections["authors"] = check_authors(root, args.base)
    if yaml is None:
        print("note: PyYAML not installed; YAML files not parsed")

    failed = 0
    for section, errors in sections.items():
        print(f"{section}: {'PASS' if not errors else f'FAIL ({len(errors)})'}")
        for error in errors:
            print(f"  {error}")
        failed += len(errors)
    print(f"overall: {'PASS' if not failed else 'FAIL'} ({len(names)} tracked files)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
