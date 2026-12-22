"""requirements.txt pins every package an install brings in, so installs are reproducible."""

from __future__ import annotations

import os
import unittest
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

REQUIREMENTS = Path(__file__).resolve().parent.parent / "requirements.txt"
# Installer tooling that ships with the interpreter, not with requirements.txt.
TOOLING = {"pip", "setuptools", "wheel"}


def parse_requirements() -> list[Requirement]:
    lines = REQUIREMENTS.read_text(encoding="utf-8").splitlines()
    return [Requirement(line) for line in (raw.split("#", 1)[0].strip() for raw in lines) if line]


def expected_pins() -> dict[str, str]:
    """Name -> pinned version for the requirements whose marker holds on this interpreter."""
    pins = {}
    for requirement in parse_requirements():
        if requirement.marker is None or requirement.marker.evaluate():
            (specifier,) = requirement.specifier
            pins[canonicalize_name(requirement.name)] = specifier.version
    return pins


def installed_versions() -> dict[str, str]:
    installed = {canonicalize_name(dist.metadata["Name"]): dist.version for dist in metadata.distributions()}
    return {name: version for name, version in installed.items() if name not in TOOLING}


class RequirementsArePinnedTestCase(unittest.TestCase):
    def test_every_requirement_is_one_exact_pin(self) -> None:
        for requirement in parse_requirements():
            with self.subTest(requirement=str(requirement)):
                specifiers = list(requirement.specifier)
                self.assertEqual(1, len(specifiers))
                self.assertEqual("==", specifiers[0].operator)
                self.assertNotIn("*", specifiers[0].version)
                self.assertIsNone(requirement.url)
                self.assertEqual(set(), requirement.extras)

    def test_each_package_is_pinned_once_per_interpreter(self) -> None:
        seen: dict[str, int] = {}
        for requirement in parse_requirements():
            if requirement.marker is None or requirement.marker.evaluate():
                name = canonicalize_name(requirement.name)
                seen[name] = seen.get(name, 0) + 1
        self.assertEqual({}, {name: count for name, count in seen.items() if count > 1})


@unittest.skipUnless(os.environ.get("CI"), "needs an environment installed only from requirements.txt (CI)")
class InstalledPackagesMatchThePinsTestCase(unittest.TestCase):
    def test_every_installed_package_is_pinned_at_its_installed_version(self) -> None:
        expected, installed = expected_pins(), installed_versions()
        unpinned = {name: version for name, version in installed.items() if name not in expected}
        differing = {name: (expected[name], version) for name, version in installed.items()
                     if name in expected and expected[name] != version}
        missing = sorted(set(expected) - set(installed))
        self.assertEqual(({}, {}, []), (unpinned, differing, missing),
                         "(unpinned installed packages, {name: (pin, installed)}, pins not installed)")


if __name__ == "__main__":
    unittest.main()
