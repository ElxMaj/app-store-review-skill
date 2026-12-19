#!/usr/bin/env python3
"""Read-only static evidence collector for iOS and iPadOS App Store review.

The scanner intentionally prefers a missed heuristic over a noisy accusation.
It uses only the Python standard library and never edits the project it scans.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import plistlib
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
from xml.parsers.expat import ExpatError

from render_app_store_report import archive_tables, render_report_html
from ios_platform_review import ArchiveEvidence, collect_platform_review, read_archive


VERSION = "2.1.21"
POLICY_VERIFIED_AT = "2026-10-09"

DEFAULT_IGNORED_DIRS = {
    ".git",
    ".agents",
    ".claude",
    ".codex",
    ".hg",
    ".svn",
    ".build",
    ".dart_tool",
    ".expo",
    ".next",
    ".turbo",
    ".yarn",
    "DerivedData",
    "Pods",
    "build",
    "dist",
    "node_modules",
    "vendor",
}

DEPENDENCY_DIRS = {"Pods", "node_modules", ".build", "Carthage", "vendor"}

# These exclusions apply even when dependency scanning is enabled.
PRIVATE_DIRS = {".aws", ".gnupg", ".ssh", ".secrets", "review_information"}
PRIVATE_SUFFIXES = {".pem", ".p8", ".p12", ".pfx", ".key", ".jks", ".keystore", ".keychain-db"}


def private_input(path: Path) -> bool:
    name = path.name.casefold()
    return (any(part.casefold() in PRIVATE_DIRS for part in path.parts)
            or path.suffix.casefold() in PRIVATE_SUFFIXES
            or name in {".netrc", ".npmrc", ".env", "id_rsa", "id_ed25519"}
            or name.startswith(".env.")
            or name.split(".", 1)[0] in {"credentials", "secrets", "demo_password", "demo_user"})


TEXT_SUFFIXES = {
    ".c",
    ".cc",
    ".cpp",
    ".dart",
    ".entitlements",
    ".gradle",
    ".h",
    ".html",
    ".java",
    ".js",
    ".json",
    ".jsx",
    ".kt",
    ".m",
    ".md",
    ".mm",
    ".pbxproj",
    ".plist",
    ".properties",
    ".strings",
    ".storyboard",
    ".swift",
    ".toml",
    ".ts",
    ".tsx",
    ".xib",
    ".xcconfig",
    ".xml",
    ".yaml",
    ".yml",
}

SOURCE_SUFFIXES = {
    ".c",
    ".cc",
    ".cpp",
    ".dart",
    ".h",
    ".java",
    ".js",
    ".jsx",
    ".kt",
    ".m",
    ".mm",
    ".swift",
    ".ts",
    ".tsx",
}

USER_FACING_SUFFIXES = {".dart", ".js", ".jsx", ".strings", ".storyboard", ".swift", ".tsx", ".xib"}

ASSET_SUFFIXES = {".gif", ".jpeg", ".jpg", ".lottie", ".m4a", ".mp3", ".png", ".svg", ".wav", ".webp"}

ASSISTANT_ARTIFACT_PATTERNS = (
    "CLAUDE.md",
    "AGENTS.md",
    ".cursorrules",
    ".windsurfrules",
    ".cursor/",
    ".claude/",
    ".aider",
)

METADATA_FILENAMES = {
    "description.txt": "description",
    "keywords.txt": "keywords",
    "name.txt": "name",
    "promotional_text.txt": "promotional_text",
    "release_notes.txt": "release_notes",
    "subtitle.txt": "subtitle",
}
METADATA_FIELDS = frozenset(METADATA_FILENAMES.values())
PRICING_RULE_FIELDS = frozenset({"keywords", "name", "promotional_text", "subtitle"})
MAX_METADATA_BYTES = 2_000_000
PRICE_CATEGORIES = (
    "free-claim",
    "no-cost-claim",
    "discount-claim",
    "percent-off",
    "save-amount",
    "currency-amount",
)
PRICE_PATTERNS = {
    "free-claim": re.compile(
        r"\b(?:\d{1,3}\s*%\s*free(?![-\s]+(?:range\b|(?:from|of)[-\s]+(?:ads?|advertising|tracking|trackers?)\b))|"
        r"always[-\s]+free(?![-\s]+(?:range\b|(?:from|of)[-\s]+(?:ads?|advertising|tracking|trackers?)\b))|"
        r"completely[-\s]+free(?![-\s]+(?:range\b|(?:from|of)[-\s]+(?:ads?|advertising|tracking|trackers?)\b))|"
        r"free[-\s]+of[-\s]+charge|free[-\s]+from[-\s]+fees?|"
        r"free[-\s]+trial|free[-\s]+to[-\s]+play|free[-\s]+to[-\s]+use)\b"
    ),
    "no-cost-claim": re.compile(r"\b(?:(?:at\s+)?no|zero)\s+cost\b"),
    "discount-claim": re.compile(
        r"\b(?:on\s+sale|sale\s+price|discounted\s+(?:price|plan|service))\b"
    ),
    "percent-off": re.compile(r"\b\d{1,3}(?:[.,]\d+)?\s*%\s*(?:-\s*)?off\b"),
    "save-amount": re.compile(
        r"\bsave\s+(?:[$€£]\s*\d+(?:[.,]\d{1,2})?|"
        r"\d+(?:[.,]\d{1,2})?\s*[$€£]|"
        r"(?:usd|eur|gbp|cad|aud)\s+\d+(?:[.,]\d{1,2})?|"
        r"\d+(?:[.,]\d{1,2})?\s+(?:usd|eur|gbp|cad|aud))\b"
    ),
    "currency-amount": re.compile(
        r"(?:[$€£]\s*\d+(?:[.,]\d{1,2})?|"
        r"\b\d+(?:[.,]\d{1,2})?\s*[$€£]|"
        r"\b(?:usd|eur|gbp|cad|aud)\s+\d+(?:[.,]\d{1,2})?\b|"
        r"\b\d+(?:[.,]\d{1,2})?\s+(?:usd|eur|gbp|cad|aud)\b)"
    ),
}
AMBIGUOUS_FREE_PATTERN = re.compile(
    r"(?<![a-z-])free(?![a-z]|[-\s]+(?:range|from|of)\b)"
)
SAFE_LOCALE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


@dataclass(frozen=True)
class Evidence:
    path: str
    line: Optional[int]
    signal: str


@dataclass(frozen=True)
class MetadataInput:
    path: Path
    field: str
    locale: str
    display_path: str


@dataclass
class Finding:
    id: str
    severity: str
    title: str
    guideline: str
    evidence_confidence: str
    evidence: List[Evidence]
    reason: str
    fix: str
    verification: str


@dataclass
class TextFile:
    path: Path
    relative: str
    text: str
    lines: List[str]


class ScanContext:
    def __init__(
        self,
        root: Path,
        include_dependencies: bool,
        compare_roots: Sequence[Path],
        archive: Optional[Path],
        metadata_specs: Sequence[str] = (),
        metadata_roots: Sequence[Path] = (),
    ) -> None:
        self.root = root.resolve()
        self.include_dependencies = include_dependencies
        self.compare_roots = [path.resolve() for path in compare_roots]
        self.archive = archive.resolve() if archive else None
        self.metadata_specs = tuple(metadata_specs)
        self.metadata_roots = tuple(metadata_roots)
        self.metadata_inputs: List[MetadataInput] = []
        self.metadata_contents: Dict[MetadataInput, str] = {}
        self.metadata_files_discovered = 0
        self.metadata_files_skipped = 0
        self.files: List[Path] = []
        self.text_files: List[TextFile] = []
        self.findings: List[Finding] = []
        self.manual_checks: List[Dict[str, str]] = []
        self.limitations: List[str] = []
        self.frameworks: List[str] = []
        self.native_ios_root: Optional[str] = None
        self.targets: List[Dict[str, str]] = []
        self.bundle_identifiers: List[Dict[str, str]] = []
        self.config_values: Dict[str, List[Tuple[Any, Evidence]]] = defaultdict(list)
        self.privacy_categories: Dict[str, List[Evidence]] = defaultdict(list)

    def rel(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return path.as_posix()

    def add_finding(self, finding: Finding) -> None:
        existing = next((item for item in self.findings if item.id == finding.id), None)
        if existing:
            seen = {(e.path, e.line, e.signal) for e in existing.evidence}
            for evidence in finding.evidence:
                key = (evidence.path, evidence.line, evidence.signal)
                if key not in seen:
                    existing.evidence.append(evidence)
                    seen.add(key)
            return
        self.findings.append(finding)

    def add_manual(self, check_id: str, title: str, reason: str, verification: str) -> None:
        if any(item["id"] == check_id for item in self.manual_checks):
            return
        self.manual_checks.append(
            {"id": check_id, "title": title, "reason": reason, "verification": verification}
        )


def safe_read_text(path: Path, max_bytes: int = 2_000_000) -> Optional[str]:
    try:
        if path.stat().st_size > max_bytes:
            return None
        data = path.read_bytes()
    except (OSError, PermissionError):
        return None
    if b"\x00" in data[:4096]:
        return None
    return data.decode("utf-8", errors="replace")


def metadata_display_path(path: Path, root: Path, field: str, locale: str) -> str:
    try:
        return path.relative_to(root.resolve()).as_posix()
    except ValueError:
        disambiguator = hashlib.sha256(path.as_posix().encode("utf-8")).hexdigest()[:12]
        return f"external-metadata/{locale}/{field}/{disambiguator}/{path.name}"


def parse_metadata_spec(value: str, root: Path) -> MetadataInput:
    if "=" not in value:
        raise ValueError("metadata spec must use FIELD[:LOCALE]=PATH")
    field_locale, raw_path = value.split("=", 1)
    field_locale = field_locale.strip()
    raw_path = raw_path.strip()
    if not field_locale or not raw_path:
        raise ValueError("metadata spec must use FIELD[:LOCALE]=PATH")
    if ":" in field_locale:
        field, locale = field_locale.split(":", 1)
        if not locale or not SAFE_LOCALE_PATTERN.fullmatch(locale):
            raise ValueError(f"invalid metadata locale: {locale or '(empty)'}")
    else:
        field, locale = field_locale, "unspecified"
    if field not in METADATA_FIELDS:
        supported = ", ".join(sorted(METADATA_FIELDS))
        raise ValueError(f"unsupported metadata field: {field}; expected one of: {supported}")

    path = Path(raw_path).expanduser()
    if not path.is_absolute():
        path = root / path
    path = path.resolve()
    if private_input(path):
        raise ValueError("Provide a sanitized metadata file outside credential stores.")
    if not path.exists():
        raise ValueError(f"metadata file does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"metadata path is not a file: {path}")
    return MetadataInput(path, field, locale, metadata_display_path(path, root, field, locale))


def collect_metadata_inputs(ctx: ScanContext) -> None:
    conventional_root = ctx.root / "fastlane" / "metadata"
    roots = list(ctx.metadata_roots)
    if conventional_root.is_dir() and not conventional_root.is_symlink() and not conventional_root.parent.is_symlink():
        roots.append(conventional_root)

    discovered: List[MetadataInput] = []
    resolved_roots = sorted({path.expanduser().resolve() for path in roots}, key=lambda path: path.as_posix())
    for metadata_root in resolved_roots:
        if any(part.casefold() in PRIVATE_DIRS for part in metadata_root.parts):
            raise ValueError("Provide sanitized metadata outside credential stores.")
        if not metadata_root.exists():
            raise ValueError(f"metadata root does not exist: {metadata_root}")
        if not metadata_root.is_dir():
            raise ValueError(f"metadata root is not a directory: {metadata_root}")
        locale_directories = sorted(
            (
                path
                for path in metadata_root.iterdir()
                if path.is_dir()
                and not path.is_symlink()
                and path.name.casefold() not in PRIVATE_DIRS
                and SAFE_LOCALE_PATTERN.fullmatch(path.name)
            ),
            key=lambda path: path.name,
        )
        for locale_directory in locale_directories:
            locale = locale_directory.name
            for filename, field in sorted(METADATA_FILENAMES.items()):
                candidate = locale_directory / filename
                if candidate.is_symlink() or not candidate.is_file():
                    continue
                path = candidate.resolve()
                discovered.append(
                    MetadataInput(
                        path,
                        field,
                        locale,
                        metadata_display_path(path, ctx.root, field, locale),
                    )
                )

    explicit = [parse_metadata_spec(value, ctx.root) for value in sorted(ctx.metadata_specs)]
    explicit_keys = {(item.path, item.field, item.locale) for item in explicit}
    unique: Dict[Tuple[Path, str, str], MetadataInput] = {}
    for metadata_input in discovered + explicit:
        key = (metadata_input.path, metadata_input.field, metadata_input.locale)
        unique.setdefault(key, metadata_input)
    inputs = sorted(
        unique.values(),
        key=lambda item: (item.display_path, item.field, item.locale, item.path.as_posix()),
    )
    ctx.metadata_files_discovered = len(inputs)
    ctx.metadata_inputs = []
    ctx.metadata_contents = {}
    ctx.metadata_files_skipped = 0
    for metadata_input in inputs:
        text = safe_read_text(metadata_input.path, max_bytes=MAX_METADATA_BYTES)
        if text is None:
            key = (metadata_input.path, metadata_input.field, metadata_input.locale)
            if key in explicit_keys:
                raise ValueError(
                    "explicit metadata file could not be scanned because it is unreadable, "
                    f"binary, or larger than {MAX_METADATA_BYTES} bytes: "
                    f"{metadata_input.display_path}"
                )
            ctx.metadata_files_skipped += 1
            continue
        ctx.metadata_inputs.append(metadata_input)
        ctx.metadata_contents[metadata_input] = text
    if ctx.metadata_files_skipped:
        count = ctx.metadata_files_skipped
        subject = "file was" if count == 1 else "files were"
        ctx.limitations.append(
            f"{count} auto-discovered metadata {subject} skipped because they were unreadable, "
            f"binary, or larger than {MAX_METADATA_BYTES} bytes."
        )


def normalize_metadata_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = re.sub(r"[\u2010-\u2015\u2212\ufe58\ufe63\uff0d]", "-", normalized)
    return re.sub(r"[\s\u2007\u200b\u202f\u2060]+", " ", normalized).strip()


def scan_metadata_lengths(ctx: ScanContext) -> None:
    """Check localized App Information without echoing the submitted copy."""
    for item in ctx.metadata_inputs:
        if item.field not in {"name", "subtitle"}:
            continue
        value = unicodedata.normalize("NFC", ctx.metadata_contents[item].lstrip("\ufeff").strip())
        minimum = 2 if item.field == "name" else 0
        if minimum <= len(value) <= 30:
            continue
        # Code points can overcount emoji sequences and combined characters.
        bounds = "2–30" if minimum else "at most 30"
        ctx.add_finding(Finding(
            f"ASR-METADATA-LENGTH-{item.field.upper()}", "warning",
            f"Check localized {item.field} length", "App Store Connect • App information",
            "official", [Evidence(item.display_path, 1,
                f"field={item.field}; locale={item.locale}; NFC code points={len(value)}")],
            f"App Store Connect specifies {bounds} characters for this field. "
            "Local Unicode counts can differ from the store counter. "
            "https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/",
            "Adjust only the affected localization if the store confirms the limit.",
            "Check the field counter in App Store Connect and verify the saved value.",
        ))


def scan_metadata_pricing(ctx: ScanContext) -> None:
    if any(item.field in PRICING_RULE_FIELDS for item in ctx.metadata_inputs):
        language_limitation = (
            "Metadata pricing-language detection uses English lexical rules and is incomplete "
            "for other languages."
        )
        if language_limitation not in ctx.limitations:
            ctx.limitations.append(language_limitation)
    blocker_evidence: List[Evidence] = []
    warning_evidence: List[Evidence] = []
    for metadata_input in ctx.metadata_inputs:
        if metadata_input.field not in PRICING_RULE_FIELDS:
            continue
        text = ctx.metadata_contents[metadata_input]
        for line_number, line in enumerate(text.splitlines() or [""], start=1):
            normalized = normalize_metadata_text(line)
            matched_category = next(
                (
                    category
                    for category in PRICE_CATEGORIES
                    if PRICE_PATTERNS[category].search(normalized)
                ),
                None,
            )
            if matched_category:
                blocker_evidence.append(
                    Evidence(
                        metadata_input.display_path,
                        line_number,
                        "Pricing-language rule matched; "
                        f"field={metadata_input.field}; locale={metadata_input.locale}; "
                        f"category={matched_category}",
                    )
                )
            elif AMBIGUOUS_FREE_PATTERN.search(normalized):
                warning_evidence.append(
                    Evidence(
                        metadata_input.display_path,
                        line_number,
                        "Pricing-language rule matched; "
                        f"field={metadata_input.field}; locale={metadata_input.locale}; "
                        "category=ambiguous-free",
                    )
                )

    evidence_key = lambda item: (item.path, -1 if item.line is None else item.line, item.signal)
    blocker_evidence.sort(key=evidence_key)
    warning_evidence.sort(key=evidence_key)
    if blocker_evidence:
        ctx.add_finding(
            Finding(
                "ASR-METADATA-PRICE-237",
                "blocker",
                "Pricing language found in restricted App Store metadata",
                "2.3.7",
                "official",
                blocker_evidence,
                "Names, subtitles, keywords, and promotional text must not advertise app or service pricing.",
                "Remove the pricing claim from every affected field and localization. Keep any accurate price-change context in an appropriate description when relevant.",
                "Re-export the live metadata and confirm each affected localization no longer contains the claim.",
            )
        )
    if warning_evidence:
        ctx.add_finding(
            Finding(
                "ASR-METADATA-PRICE-237-REVIEW",
                "warning",
                "Ambiguous free wording needs contextual review",
                "2.3.7",
                "official",
                warning_evidence,
                "A standalone term can describe pricing or a non-price product property, so static context is insufficient.",
                "Review each use and remove it when it advertises app or service pricing.",
                "Compare the wording with the live product and the metadata field's permitted purpose.",
            )
        )


def metadata_scan_summary(ctx: ScanContext) -> Dict[str, Any]:
    fields = sorted({item.field for item in ctx.metadata_inputs})
    return {
        "files_discovered": ctx.metadata_files_discovered,
        "files_scanned": len(ctx.metadata_inputs),
        "files_skipped": ctx.metadata_files_skipped,
        "fields": fields,
        "locales": sorted({item.locale for item in ctx.metadata_inputs}),
        "pricing_rule_fields": sorted(set(fields) & PRICING_RULE_FIELDS),
    }


def walk_files(root: Path, include_dependencies: bool = False) -> Iterable[Path]:
    ignored = DEFAULT_IGNORED_DIRS.copy()
    if include_dependencies:
        ignored -= DEPENDENCY_DIRS
    for current, directories, filenames in os.walk(root):
        directories[:] = [
            name
            for name in directories
            if name not in ignored and name.casefold() not in PRIVATE_DIRS and not name.endswith(".xcarchive")
        ]
        current_path = Path(current)
        for filename in filenames:
            path = current_path / filename
            if not private_input(path) and not path.is_symlink() and path.is_file():
                yield path


def evidence_for_match(text_file: TextFile, match: re.Match[str]) -> Evidence:
    line_number = text_file.text.count("\n", 0, match.start()) + 1
    return Evidence(text_file.relative, line_number, "Static scanner rule matched")


def first_matches(
    text_files: Iterable[TextFile], patterns: Sequence[str], limit: int = 12, flags: int = re.IGNORECASE
) -> List[Evidence]:
    compiled = [re.compile(pattern, flags) for pattern in patterns]
    found: List[Evidence] = []
    for text_file in text_files:
        if is_test_path(text_file.relative):
            continue
        for pattern in compiled:
            match = pattern.search(text_file.text)
            if match:
                found.append(evidence_for_match(text_file, match))
                break
        if len(found) >= limit:
            break
    return found


def is_test_path(relative: str) -> bool:
    lowered = relative.lower()
    parts = lowered.split("/")
    return any(part in {"test", "tests", "testing", "__tests__", "uitests"} for part in parts) or any(
        token in lowered for token in ("tests.swift", "test.swift", ".spec.", ".test.")
    )


def load_files(ctx: ScanContext) -> None:
    ctx.limitations.append("Source discovery excludes common credential files and review_information directories by name. Use sanitized inputs. Other filenames and embedded values are not screened for secrets.")
    ctx.files = sorted(walk_files(ctx.root, ctx.include_dependencies))
    for path in ctx.files:
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {
            "Podfile",
            "Package.swift",
            "pubspec.yaml",
        }:
            continue
        text = safe_read_text(path)
        if text is None:
            continue
        ctx.text_files.append(TextFile(path, ctx.rel(path), text, text.splitlines()))


def parse_json(path: Path) -> Optional[Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def discover_project(ctx: ScanContext) -> None:
    names = {path.name for path in ctx.files}
    package_jsons = [path for path in ctx.files if path.name == "package.json"]
    package_data: List[Dict[str, Any]] = []
    for path in package_jsons:
        data = parse_json(path)
        if isinstance(data, dict):
            package_data.append(data)
    package_blob = json.dumps(package_data).lower()

    pbx_files = [path for path in ctx.files if path.name == "project.pbxproj"]
    if pbx_files:
        ctx.frameworks.append("xcode")
        native_roots = []
        for path in pbx_files:
            project_dir = path.parent.parent
            native_roots.append(project_dir.parent if project_dir.parent.name == "ios" else project_dir)
            parse_targets(ctx, path)
        shortest = min(native_roots, key=lambda item: len(item.parts))
        ctx.native_ios_root = ctx.rel(shortest)

    if '"expo"' in package_blob or any(name.startswith("app.config.") for name in names):
        ctx.frameworks.append("expo")
    if '"react-native"' in package_blob:
        ctx.frameworks.append("react-native")
    pubspecs = [path for path in ctx.files if path.name == "pubspec.yaml"]
    if any(re.search(r"(?m)^\s*flutter\s*:", safe_read_text(path) or "") for path in pubspecs):
        ctx.frameworks.append("flutter")
    if not ctx.frameworks:
        ctx.frameworks.append("unknown")
        ctx.limitations.append("No Xcode, Expo, React Native, or Flutter project marker was found.")

    if any(framework in ctx.frameworks for framework in ("expo", "react-native", "flutter")) and not pbx_files:
        ctx.limitations.append(
            "No generated native Xcode project was found. Target membership, merged plist, entitlements, and archive checks remain manual."
        )


def parse_targets(ctx: ScanContext, pbx_path: Path) -> None:
    text = safe_read_text(pbx_path, max_bytes=10_000_000) or ""
    pattern = re.compile(
        r"[A-F0-9]{8,}\s+/\*\s*(?P<label>.*?)\s*\*/\s*=\s*\{\s*isa\s*=\s*PBXNativeTarget;(?P<body>.*?)\n\s*\};",
        re.DOTALL,
    )
    for match in pattern.finditer(text):
        body = match.group("body")
        name_match = re.search(r"\bname\s*=\s*(.*?);", body)
        product_match = re.search(r"\bproductType\s*=\s*(.*?);", body)
        name = strip_pbx_value(name_match.group(1)) if name_match else match.group("label").strip()
        product_type = strip_pbx_value(product_match.group(1)) if product_match else "unknown"
        target = {"name": name, "product_type": product_type, "project": ctx.rel(pbx_path)}
        if target not in ctx.targets:
            ctx.targets.append(target)


def strip_pbx_value(value: str) -> str:
    return value.strip().strip('"')


def collect_configuration(ctx: ScanContext) -> None:
    for path in ctx.files:
        if path.suffix.lower() not in {".plist", ".entitlements", ".xcprivacy"}:
            continue
        try:
            with path.open("rb") as handle:
                value = plistlib.load(handle)
        except (OSError, plistlib.InvalidFileException, ValueError, ExpatError):
            if path.name == "PrivacyInfo.xcprivacy":
                ctx.add_finding(
                    Finding(
                        "ASR-PRIVACY-004",
                        "warning",
                        "Privacy manifest could not be parsed",
                        "Privacy manifest submission requirement",
                        "official",
                        [Evidence(ctx.rel(path), None, "Invalid or unsupported plist")],
                        "A malformed manifest cannot establish Required Reason API declarations.",
                        "Open the manifest in Xcode or plutil and correct its plist structure.",
                        "Run plutil -lint on the manifest and inspect the built bundle.",
                    )
                )
            continue
        if isinstance(value, dict):
            record_config_dict(ctx, value, path)
            if path.name == "PrivacyInfo.xcprivacy":
                record_privacy_manifest(ctx, value, path)

    for text_file in ctx.text_files:
        if text_file.path.name != "project.pbxproj":
            continue
        for match in re.finditer(r"\bINFOPLIST_KEY_([A-Za-z0-9_]+)\s*=\s*(.*?);", text_file.text):
            key = match.group(1)
            raw = strip_pbx_value(match.group(2))
            ctx.config_values[key].append((raw, evidence_for_match(text_file, match)))

    collect_expo_config(ctx)


def record_config_dict(ctx: ScanContext, value: Dict[str, Any], path: Path) -> None:
    for key, item in value.items():
        ctx.config_values[key].append((item, Evidence(ctx.rel(path), None, f"Configuration key present: {key}")))


def record_privacy_manifest(ctx: ScanContext, value: Dict[str, Any], path: Path) -> None:
    entries = value.get("NSPrivacyAccessedAPITypes", [])
    if not isinstance(entries, list):
        entries = [None]
    for index, entry in enumerate(entries):
        category = entry.get("NSPrivacyAccessedAPIType") if isinstance(entry, dict) else None
        reasons = entry.get("NSPrivacyAccessedAPITypeReasons") if isinstance(entry, dict) else None
        if not (isinstance(category, str) and category.strip() and isinstance(reasons, list)
                and reasons and all(isinstance(code, str) and code.strip() for code in reasons)):
            ctx.add_finding(Finding(
                "ASR-PRIVACY-REASONS", "warning", "Incomplete Required Reason API declaration",
                "Privacy manifest submission requirement", "official",
                [Evidence(ctx.rel(path), None, f"Check NSPrivacyAccessedAPITypes[{index}]")],
                "A declaration needs a category and a nonempty array of reason codes.",
                "Identify the actual use and select approved reasons for that category.",
                "Inspect the built manifest for each affected target and compare with "
                "https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api",
            ))
            continue
        ctx.privacy_categories[category].append(
            Evidence(ctx.rel(path), None, f"Privacy manifest category at index {index}")
        )


def record_bundle_id(ctx: ScanContext, value: Any, source: str, kind: str, path: str, key: str) -> None:
    # Preserve the origin. A plug-in option does not establish a generated target.
    # Never echo unresolved substitutions, free text or other plugin settings.
    if not isinstance(value, str) or len(value) > 255 or not re.fullmatch(r"[A-Za-z0-9-]+(?:[.][A-Za-z0-9-]+)+", value):
        if source != "archive":
            return
        value = "MANUAL CHECK (unresolved)"
    ctx.bundle_identifiers.append({"identifier": value, "source": source, "kind": kind, "path": path, "key": key})


def collect_expo_config(ctx: ScanContext) -> None:
    for path in ctx.files:
        if path.name not in {"app.json", "app.config.json"}:
            continue
        data = parse_json(path)
        if not isinstance(data, dict):
            continue
        expo = data.get("expo", data)
        if not isinstance(expo, dict):
            continue
        ios = expo.get("ios", {})
        if not isinstance(ios, dict):
            continue
        if "expo" in data or "expo" in ctx.frameworks:
            prefix = "expo." if "expo" in data else ""
            record_bundle_id(ctx, ios.get("bundleIdentifier"), "authored", "app",
                             ctx.rel(path), prefix + "ios.bundleIdentifier")
            plugins = expo.get("plugins")
            for index, plugin in enumerate(plugins if isinstance(plugins, list) else []):
                if isinstance(plugin, list) and len(plugin) == 2 and isinstance(plugin[1], dict):
                    record_bundle_id(ctx, plugin[1].get("extensionBundleIdentifier"), "authored", "extension",
                                     ctx.rel(path), f"{prefix}plugins[{index}][1].extensionBundleIdentifier")
        for group in ("infoPlist", "entitlements"):
            values = ios.get(group, {})
            if isinstance(values, dict):
                for key, value in values.items():
                    ctx.config_values[key].append(
                        (value, Evidence(ctx.rel(path), None, f"Expo configuration key present: expo.ios.{group}.{key}"))
                    )
        privacy = ios.get("privacyManifests", {})
        if isinstance(privacy, dict):
            record_privacy_manifest(ctx, privacy, path)


PROTECTED_APIS: Dict[str, Tuple[Sequence[str], str, str]] = {
    "NSCameraUsageDescription": (
        (r"requestAccess\s*\(\s*for\s*:\s*\.video", r"sourceType\s*=\s*\.camera", r"VNDocumentCameraViewController",
         r"\brequestCameraPermissionsAsync\s*\(", r"\buseCameraPermissions\s*\("),
        "Camera",
        "5.1.1(ii)",
    ),
    "NSMicrophoneUsageDescription": (
        (r"\brequestMicrophonePermissionsAsync\s*\(", r"AVAudioRecorder", r"requestRecordPermission", r"SFSpeechAudioBufferRecognitionRequest"),
        "Microphone",
        "5.1.1(ii)",
    ),
    "NSPhotoLibraryUsageDescription": (
        (r"PHPhotoLibrary", r"\bPHAsset\b"),
        "Photo library",
        "5.1.1(ii)",
    ),
    "NSLocationWhenInUseUsageDescription": (
        (r"requestWhenInUseAuthorization", r"showsUserLocation\s*=\s*true"),
        "Location",
        "5.1.1(ii)",
    ),
    "NSContactsUsageDescription": ((r"CNContactStore\s*\(", r"requestAccess\s*\(\s*for\s*:\s*\.contacts"), "Contacts", "5.1.1(ii)"),
    "NSBluetoothAlwaysUsageDescription": ((r"CBCentralManager\s*\(", r"CBPeripheralManager\s*\("), "Bluetooth", "5.1.1(ii)"),
    "NSMotionUsageDescription": ((r"CMMotionManager\s*\(", r"CMPedometer\s*\("), "Motion", "5.1.1(ii)"),
    "NSSpeechRecognitionUsageDescription": ((r"SFSpeechRecognizer\s*\(",), "Speech recognition", "5.1.1(ii)"),
    "NSFaceIDUsageDescription": ((r"LAPolicy\.deviceOwnerAuthenticationWithBiometrics", r"biometryType\s*==\s*\.faceID"), "Face ID", "5.1.1(ii)"),
    "NSLocalNetworkUsageDescription": ((r"NWBrowser\s*\(", r"NWListener\s*\(", r"NetServiceBrowser"), "Local network", "5.1.1(ii)"),
    "NSUserTrackingUsageDescription": ((r"requestTrackingAuthorization", r"advertisingIdentifier"), "Tracking", "5.1.2"),
}


REQUIRED_REASON_APIS: Dict[str, Tuple[str, Sequence[str]]] = {
    "NSPrivacyAccessedAPICategoryUserDefaults": ("UserDefaults", (r"\bUserDefaults\b",)),
    "NSPrivacyAccessedAPICategoryFileTimestamp": (
        "file timestamps",
        (r"attributesOfItem", r"contentModificationDateKey", r"\bfstat\s*\(", r"\bstat\s*\("),
    ),
    "NSPrivacyAccessedAPICategorySystemBootTime": (
        "system boot time",
        (r"systemUptime", r"mach_absolute_time", r"clock_gettime_nsec_np"),
    ),
    "NSPrivacyAccessedAPICategoryDiskSpace": (
        "disk space",
        (r"volumeAvailableCapacity", r"attributesOfFileSystem", r"\bstatfs\s*\("),
    ),
    "NSPrivacyAccessedAPICategoryActiveKeyboards": (
        "active keyboards",
        (r"UITextInputMode\.activeInputModes",),
    ),
}


CROSS_PLATFORM_PERMISSION_PACKAGES: Dict[str, Tuple[str, Sequence[str]]] = {
    "NSCameraUsageDescription": (
        "camera",
        (r"expo-camera", r"react-native-vision-camera", r"camera_avfoundation"),
    ),
    "NSMicrophoneUsageDescription": (
        "microphone",
        (r"expo-audio", r"react-native-audio-recorder-player", r"record:"),
    ),
    "NSPhotoLibraryUsageDescription": (
        "photo library",
        (r"expo-media-library", r"photo_manager", r"@react-native-camera-roll/camera-roll"),
    ),
    "NSLocationWhenInUseUsageDescription": (
        "location",
        (r"expo-location", r"react-native-geolocation", r"geolocator:"),
    ),
    "NSContactsUsageDescription": (
        "contacts",
        (r"expo-contacts", r"react-native-contacts", r"contacts_service:"),
    ),
    "NSCalendarsUsageDescription": (
        "calendar",
        (r"expo-calendar", r"react-native-calendar-events"),
    ),
    "NSBluetoothAlwaysUsageDescription": (
        "Bluetooth",
        (r"react-native-ble-plx", r"flutter_blue", r"flutter_reactive_ble"),
    ),
    "NSMotionUsageDescription": (
        "motion",
        (r"expo-sensors", r"pedometer:"),
    ),
    "NSFaceIDUsageDescription": (
        "Face ID",
        (r"expo-local-authentication", r"react-native-biometrics", r"local_auth:"),
    ),
}


def scan_protected_apis(ctx: ScanContext, archive: ArchiveEvidence) -> None:
    source_files = [item for item in ctx.text_files if item.path.suffix.lower() in SOURCE_SUFFIXES]
    for key, (patterns, label, guideline) in PROTECTED_APIS.items():
        matches = first_matches(source_files, patterns)
        if not matches:
            continue
        # Authored configuration can be generated, stale or for another target.
        # Keep each built plist separate and never infer target membership from a regex.
        values = ctx.config_values.get(key, [])
        if archive.bundles:
            values = [(bundle["values"].get(key), Evidence("archive:" + bundle["path"], None,
                       f"Check {key} in {bundle['kind']}")) for bundle in archive.bundles]
        missing = [ev for value, ev in values if not isinstance(value, str) or not value.strip()]
        if not values or len(missing) == len(values):
            scope = "readable archive plists" if archive.bundles else "parsed source configuration"
            ctx.add_finding(Finding(
                f"ASR-PERM-{stable_suffix(key)}", "warning",
                f"Verify {label.lower()} access and {key}", guideline, "official",
                matches + missing,
                f"A {label.lower()} API pattern matched but {scope} did not show a usable {key}. "
                "A source match alone cannot establish release reachability.",
                f"If the release requests access, set {key} in the owning target's configuration.",
                "Map the call to its target, inspect the merged release plist and exercise the feature on a clean install.",
            ))
        elif missing or (not archive.bundles and len(ctx.targets) > 1):
            ctx.add_manual(
                f"ASR-MANUAL-PERM-{stable_suffix(key)}", f"Map {key} to the calling target",
                "A declaration in one target cannot establish coverage for another.",
                "Confirm which target calls the API and inspect its merged Info.plist. "
                + " ".join(ev.path for ev in missing[:12]),
            )
        for value, evidence in values:
            if isinstance(value, str) and value.strip() and vague_purpose_string(value):
                ctx.add_finding(Finding(
                    f"ASR-PERM-QUALITY-{stable_suffix(key)}", "warning",
                    f"Review the wording of {key}", guideline, "inference", [evidence],
                    "The purpose string appears generic. Check the actual localized prompt.",
                    "Name the feature, the data and the benefit to the user.",
                    "Trigger the permission on a clean install in each supported localization.",
                ))


def scan_cross_platform_permissions(ctx: ScanContext, archive: ArchiveEvidence) -> None:
    manifests = [
        item
        for item in ctx.text_files
        if item.path.name in {"package.json", "pubspec.yaml", "Podfile", "Podfile.lock", "Package.swift"}
    ]
    for key, (label, patterns) in CROSS_PLATFORM_PERMISSION_PACKAGES.items():
        matches = first_matches(manifests, patterns, limit=8)
        if not matches:
            continue
        if archive.bundles:
            if any(isinstance(b["values"].get(key), str) and b["values"][key].strip()
                   for b in archive.bundles):
                continue
        elif key in ctx.config_values:
            continue
        if any(f.id == f"ASR-PERM-{stable_suffix(key)}" for f in ctx.findings):
            continue
        ctx.add_finding(
            Finding(
                f"ASR-PERM-PACKAGE-{stable_suffix(key)}",
                "warning",
                f"{label.capitalize()} package needs resolved permission review",
                "5.1.1(ii)",
                "official",
                matches,
                f"A dependency capable of requesting {label} access is installed, but {key} was not found in the selected configuration. Installed packages can be unused or configured by a plugin, so this is not a confirmed invocation.",
                f"Confirm whether the release build invokes {label} access. If it does, add a feature-specific {key} at the authored configuration source.",
                "Inspect the resolved native configuration or archive and trigger the feature on a clean install.",
            )
        )


def stable_suffix(value: str) -> str:
    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()[:6].upper()
    return digest


def vague_purpose_string(value: str) -> bool:
    lowered = value.lower()
    generic = any(phrase in lowered for phrase in ("access needed", "requires access", "need access"))
    return generic or lowered.strip(" .") in {"required", "permission", "access", "needed", "todo"}


def scan_privacy_manifests(ctx: ScanContext) -> None:
    source_files = [item for item in ctx.text_files if item.path.suffix.lower() in SOURCE_SUFFIXES]
    for category, (label, patterns) in REQUIRED_REASON_APIS.items():
        matches = first_matches(source_files, patterns)
        if not matches:
            continue
        if category not in ctx.privacy_categories:
            ctx.add_finding(
                Finding(
                    f"ASR-PRIVACY-{stable_suffix(category)}",
                    "warning",
                    f"Verify Required Reason API declaration for {label}",
                    "Privacy manifest submission requirement",
                    "official",
                    matches,
                    f"A {label} pattern matched without a complete declaration for {category}. Confirm shipping use and generated manifests.",
                    "Add the category with an Apple-approved reason that accurately matches the use. Configure every executable target that contains the API.",
                    "Validate each built app and extension bundle, then upload through App Store Connect validation.",
                )
            )
    if ctx.privacy_categories:
        ctx.add_manual(
            "ASR-MANUAL-TARGET-MANIFEST",
            "Verify privacy manifest target membership",
            "A nonempty reason list does not prove code eligibility, actual use or target membership.",
            "Inspect the release archive for a privacy manifest in each relevant app and extension bundle.",
        )


def scan_completeness(ctx: ScanContext) -> None:
    candidates = [item for item in ctx.text_files if item.path.suffix.lower() in USER_FACING_SUFFIXES]
    operational = [
        item
        for item in ctx.text_files
        if item.path.suffix.lower()
        in SOURCE_SUFFIXES.union({".json", ".pbxproj", ".plist", ".strings", ".storyboard", ".xib"})
    ]
    placeholder_patterns = (
        r"[\"']\s*lorem ipsum",
        r"[\"'][^\"'\n]{0,60}\bcoming soon\b",
        r"[\"']\s*(?:placeholder|sample text|your app name)\s*[\"']",
    )
    matches = first_matches(candidates, placeholder_patterns, limit=12)
    if matches:
        ctx.add_finding(
            Finding(
                "ASR-COMPLETE-001",
                "warning",
                "Potential user-visible placeholder content",
                "2.1",
                "official",
                matches,
                "Reachable placeholder or unfinished content can make the submitted app incomplete.",
                "Confirm whether each string ships and is reachable. Replace or remove every production placeholder.",
                "Exercise the release build and search localized resources and storyboards again.",
            )
        )

    url_patterns = (r"https?://(?:www\.)?(?:example\.com|yourdomain\.com|placeholder\.)",)
    url_matches = first_matches(operational, url_patterns, limit=8)
    if url_matches:
        ctx.add_finding(
            Finding(
                "ASR-COMPLETE-002",
                "warning",
                "Placeholder URL found",
                "2.1",
                "official",
                url_matches,
                "Reviewers can encounter nonfunctional support, privacy, terms, or feature links.",
                "Replace the placeholder with the production URL at the authored source of truth.",
                "Open every external link from the release build without an authenticated developer session.",
            )
        )

    ip_matches = first_matches(operational, (r"https?://(?:\d{1,3}\.){3}\d{1,3}\b",), limit=8)
    if ip_matches:
        ctx.add_finding(
            Finding(
                "ASR-NETWORK-001",
                "warning",
                "Literal IPv4 endpoint found",
                "2.1",
                "official",
                ip_matches,
                "A literal IPv4 endpoint can fail in IPv6-only environments and can indicate a local or staging dependency.",
                "Use a production hostname with DNS and ensure the service works from IPv6-only networks, unless local-device discovery is the intended feature.",
                "Test the release build on an IPv6-only network and document any local-network requirement.",
            )
        )


def scan_technical_patterns(ctx: ScanContext) -> None:
    source = [item for item in ctx.text_files if item.path.suffix.lower() in SOURCE_SUFFIXES]
    uiwebview = first_matches(source, (r"\bUIWebView\b",), limit=10)
    if uiwebview:
        ctx.add_finding(
            Finding(
                "ASR-TECH-UIWEBVIEW",
                "blocker",
                "UIWebView API found",
                "2.5.1",
                "official",
                uiwebview,
                "UIWebView is deprecated and App Store uploads must use supported web-view APIs.",
                "Migrate the shipping path to WKWebView and update dependencies that still link UIWebView.",
                "Scan the release archive and run upload validation.",
            )
        )

    dynamic = first_matches(
        source,
        (r"\bJSPatch\b", r"\bdlopen\s*\(", r"\bdlsym\s*\(", r"react-native-code-push", r"\bCodePush\b"),
        limit=12,
    )
    if dynamic:
        ctx.add_finding(
            Finding(
                "ASR-TECH-DYNAMIC-CODE",
                "warning",
                "Runtime code-update or loading signal found",
                "2.5.2",
                "official",
                dynamic,
                "The matched API or package can be used to load code after review. Its actual production behavior determines compliance.",
                "Trace the release path. Remove prohibited code loading or constrain updates so they do not change reviewed features or functionality.",
                "Inspect network behavior and the release archive, then explain any permitted interpreted-content use in review notes.",
            )
        )

    dev_endpoints = first_matches(
        source,
        (r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?", r"https?://[^\s\"']*\b(?:staging|dev)\."),
        limit=8,
    )
    if dev_endpoints:
        ctx.add_finding(
            Finding(
                "ASR-TECH-ENDPOINT",
                "warning",
                "Development endpoint found in source",
                "2.1",
                "official",
                dev_endpoints,
                "A release build that points to a local or staging backend can block review.",
                "Confirm build-configuration selection and remove production references to local or staging services.",
                "Inspect release configuration and exercise the archive on a clean device.",
            )
        )

    ats_evidence: List[Evidence] = []
    for value, evidence in ctx.config_values.get("NSAppTransportSecurity", []):
        if isinstance(value, dict) and value.get("NSAllowsArbitraryLoads") is True:
            ats_evidence.append(evidence)
    if ats_evidence:
        ctx.add_finding(
            Finding(
                "ASR-TECH-ATS",
                "warning",
                "App Transport Security allows arbitrary loads",
                "2.5.1",
                "official",
                ats_evidence,
                "A global ATS exception broadens insecure transport beyond a specific documented need.",
                "Use HTTPS and the narrowest domain-specific exception that the app genuinely requires.",
                "Inspect the merged plist and test every endpoint with the exception removed or narrowed.",
            )
        )


def scan_feature_heuristics(ctx: ScanContext) -> None:
    searchable = [item for item in ctx.text_files if item.path.suffix.lower() in SOURCE_SUFFIXES or item.path.name in {"package.json", "pubspec.yaml", "Podfile.lock", "Package.swift"}]

    social = first_matches(
        searchable,
        (r"GoogleSignIn|GIDSignIn|@react-native-google-signin", r"FBSDKLogin|LoginManager\s*\(|flutter_facebook_auth"),
        limit=8,
    )
    apple = first_matches(searchable, (r"ASAuthorizationAppleIDProvider|SignInWithApple|sign_in_with_apple|expo-apple-authentication",), limit=4)
    if social and not apple:
        ctx.add_finding(
            Finding(
                "ASR-ACCOUNT-SIWA",
                "warning",
                "Third-party login found without a Sign in with Apple signal",
                "4.8",
                "official",
                social,
                "Guideline 4.8 can require an equivalent login service, but its exceptions depend on the account model.",
                "Check the current 4.8 exceptions. If none applies, add Sign in with Apple with equivalent prominence and capability.",
                "Exercise every login option and document any exception with evidence.",
            )
        )

    signup = first_matches(searchable, (r"\b(?:signUp|signup|registerAccount|createAccount)\b", r"create_user_with_email"), limit=8)
    deletion = first_matches(searchable, (r"\b(?:deleteAccount|deleteUser|removeAccount)\b", r"account deletion", r"delete_user"), limit=8)
    if signup and not deletion:
        ctx.add_finding(
            Finding(
                "ASR-ACCOUNT-DELETE",
                "warning",
                "Account creation found without an in-app deletion signal",
                "5.1.1(v)",
                "official",
                signup,
                "Apps that support account creation generally must let users initiate deletion in the app. Static naming heuristics cannot see every implementation.",
                "Locate or add the in-app deletion route and ensure it deletes server-side data subject to disclosed retention requirements.",
                "Create an account in the release environment, delete it in-app, and verify authentication and retained data afterward.",
            )
        )

    iap = first_matches(searchable, (r"\bStoreKit\b", r"react-native-iap", r"in_app_purchase", r"RevenueCat|Purchases\.configure", r"expo-in-app-purchases"), limit=8)
    restore = first_matches(searchable, (r"restoreCompletedTransactions|restorePurchases|syncPurchases|Transaction\.currentEntitlements",), limit=8)
    if iap and not restore:
        ctx.add_finding(
            Finding(
                "ASR-IAP-RESTORE",
                "warning",
                "In-app purchase code found without a restore signal",
                "3.1.1 and 3.1.2",
                "official",
                iap,
                "Restorable purchases need a usable restoration path. Consumable-only products can be an exception to this heuristic.",
                "Classify every product and add a visible restore or entitlement-sync path where required.",
                "Test purchases and restore with a sandbox account on a clean install.",
            )
        )
    if iap:
        price_matches = first_matches(
            [item for item in searchable if item.path.suffix.lower() in USER_FACING_SUFFIXES],
            (r"[\"'][^\"'\n]{0,40}(?:\$|€|£)\s?\d+(?:[.,]\d{2})?[^\"'\n]*[\"']",),
            limit=10,
        )
        if price_matches:
            ctx.add_finding(
                Finding(
                    "ASR-IAP-PRICE",
                    "warning",
                    "Hardcoded purchase price found",
                    "2.3 and 3.1.2",
                    "official",
                    price_matches,
                    "A hardcoded currency amount can disagree with the storefront price and localization.",
                    "Render the StoreKit product's localized display price and period.",
                    "Test the paywall with sandbox accounts from more than one storefront.",
                )
            )

    ai = first_matches(
        searchable,
        (
            r"api\.openai\.com|\bOpenAIClient\b|from\s+[\"']openai[\"']",
            r"api\.anthropic\.com|\bAnthropic\s*\(",
            r"generativelanguage\.googleapis\.com|GoogleGenerativeAI|GoogleGenerativeAI",
            r"\b(?:AnthropicLanguageModel|ClaudeLanguageModel|GeminiLanguageModel|GoogleLanguageModel)\b",
        ),
        limit=10,
    )
    consent = first_matches(searchable, (r"(?:ai|third.?party).{0,50}(?:consent|permission|disclosure)", r"(?:consent|permission|disclosure).{0,50}(?:ai|OpenAI|Anthropic|Gemini)"), limit=8)
    if ai and not consent:
        ctx.add_finding(
            Finding(
                "ASR-PRIVACY-AI",
                "warning",
                "Third-party AI service found without a consent signal",
                "5.1.2(i)",
                "official",
                ai,
                "If personal data is sent to the service, Apple requires clear disclosure of where it is shared and explicit permission before sharing. The scanner cannot determine the payload.",
                "Trace the payload. When personal data is shared, add provider-specific disclosure and explicit permission before the first request, then align the privacy policy and App Store answers.",
                "Use a clean account, decline permission, and confirm no personal data reaches the third-party AI endpoint.",
            )
        )

    tracking_sdk = first_matches(searchable, (r"GoogleMobileAds|GADMobileAds", r"AppsFlyerLib|AppsFlyer", r"Adjust\.appDidLaunch|react-native-adjust", r"FBSDKCoreKit|FacebookCore"), limit=8)
    att_prompt = first_matches(searchable, (r"requestTrackingAuthorization",), limit=4)
    tracking_key = "NSUserTrackingUsageDescription" in ctx.config_values
    if tracking_sdk and (not att_prompt or not tracking_key):
        ctx.add_finding(
            Finding(
                "ASR-PRIVACY-ATT",
                "warning",
                "Tracking-capable SDK needs ATT behavior review",
                "5.1.2",
                "official",
                tracking_sdk,
                "The SDK can participate in tracking, but package presence alone does not prove that the app tracks. The purpose string or authorization signal was not fully present.",
                "Determine whether the configured data use meets Apple's tracking definition. If it does, request ATT before tracking and provide the purpose string. Otherwise disable tracking behavior and align privacy answers.",
                "Inspect network calls before and after the ATT choice and compare them with App Store privacy answers.",
            )
        )

    ugc = first_matches(searchable, (r"(?:anonymous|random).{0,20}chat", r"(?:reportUser|blockUser|moderateContent)", r"\b(?:comments|user posts|chat messages)\b"), limit=8)
    if ugc:
        ctx.add_manual(
            "ASR-MANUAL-UGC",
            "Exercise UGC safety controls",
            "Source signals suggest user-generated content or chat. Static analysis cannot prove filtering, reporting, blocking, contact information, and operational response.",
            "Run each control with two accounts and review the current Guideline 1.2 requirements, including random or anonymous chat restrictions.",
        )

    health = first_matches(searchable, (r"\bHKHealthStore\b", r"\bHealthKit\b", r"health_kit_reporter"), limit=6)
    if health:
        ctx.add_manual(
            "ASR-MANUAL-HEALTH",
            "Map HealthKit read and write permissions",
            "HealthKit usage strings depend on whether the app reads, writes, or does both. Package presence alone cannot select the correct keys or validate health claims.",
            "Trace requested HealthKit types, verify the matching share and update purpose strings, inspect entitlements, and review health claims under current policy.",
        )


def scan_archive(ctx: ScanContext, archive_data: ArchiveEvidence) -> None:
    if not ctx.archive:
        ctx.add_manual(
            "ASR-MANUAL-ARCHIVE",
            "Inspect the release archive",
            "Repository contents do not prove which files, manifests, plist values, frameworks, and extensions ship.",
            "Create the release archive and rerun the scanner with --archive, then inspect merged configuration with Apple tooling.",
        )
        return
    for bundle in archive_data.bundles:
        record_bundle_id(ctx, bundle["values"].get("CFBundleIdentifier"), "archive", bundle["kind"],
                         f"archive:{ctx.archive.name}/{bundle['path']}", "CFBundleIdentifier")
    ctx.limitations.extend(archive_data.limitations)
    ctx.limitations.append("Archive inspection collects bundle metadata and file paths; executable validity, signing, provisioning, and launch have not been validated.")
    ctx.add_manual(
        "ASR-MANUAL-ARCHIVE-VALIDATION",
        "Validate the complete candidate with Apple tooling",
        "Readable bundle plists establish recorded values, not a runnable executable, valid signature, entitlement approval, or accepted upload.",
        "Inspect the complete app and every extension, then validate signing, provisioning, resources, install/launch and upload using the actual release candidate.",
    )
    artifacts: List[Evidence] = []
    bundles: Set[str] = set()
    manifests: Set[str] = set()
    for normalized in archive_data.entries:
        if ".app/" in normalized or ".appex/" in normalized:
            bundle_match = re.search(r"(.+\.(?:app|appex))/", normalized)
            if bundle_match:
                bundles.add(bundle_match.group(1))
        if normalized.endswith("PrivacyInfo.xcprivacy"):
            parent_match = re.search(r"(.+\.(?:app|appex))/[^/]*PrivacyInfo\.xcprivacy$", normalized)
            if parent_match:
                manifests.add(parent_match.group(1))
        lowered = normalized.lower()
        if any(pattern.lower() in lowered for pattern in ASSISTANT_ARTIFACT_PATTERNS):
            artifacts.append(Evidence(f"archive:{ctx.archive.name}", None, "Assistant artifact path matched"))
    if artifacts:
        ctx.add_finding(
            Finding(
                "ASR-ARCHIVE-ARTIFACT",
                "warning",
                "Assistant or internal context artifact ships in the archive",
                "2.1 quality and information exposure",
                "inference",
                artifacts[:20],
                "Internal instructions or notes add no product value and can expose private implementation context. This is not evidence of AI-authorship detection.",
                "Remove the files from Copy Bundle Resources or the packaging step at the authored source of truth.",
                "Rebuild and confirm the archive no longer contains them.",
            )
        )
    if bundles:
        missing = sorted(bundle for bundle in bundles if bundle not in manifests)
        if missing:
            ctx.add_manual(
                "ASR-MANUAL-ARCHIVE-MANIFESTS",
                "Confirm privacy manifests in built bundles",
                "Some app or extension bundles did not contain a discoverable PrivacyInfo.xcprivacy. A bundle only needs relevant declarations when its code requires them.",
                "Map Required Reason API use to these bundles and add accurate manifests where required: " + ", ".join(missing[:12]),
            )


def scan_asset_reuse(ctx: ScanContext) -> None:
    if not ctx.compare_roots:
        return
    own = hash_assets(ctx.root, ctx.include_dependencies)
    matches: List[Evidence] = []
    for compare_root in ctx.compare_roots:
        if not compare_root.exists():
            ctx.limitations.append(f"Comparison root does not exist: {compare_root}")
            continue
        other = hash_assets(compare_root, ctx.include_dependencies)
        for digest in sorted(set(own).intersection(other)):
            for own_path in own[digest][:3]:
                for other_path in other[digest][:3]:
                    matches.append(Evidence(own_path, None, "Exact content hash matched in a comparison root"))
                    if len(matches) >= 20:
                        break
                if len(matches) >= 20:
                    break
            if len(matches) >= 20:
                break
    if matches:
        ctx.add_finding(
            Finding(
                "ASR-43-ASSET-REUSE",
                "warning",
                "Exact asset reuse found across compared projects",
                "4.3",
                "documented-case",
                matches,
                "Exact reuse can support a portfolio, template, or provenance similarity concern. One documented 4.3 recovery isolated an icon change, but asset reuse is not a universal rejection rule.",
                "Determine whether each shared asset is intentional, licensed, and appropriate. Replace primary identity assets when products should be distinct.",
                "Rehash the assets and review the product pages and first-run identity side by side.",
            )
        )


def hash_assets(root: Path, include_dependencies: bool) -> Dict[str, List[str]]:
    result: Dict[str, List[str]] = defaultdict(list)
    for path in walk_files(root, include_dependencies):
        if path.suffix.lower() not in ASSET_SUFFIXES:
            continue
        try:
            if path.stat().st_size == 0 or path.stat().st_size > 50_000_000:
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            result[digest].append(path.relative_to(root).as_posix())
        except (OSError, ValueError):
            continue
    return result


def add_baseline_manual_checks(ctx: ScanContext) -> None:
    ctx.add_manual(
        "ASR-MANUAL-SDK",
        "Verify the submission SDK from the archive",
        "Archive plist evidence is collected when supplied; unresolved fields and actual upload validation remain manual. The bundled policy checked on 2026-10-09 requires Xcode 26 or later with iOS SDK 26 or later since April 28, 2026.",
        "Inspect every executable bundle's archive metadata and CI build environment, then recheck Apple's Upcoming Requirements before submission. SDK 27 adoption does not replace this dated minimum.",
    )
    ctx.add_manual(
        "ASR-MANUAL-METADATA",
        "Compare App Store metadata with the candidate build",
        "Descriptions and release notes require contextual accuracy and relevance review. Screenshots and previews containing price text require contextual visual review and are not scanned as caption fields. Local metadata files cannot prove live App Store Connect state. Other metadata, age rating, privacy answers, Accessibility Nutrition Labels, and review notes may live outside the repository.",
        "Export or open the live App Store Connect metadata and compare every claim, screenshot, and preview with the exact build.",
    )
    ctx.add_manual(
        "ASR-MANUAL-REVIEWER-PATH",
        "Execute the reviewer experience",
        "Static analysis cannot prove launch stability, demo access, purchases, server state, links, iPad layout, offline behavior, or accessibility.",
        "Run the release candidate through install, launch, login, core flow, permissions, purchases, restore, links, failure states, and iPad accessibility checks.",
    )
    ctx.add_manual(
        "ASR-MANUAL-PRIVACY",
        "Reconcile real data flows with App Store privacy answers",
        "Static SDK and endpoint signals do not establish every payload, purpose, retention rule, or third-party use.",
        "Trace production data flows, including analytics and AI providers, then update consent, policy, manifests, and App Store answers together.",
    )


def run_scan(ctx: ScanContext) -> Dict[str, Any]:
    collect_metadata_inputs(ctx)
    load_files(ctx)
    discover_project(ctx)
    collect_configuration(ctx)
    archive_data = read_archive(ctx.archive)
    scan_protected_apis(ctx, archive_data)
    scan_cross_platform_permissions(ctx, archive_data)
    scan_privacy_manifests(ctx)
    scan_completeness(ctx)
    scan_technical_patterns(ctx)
    scan_feature_heuristics(ctx)
    scan_metadata_lengths(ctx)
    scan_metadata_pricing(ctx)
    if not ctx.metadata_inputs:
        ctx.limitations.append("No typed App Store metadata input was scanned. Supplied free-form copy and live store fields still require manual review; zero scanned files does not establish metadata coverage.")
    scan_archive(ctx, archive_data)
    platform_review = collect_platform_review(ctx, archive_data)
    for item in platform_review.pop("findings"):
        item["evidence"] = [Evidence(**evidence) for evidence in item["evidence"]]
        ctx.add_finding(Finding(**item))
    scan_asset_reuse(ctx)
    add_baseline_manual_checks(ctx)

    severity_order = {"blocker": 0, "warning": 1, "info": 2}
    ctx.findings.sort(key=lambda item: (severity_order.get(item.severity, 9), item.id))
    ctx.manual_checks.sort(key=lambda item: item["id"])
    counts = {
        "blocker": sum(item.severity == "blocker" for item in ctx.findings),
        "warning": sum(item.severity == "warning" for item in ctx.findings),
        "manual_check": len(ctx.manual_checks),
        "info": sum(item.severity == "info" for item in ctx.findings),
    }
    if counts["blocker"]:
        verdict = "NOT READY"
    elif counts["warning"] or counts["manual_check"]:
        verdict = "NEEDS REVIEW"
    else:
        verdict = "NO STATIC BLOCKERS FOUND"

    return {
        "schema_version": "1.2",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "root": str(ctx.root),
        "verdict": verdict,
        "policy_verified_at": POLICY_VERIFIED_AT,
        "project": {
            "frameworks": sorted(set(ctx.frameworks)),
            "native_ios_root": ctx.native_ios_root,
            "targets": ctx.targets,
            "bundle_identifiers": ctx.bundle_identifiers,
        },
        "metadata_scan": metadata_scan_summary(ctx),
        "platform_review": platform_review,
        "counts": counts,
        "findings": [finding_to_dict(item) for item in ctx.findings],
        "manual_checks": ctx.manual_checks,
        "limitations": ctx.limitations,
        "scanner": {"name": "app_store_review_scan", "version": VERSION},
    }


def finding_to_dict(finding: Finding) -> Dict[str, Any]:
    value = asdict(finding)
    evidence = sorted(
        finding.evidence,
        key=lambda item: (item.path, -1 if item.line is None else item.line, item.signal),
    )
    rendered_evidence = evidence[:20]
    value["evidence"] = [asdict(item) for item in rendered_evidence]
    value["evidence_total"] = len(evidence)
    value["evidence_omitted"] = len(evidence) - len(rendered_evidence)
    return value


def render_markdown(report: Dict[str, Any]) -> str:
    project = report["project"]
    target_names = ", ".join(item["name"] for item in project["targets"]) or "not resolved"
    lines = [
        "Mode A: Pre-submission audit",
        "",
        f"# App Store review: {Path(report['root']).name}",
        "",
        f"Verdict: {report['verdict']}",
        f"Bundled policy checked: {report['policy_verified_at']} (no live verification by the scanner)",
        f"Frameworks: {', '.join(project['frameworks'])}",
        f"Targets: {target_names}",
        "",
        "## Scope and limitations",
        "",
    ]
    for bundle in project.get("bundle_identifiers", []):
        lines.append(f"- {bundle['source']} {bundle['kind']}: {bundle['identifier']} "
                     f"({bundle['path']} · {bundle['key']})")
    if report["limitations"]:
        lines.extend(f"- {item}" for item in report["limitations"])
    else:
        lines.append("- Static repository scan completed. Runtime and App Store Connect checks remain manual.")

    platform = report.get("platform_review", {})
    if platform:
        verification = str(platform.get("verification_status", "unverified")).replace("_", " ")
        runtime = str(platform.get("runtime_test_status", "not_run")).replace("_", " ")
        lines.extend(["", "## iOS 27 platform review", "",
                      f"Target: {platform['target_os']}",
                      f"Reference checked: {platform['reference_verified_at']} ({verification})",
                      f"Runtime tests: {runtime}", "",
                      "Technology signals route manual review; not_detected does not mean absent or not applicable.", ""])
        for key in ("runtime_test_status", "verification_status"):
            if key in platform:
                lines.append(f"- `platform_review.{key}` = `{platform[key]}`")
        for path, rows in archive_tables(platform).items():
            safe_path = path.replace(chr(96), "&#96;").replace("\n", " ").replace("\r", " ")
            lines.extend(["", f"### Upload minimums · `{safe_path}`", "",
                          "| Field | Observed | Required | Result |", "| --- | ---: | ---: | --- |"])
            for label, observed, minimum, status in rows:
                lines.append(f"| {label} | {observed} | {minimum} | {status} |")
            lines.append("")
        for item in platform["build_evidence"]:
            location = item["evidence"]["path"]
            if item["evidence"]["line"]:
                location += f":{item['evidence']['line']}"
            lines.append(f"- Build ({item['kind']}): {item['key']} = {item['version'] or 'unresolved'} — {location}")
            if item.get("assessment"):
                lines.append(f"  {item['assessment']}")
        for item in platform["technologies"]:
            lines.append(f"- {item['title']}: {item['status']}")
            if item.get("reason"):
                lines.append(f"  {item['reason']}")
            if item["status"] == "manual":
                lines.append(f"  Verify: {item['verification']}")
        watchlist = platform.get("release_watchlist", [])
        if watchlist:
            lines.extend(["", "### Release channels and future dates", ""])
            for item in watchlist:
                lines.append(f"- {item['title']}: {item['status'].replace('_', ' ')}; {item['release_channel']}; {item['timing']}")
                lines.append(f"  Verify: {item['verification']} Source: {item['source']}")

    for severity, heading in (("blocker", "Blockers"), ("warning", "Warnings"), ("info", "Info")):
        selected = [item for item in report["findings"] if item["severity"] == severity]
        lines.extend(["", f"## {heading}", ""])
        if not selected:
            lines.append("None found by the static scanner.")
            continue
        for item in selected:
            lines.extend(render_markdown_finding(item))

    lines.extend(["", "## Manual checks", ""])
    for item in report["manual_checks"]:
        lines.extend(
            [
                f"### [{item['id']}] {item['title']}",
                "",
                f"Reason: {item['reason']}",
                "",
                f"Verify: {item['verification']}",
                "",
            ]
        )
    lines.extend(
        [
            "## Scanner note",
            "",
            "This report is an evidence collection pass. Read each location, remove false positives, execute the reviewer path, and review current Apple policy before making a final submission decision.",
            "",
        ]
    )
    return "\n".join(lines)


def render_markdown_finding(item: Dict[str, Any]) -> List[str]:
    lines = [
        f"### [{item['id']}] {item['title']}",
        "",
        f"Severity: {item['severity'].upper()}",
        f"Guideline: {item['guideline']}",
        f"Evidence confidence: {item['evidence_confidence'].upper()}",
        "Evidence:",
    ]
    for evidence in item["evidence"]:
        location = evidence["path"]
        if evidence["line"] is not None:
            location += f":{evidence['line']}"
        lines.append(f"- `{location}`: {evidence['signal']}")
    lines.extend(
        [
            "",
            f"Why it matters: {item['reason']}",
            "",
            f"Fix: {item['fix']}",
            "",
            f"Verify: {item['verification']}",
            "",
        ]
    )
    return lines


def write_outputs(report: Dict[str, Any], args: argparse.Namespace) -> None:
    formats = {
        "markdown": ("md", render_markdown),
        "json": ("json", lambda data: json.dumps(data, indent=2, ensure_ascii=False) + "\n"),
        "html": ("html", render_report_html),
    }
    if not args.output_dir:
        if args.format not in formats:
            raise ValueError(f"--format {args.format} requires --output-dir")
        _, render = formats[args.format]
        sys.stdout.write(render(report))
        return

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    selected = {"both": ("markdown", "json"), "all": tuple(formats)}.get(args.format, (args.format,))
    for name in selected:
        suffix, render = formats[name]
        (output_dir / f"app-store-review-report.{suffix}").write_text(render(report), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", help="Project root to scan")
    parser.add_argument(
        "--format",
        choices=("markdown", "json", "html", "both", "all"),
        default="markdown",
        help="Output type. 'both' writes Markdown and JSON; 'all' also writes visual HTML.",
    )
    parser.add_argument(
        "--output-dir",
        help="Directory for app-store-review-report.md, .json, and optional .html",
    )
    parser.add_argument("--archive", help="Optional IPA, ZIP, or xcarchive directory to inspect")
    parser.add_argument(
        "--compare-root",
        action="append",
        default=[],
        help="Sibling, template, or prior project root for exact asset comparison; repeatable",
    )
    parser.add_argument(
        "--metadata",
        action="append",
        default=[],
        metavar="FIELD[:LOCALE]=PATH",
        help="App Store metadata text file with an explicit field and optional locale; repeatable",
    )
    parser.add_argument(
        "--metadata-root",
        action="append",
        default=[],
        metavar="PATH",
        help="Fastlane metadata root containing locale directories; repeatable",
    )
    parser.add_argument(
        "--include-dependencies",
        action="store_true",
        help="Include dependency directories such as Pods and node_modules in text scanning",
    )
    parser.add_argument(
        "--fail-on",
        choices=("never", "blocker", "warning"),
        default="never",
        help="Return exit code 2 when the chosen threshold is reached",
    )
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.project).expanduser()
    if not root.is_dir():
        parser.error(f"project root is not a directory: {root}")
    if args.format in {"both", "all"} and not args.output_dir:
        parser.error(f"--format {args.format} requires --output-dir")
    archive = Path(args.archive).expanduser() if args.archive else None
    compare_roots = [Path(item).expanduser() for item in args.compare_root]
    metadata_roots = [Path(item).expanduser() for item in args.metadata_root]
    ctx = ScanContext(
        root,
        args.include_dependencies,
        compare_roots,
        archive,
        metadata_specs=args.metadata,
        metadata_roots=metadata_roots,
    )
    try:
        report = run_scan(ctx)
    except ValueError as error:
        parser.error(str(error))
    write_outputs(report, args)
    counts = report["counts"]
    if args.fail_on == "blocker" and counts["blocker"]:
        return 2
    if args.fail_on == "warning" and (counts["blocker"] or counts["warning"]):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
