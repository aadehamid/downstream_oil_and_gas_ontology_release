"""Recognize and order ontology package versions."""

import re


NUMBER = r"(?:0|[1-9][0-9]*)"
SEMVER_CORE = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
SEMVER = re.compile(SEMVER_CORE)
CORRECTION = re.compile(rf"{SEMVER_CORE}-correction\.([1-9][0-9]*)")
PRERELEASE = re.compile(rf"{SEMVER_CORE}-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)")


def valid_version(version):
    """Accept canonical package versions, including eligible prereleases and issued corrections."""
    if not isinstance(version, str):
        return False
    if SEMVER.fullmatch(version) or CORRECTION.fullmatch(version):
        return True
    match = PRERELEASE.fullmatch(version)
    if match is None:
        return False
    identifiers = match[1].split(".")
    return identifiers[0] != "correction" and all(
        not part.isdecimal() or re.fullmatch(NUMBER, part) for part in identifiers
    )


def is_candidate(version):
    """An issued correction belongs to the release it corrects."""
    return "-" in version and CORRECTION.fullmatch(version) is None


def version_key(version):
    """Order candidates before their release and issued corrections after it."""
    if not valid_version(version):
        raise ValueError(f"Invalid package version: {version!r}")
    core, _, pre = version.partition("-")
    nums = tuple(int(n) for n in core.split("."))
    if not pre:
        return nums, 1, ()
    if correction := CORRECTION.fullmatch(version):
        return nums, 2, (int(correction[1]),)
    ids = tuple((0, int(i), "") if i.isdigit() else (1, 0, i) for i in pre.split("."))
    return nums, 0, ids
