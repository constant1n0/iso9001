"""The systemd units of the repository root: a neutral layout that the guide adapts."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "operaciones.md"
UNITS = (
    "iso9001.service",
    "iso9001-celery-worker.service",
    "iso9001-celery-beat.service",
    "iso9001-mcp.service",
    "iso9001-uptime.service",
)
TIMER = "iso9001-uptime.timer"
CHECKOUT, ACCOUNT = "/opt/iso9001", "iso9001"


def settings(text: str) -> dict[str, str]:
    """The ``Key=value`` lines of a unit file."""
    return dict(line.split("=", 1) for line in text.splitlines() if re.match(r"[A-Za-z]+=", line))


class NeutralLayoutTestCase(unittest.TestCase):
    def test_the_units_name_no_personal_account_and_no_home_directory(self) -> None:
        for name in UNITS:
            with self.subTest(unit=name):
                text = (ROOT / name).read_text(encoding="utf-8")
                unit = settings(text)
                self.assertEqual((unit["User"], unit["Group"]), (ACCOUNT, ACCOUNT))
                self.assertEqual(unit["WorkingDirectory"], CHECKOUT)
                self.assertEqual(unit["EnvironmentFile"], f"{CHECKOUT}/.env")
                self.assertNotRegex(text, r"/home/|/Users/")

    def test_the_headers_send_the_installer_to_the_guide(self) -> None:
        # A plain copy would put the neutral checkout and account over the
        # values of a server whose units are already installed.
        for name in (*UNITS, TIMER):
            with self.subTest(unit=name):
                text = (ROOT / name).read_text(encoding="utf-8")
                header = text[: text.index("[Unit]")]
                self.assertNotIn("sudo cp", header)
                self.assertIn("docs/operaciones.md", header)


@unittest.skipUnless(sys.platform == "linux", "the units are installed on Linux")
class InstallCommandTestCase(unittest.TestCase):
    """The guide adapts the installed units to another checkout, account and group."""

    def install(self, checkout: str) -> dict[str, str]:
        """Run the commands of the guide against a directory that stands for /etc/systemd/system."""
        blocks = re.findall(r"```bash\n(.*?)```", GUIDE.read_text(encoding="utf-8"), flags=re.DOTALL)
        block = next((b for b in blocks if "sed -i" in b and "iso9001*.service" in b), None)
        self.assertIsNotNone(block, "the guide gives no command that adapts the installed units")
        target = tempfile.TemporaryDirectory()
        self.addCleanup(target.cleanup)
        lines = []
        for line in block.splitlines():
            if line.startswith("copia="):
                line = f"copia={checkout}"
            elif line.startswith("cuenta="):
                line = "cuenta=calidad"
            elif line.startswith("grupo="):
                line = "grupo=sgc"
            elif "systemctl" in line:
                continue
            lines.append(line.replace("sudo ", "").replace("/etc/systemd/system", target.name))
        script = "\n".join(lines)
        for value in (f"copia={checkout}", "cuenta=calidad", "grupo=sgc"):
            self.assertIn(value, script)
        subprocess.run(["sh", "-ec", script], cwd=ROOT, check=True, capture_output=True, text=True)
        return {path.name: path.read_text(encoding="utf-8") for path in Path(target.name).iterdir()}

    def test_the_documented_command_moves_the_units_to_another_checkout_and_account(self) -> None:
        installed = self.install("/srv/calidad")
        self.assertEqual(sorted(installed), sorted((*UNITS, TIMER)))
        for name in UNITS:
            with self.subTest(unit=name):
                unit = settings(installed[name])
                self.assertEqual((unit["User"], unit["Group"]), ("calidad", "sgc"))
                self.assertEqual(unit["WorkingDirectory"], "/srv/calidad")
                self.assertEqual(unit["EnvironmentFile"], "/srv/calidad/.env")
                self.assertNotIn(CHECKOUT, installed[name])
        web = settings(installed["iso9001.service"])
        self.assertEqual(web["ExecStart"], "/srv/calidad/venv/bin/gunicorn -c gunicorn.conf.py wsgi:app")
        self.assertEqual(web["ReadWritePaths"], "/srv/calidad")
        self.assertEqual(installed[TIMER], (ROOT / TIMER).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
