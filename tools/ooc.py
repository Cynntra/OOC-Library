#!/usr/bin/env python3
"""OOC Library workspace CLI.

Uses only the Python standard library so repository validation works in a clean
GitHub Actions runner without dependency installation.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path
from typing import Any, Iterable

REQUIRED_PROJECT_FIELDS = {
    "schema_version",
    "slug",
    "title",
    "status",
    "creation_mode",
    "genre",
    "content_rating",
    "user_role",
    "central_conflict",
    "character_limits",
    "modules",
}

VALID_CREATION_MODES = {
    "FULL PACKAGE",
    "MODULE ONLY",
    "EXPANSION",
    "CONVERSION",
    "QA AND REPAIR",
}

FULL_PACKAGE_MODULES = {
    "story_description",
    "prologue",
    "opening_scene",
    "play_guide",
    "response_suggestions",
    "statistics",
    "characters",
    "endings",
    "continuity_ledger",
    "image_prompts",
    "qa_report",
}

STAT_FIELDS = {
    "name",
    "minimum",
    "maximum",
    "default",
    "unit",
    "description",
    "increase_conditions",
    "decrease_conditions",
    "threshold_effects",
    "related_endings_or_unlocks",
}

CHARACTER_FIELDS = {
    "name",
    "age",
    "role",
    "appearance",
    "personality",
    "public_goal",
    "private_goal",
    "fear",
    "flaw",
    "secret",
    "relationship_to_user",
    "speech_style",
    "behavioral_rules",
    "boundaries",
    "growth_path",
    "memory_priorities",
    "possible_conflict",
    "possible_alliance",
    "ending_relevance",
}

ENDING_FIELDS = {
    "ending_name",
    "ending_type",
    "required_conditions",
    "required_statistics",
    "required_relationships",
    "required_events",
    "disqualifying_conditions",
    "final_trigger",
    "epilogue_summary",
    "optional_ending_image_concept",
    "attainable_without_all_secrets",
}

CONTINUITY_FIELDS = {
    "private",
    "confirmed_canon",
    "user_approved_details",
    "character_states",
    "relationship_states",
    "statistic_defaults",
    "known_secrets",
    "public_knowledge",
    "timeline",
    "location_states",
    "unresolved_plot_threads",
    "ending_flags",
    "prohibited_contradictions",
    "revision_log",
}

FORCED_PLAYER_PATTERNS = [
    re.compile(r"\byou decide\b", re.IGNORECASE),
    re.compile(r"\byou feel\b", re.IGNORECASE),
    re.compile(r"\byou think\b", re.IGNORECASE),
    re.compile(r"\byou say\b", re.IGNORECASE),
    re.compile(r"\byou agree\b", re.IGNORECASE),
    re.compile(r"\byou refuse\b", re.IGNORECASE),
]

BAD_PLACEHOLDER_PATTERNS = [
    re.compile(r"(?<!\{)\{user\}(?!\})", re.IGNORECASE),
    re.compile(r"\[user\]", re.IGNORECASE),
    re.compile(r"<user>", re.IGNORECASE),
]

SECRET_MARKERS = [
    re.compile(r"\bSECRET\s*:", re.IGNORECASE),
    re.compile(r"<secret>", re.IGNORECASE),
    re.compile(r"\[hidden\]", re.IGNORECASE),
]


@dataclass(frozen=True)
class Finding:
    severity: str
    project: str
    path: str
    message: str


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Missing file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc


def dump_json(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def iter_project_dirs(library_root: Path) -> Iterable[Path]:
    projects_root = library_root / "projects"
    if not projects_root.is_dir():
        return []
    return sorted(
        path for path in projects_root.iterdir() if path.is_dir() and (path / "project.json").exists()
    )


def add_finding(
    findings: list[Finding], severity: str, project: str, path: Path | str, message: str
) -> None:
    findings.append(Finding(severity, project, str(path), message))


def validate_manifest(project_dir: Path, manifest: dict[str, Any], findings: list[Finding]) -> None:
    project = manifest.get("slug", project_dir.name)
    missing = sorted(REQUIRED_PROJECT_FIELDS - manifest.keys())
    if missing:
        add_finding(findings, "error", project, project_dir / "project.json", f"Missing fields: {missing}")

    if manifest.get("schema_version") != 1:
        add_finding(findings, "error", project, project_dir / "project.json", "schema_version must be 1")

    slug = manifest.get("slug")
    if slug != project_dir.name:
        add_finding(
            findings,
            "error",
            project,
            project_dir / "project.json",
            f"slug '{slug}' must match directory '{project_dir.name}'",
        )

    if not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]*|_template)", str(slug or "")):
        add_finding(findings, "error", project, project_dir / "project.json", "Invalid slug format")

    if manifest.get("creation_mode") not in VALID_CREATION_MODES:
        add_finding(findings, "error", project, project_dir / "project.json", "Invalid creation_mode")

    modules = manifest.get("modules")
    if not isinstance(modules, dict):
        add_finding(findings, "error", project, project_dir / "project.json", "modules must be an object")
        return

    if manifest.get("creation_mode") == "FULL PACKAGE":
        missing_modules = sorted(FULL_PACKAGE_MODULES - modules.keys())
        if missing_modules:
            add_finding(
                findings,
                "error",
                project,
                project_dir / "project.json",
                f"Full package missing modules: {missing_modules}",
            )

    for module_name, relative_path in modules.items():
        if not isinstance(relative_path, str):
            add_finding(
                findings,
                "error",
                project,
                project_dir / "project.json",
                f"Module '{module_name}' path must be a string",
            )
            continue
        module_path = project_dir / relative_path
        if not module_path.is_file():
            add_finding(findings, "error", project, module_path, f"Declared module '{module_name}' is missing")


def validate_text_module(
    project: str,
    module_name: str,
    path: Path,
    text: str,
    limit: int | None,
    findings: list[Finding],
) -> None:
    if not text.strip():
        add_finding(findings, "error", project, path, f"{module_name} is empty")

    if limit is not None and len(text) > limit:
        add_finding(
            findings,
            "error",
            project,
            path,
            f"{module_name} has {len(text)} characters; limit is {limit}",
        )

    for pattern in BAD_PLACEHOLDER_PATTERNS:
        if pattern.search(text):
            add_finding(
                findings,
                "warning",
                project,
                path,
                "Inconsistent user placeholder found; use {{user}}",
            )
            break

    if module_name in {"opening_scene", "prologue"}:
        for pattern in FORCED_PLAYER_PATTERNS:
            match = pattern.search(text)
            if match:
                add_finding(
                    findings,
                    "warning",
                    project,
                    path,
                    f"Potential forced-player narration: '{match.group(0)}'",
                )

    if module_name != "continuity_ledger":
        for pattern in SECRET_MARKERS:
            if pattern.search(text):
                add_finding(
                    findings,
                    "error",
                    project,
                    path,
                    "Public module contains an explicit hidden-information marker",
                )
                break


def validate_statistics(project: str, path: Path, data: Any, findings: list[Finding]) -> None:
    if not isinstance(data, list):
        add_finding(findings, "error", project, path, "Statistics must be a list")
        return
    if len(data) != 7:
        add_finding(findings, "error", project, path, f"Expected exactly 7 statistics; found {len(data)}")

    names: list[str] = []
    for index, stat in enumerate(data, start=1):
        if not isinstance(stat, dict):
            add_finding(findings, "error", project, path, f"Statistic {index} must be an object")
            continue
        missing = sorted(STAT_FIELDS - stat.keys())
        if missing:
            add_finding(findings, "error", project, path, f"Statistic {index} missing fields: {missing}")
        name = str(stat.get("name", ""))
        names.append(name.casefold())
        minimum = stat.get("minimum")
        maximum = stat.get("maximum")
        default = stat.get("default")
        if all(isinstance(value, (int, float)) for value in (minimum, maximum, default)):
            if not minimum <= default <= maximum:
                add_finding(
                    findings,
                    "error",
                    project,
                    path,
                    f"Statistic '{name}' default must be between minimum and maximum",
                )
        else:
            add_finding(
                findings,
                "error",
                project,
                path,
                f"Statistic '{name or index}' min, max, and default must be numeric",
            )
        for key in ("increase_conditions", "decrease_conditions", "threshold_effects", "related_endings_or_unlocks"):
            if key in stat and not stat[key]:
                add_finding(findings, "error", project, path, f"Statistic '{name}' has empty {key}")

    if "money" not in names:
        add_finding(findings, "error", project, path, "One statistic must be named Money")
    if len(names) != len(set(names)):
        add_finding(findings, "error", project, path, "Statistic names must be unique")


def validate_characters(project: str, path: Path, data: Any, findings: list[Finding]) -> None:
    if not isinstance(data, list) or not data:
        add_finding(findings, "error", project, path, "Characters must be a non-empty list")
        return
    for index, character in enumerate(data, start=1):
        if not isinstance(character, dict):
            add_finding(findings, "error", project, path, f"Character {index} must be an object")
            continue
        missing = sorted(CHARACTER_FIELDS - character.keys())
        if missing:
            add_finding(findings, "error", project, path, f"Character {index} missing fields: {missing}")


def validate_endings(project: str, path: Path, data: Any, findings: list[Finding]) -> None:
    if not isinstance(data, list) or not data:
        add_finding(findings, "error", project, path, "Endings must be a non-empty list")
        return
    attainable = False
    for index, ending in enumerate(data, start=1):
        if not isinstance(ending, dict):
            add_finding(findings, "error", project, path, f"Ending {index} must be an object")
            continue
        missing = sorted(ENDING_FIELDS - ending.keys())
        if missing:
            add_finding(findings, "error", project, path, f"Ending {index} missing fields: {missing}")
        if ending.get("attainable_without_all_secrets") is True:
            attainable = True
        for key in ("required_conditions", "required_events"):
            if key in ending and not ending[key]:
                add_finding(findings, "error", project, path, f"Ending {index} has empty {key}")
    if not attainable:
        add_finding(
            findings,
            "error",
            project,
            path,
            "At least one ending must be attainable without discovering every secret",
        )


def validate_continuity(project: str, path: Path, data: Any, findings: list[Finding]) -> None:
    if not isinstance(data, dict):
        add_finding(findings, "error", project, path, "Continuity ledger must be an object")
        return
    missing = sorted(CONTINUITY_FIELDS - data.keys())
    if missing:
        add_finding(findings, "error", project, path, f"Continuity ledger missing fields: {missing}")
    if data.get("private") is not True:
        add_finding(findings, "error", project, path, "Continuity ledger must be marked private")


def validate_responses(project: str, path: Path, data: Any, limit: int, findings: list[Finding]) -> None:
    if not isinstance(data, list) or len(data) != 3:
        add_finding(findings, "error", project, path, "Response suggestions must contain exactly 3 entries")
        return
    for index, response in enumerate(data, start=1):
        if not isinstance(response, str) or not response.strip():
            add_finding(findings, "error", project, path, f"Response suggestion {index} must be text")
            continue
        if len(response) > limit:
            add_finding(
                findings,
                "error",
                project,
                path,
                f"Response suggestion {index} has {len(response)} characters; limit is {limit}",
            )


def validate_project(project_dir: Path) -> list[Finding]:
    findings: list[Finding] = []
    manifest_path = project_dir / "project.json"
    try:
        manifest = load_json(manifest_path)
    except ValueError as exc:
        return [Finding("error", project_dir.name, str(manifest_path), str(exc))]

    if not isinstance(manifest, dict):
        return [Finding("error", project_dir.name, str(manifest_path), "Manifest must be an object")]

    validate_manifest(project_dir, manifest, findings)
    project = str(manifest.get("slug", project_dir.name))
    limits = manifest.get("character_limits", {}) if isinstance(manifest.get("character_limits"), dict) else {}
    modules = manifest.get("modules", {}) if isinstance(manifest.get("modules"), dict) else {}

    text_limits = {
        "story_description": limits.get("story_description"),
        "prologue": limits.get("prologue"),
        "opening_scene": limits.get("opening_scene"),
        "play_guide": limits.get("play_guide"),
        "qa_report": None,
    }

    for module_name, limit in text_limits.items():
        relative = modules.get(module_name)
        if not isinstance(relative, str):
            continue
        path = project_dir / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        validate_text_module(project, module_name, path, text, limit, findings)

    json_modules = {
        "response_suggestions": validate_responses,
        "statistics": validate_statistics,
        "characters": validate_characters,
        "endings": validate_endings,
        "continuity_ledger": validate_continuity,
    }

    for module_name, validator in json_modules.items():
        relative = modules.get(module_name)
        if not isinstance(relative, str):
            continue
        path = project_dir / relative
        if not path.is_file():
            continue
        try:
            data = load_json(path)
        except ValueError as exc:
            add_finding(findings, "error", project, path, str(exc))
            continue
        if module_name == "response_suggestions":
            validator(project, path, data, int(limits.get("response_suggestion", 400)), findings)
        else:
            validator(project, path, data, findings)

    return findings


def collect_findings(library_root: Path) -> list[Finding]:
    project_dirs = list(iter_project_dirs(library_root))
    if not project_dirs:
        return [Finding("error", "library", str(library_root), "No project packages found")]
    findings: list[Finding] = []
    for project_dir in project_dirs:
        findings.extend(validate_project(project_dir))
    return findings


def print_findings(findings: list[Finding], strict: bool) -> int:
    for finding in findings:
        print(f"{finding.severity.upper():7} {finding.project}: {finding.message} [{finding.path}]")
    errors = [finding for finding in findings if finding.severity == "error"]
    warnings = [finding for finding in findings if finding.severity == "warning"]
    print(f"\nSummary: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors or (strict and warnings) else 0


def build_index(library_root: Path) -> dict[str, Any]:
    projects: list[dict[str, Any]] = []
    for project_dir in iter_project_dirs(library_root):
        if project_dir.name == "_template":
            continue
        manifest = load_json(project_dir / "project.json")
        projects.append(
            {
                "slug": manifest.get("slug"),
                "title": manifest.get("title"),
                "status": manifest.get("status"),
                "creation_mode": manifest.get("creation_mode"),
                "genre": manifest.get("genre"),
                "content_rating": manifest.get("content_rating"),
                "updated_at": manifest.get("updated_at"),
                "path": f"projects/{project_dir.name}",
            }
        )
    projects.sort(key=lambda item: (str(item.get("title", "")).casefold(), str(item.get("slug", ""))))
    return {"generated_by": "tools/ooc.py", "projects": projects, "schema_version": 1}


def command_validate(args: argparse.Namespace) -> int:
    root = Path(args.library).resolve()
    return print_findings(collect_findings(root), strict=args.strict)


def command_index(args: argparse.Namespace) -> int:
    root = Path(args.library).resolve()
    index_path = root / "index.json"
    expected = dump_json(build_index(root))
    if args.check:
        actual = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
        if actual != expected:
            print(f"Index is stale: {index_path}")
            return 1
        print(f"Index is current: {index_path}")
        return 0
    index_path.write_text(expected, encoding="utf-8")
    print(f"Wrote {index_path}")
    return 0


def command_new(args: argparse.Namespace) -> int:
    root = Path(args.library).resolve()
    template = root / "projects" / "_template"
    destination = root / "projects" / args.slug
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.slug):
        print("Slug must use lowercase letters, numbers, and hyphens", file=sys.stderr)
        return 2
    if destination.exists():
        print(f"Project already exists: {destination}", file=sys.stderr)
        return 2
    if not template.is_dir():
        print(f"Template not found: {template}", file=sys.stderr)
        return 2

    shutil.copytree(template, destination)
    manifest_path = destination / "project.json"
    manifest = load_json(manifest_path)
    manifest.update(
        {
            "slug": args.slug,
            "title": args.title,
            "status": "draft",
            "genre": args.genre,
            "updated_at": date.today().isoformat(),
        }
    )
    manifest_path.write_text(dump_json(manifest), encoding="utf-8")
    print(f"Created {destination}")
    print("Next: replace template content, run validation, then rebuild the index.")
    return 0


def command_qa(args: argparse.Namespace) -> int:
    root = Path(args.library).resolve()
    findings = collect_findings(root)
    projects: dict[str, dict[str, Any]] = {}
    for finding in findings:
        project = projects.setdefault(finding.project, {"errors": [], "warnings": []})
        project[f"{finding.severity}s"].append(asdict(finding))

    report = {
        "library": str(root),
        "ready": not any(finding.severity == "error" for finding in findings),
        "error_count": sum(finding.severity == "error" for finding in findings),
        "warning_count": sum(finding.severity == "warning" for finding in findings),
        "projects": projects,
    }
    print(dump_json(report), end="")
    return 0 if report["ready"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage the OOC content library")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="Validate project packages")
    validate_parser.add_argument("library", nargs="?", default="library")
    validate_parser.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    validate_parser.set_defaults(handler=command_validate)

    index_parser = subparsers.add_parser("index", help="Build or verify the library index")
    index_parser.add_argument("library", nargs="?", default="library")
    index_parser.add_argument("--check", action="store_true", help="Fail if the index is stale")
    index_parser.set_defaults(handler=command_index)

    new_parser = subparsers.add_parser("new", help="Create a project from the canonical template")
    new_parser.add_argument("slug")
    new_parser.add_argument("--title", required=True)
    new_parser.add_argument("--genre", default="OTHER")
    new_parser.add_argument("--library", default="library")
    new_parser.set_defaults(handler=command_new)

    qa_parser = subparsers.add_parser("qa", help="Emit a machine-readable QA report")
    qa_parser.add_argument("library", nargs="?", default="library")
    qa_parser.set_defaults(handler=command_qa)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
