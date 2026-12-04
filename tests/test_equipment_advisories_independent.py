"""Independent advisory regressions: request items 1-4 (S1-S6 interactions)."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
from unittest.mock import patch

from register_routes import RegisterRoutesBase
from app.extensions import db
from app.models import EquipmentCheckCertificate, RoleEnum
from app.services import document_files, equipment_certificates
from app.services.errors import Conflict, ValidationError
from test_communication_independent import hashes
from test_equipment_screens import CHECK, MASTER

PDF = b"%PDF-1.7\ncertificate\n%%EOF\n"
NEW = "/equipos/1/comprobaciones/nueva"
NOW = 2_000_000_000


class AdvisoryVerifier(RegisterRoutesBase):
    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.storage = Path(temporary.name)
        self.app.config["DOCUMENT_STORAGE_DIR"] = str(self.storage)
        self.login(RoleEnum.ADMINISTRADOR)
        self.assertEqual(302, self.client.post("/equipos/nuevo", data=MASTER).status_code)
        self.client.get("/equipos/1")  # consume creation flash

    def upload(self, content=PDF, **changes):
        r = self.client.post(NEW, data=CHECK | changes | {
            "certificate_file": (io.BytesIO(content), "certificate.pdf")})
        r.request.close()
        return r

    def state(self):
        with self.app.app_context():
            return hashes()

    def disk(self):
        return {str(p.relative_to(self.storage)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.storage.rglob("*") if p.is_file() and not p.is_symlink()}

    def put(self, directory, name, age=7200):
        directory.mkdir(exist_ok=True)
        p = directory / name
        p.write_bytes(b"sentinel")
        os.utime(p, (NOW - age, NOW - age))
        return p

    def cli(self, dry=False):
        with patch("app.commands.time.time", return_value=NOW):
            return self.app.test_cli_runner().invoke(args=["cleanup-document-files"] +
                                                    (["--dry-run"] if dry else []))

    def test_service_refusals_before_and_after_flush(self):
        # Item 1: generic exceptions and handled domain refusals both undo flushed audit/DB rows.
        original = equipment_certificates._record
        for after in (False, True):
            for kind in (ValidationError, Conflict, RuntimeError):
                with self.subTest(after=after, kind=kind):
                    before, disk = self.state(), self.disk()

                    def fail(*args, **kwargs):
                        if after:
                            original(*args, **kwargs)
                            db.session.flush()
                        raise kind("independent refusal")

                    with patch.object(equipment_certificates, "_record", side_effect=fail), \
                            patch("app.routes.equipment_routes.flash") as flash, \
                            patch.object(db.session, "commit") as commit:
                        r = self.upload()
                    self.assertEqual(500 if kind is RuntimeError else 200, r.status_code)
                    commit.assert_not_called()
                    if kind is not RuntimeError:
                        flash.assert_called_once_with("independent refusal", "danger")
                    self.assertEqual(before, self.state())
                    self.assertEqual(disk, self.disk())

    def test_commit_failed_before_durability(self):
        before = self.state()
        with patch.object(db.session, "commit", side_effect=RuntimeError("no ack")), \
                patch.object(db.session, "rollback", wraps=db.session.rollback) as rollback, \
                self.assertLogs("app.routes.equipment_routes", "ERROR") as logs:
            self.assertEqual(500, self.upload().status_code)
        rollback.assert_called()
        self.assertEqual(before, self.state())
        name, = self.disk()
        self.assertIn(Path(name).name, "\n".join(logs.output))
        self.assertIn("flask cleanup-document-files", "\n".join(logs.output))

    def test_lost_ack_preserves_durable_certificate_and_cleanup_reference(self):
        # Item 1/2: the transaction really commits before the acknowledgement fails.
        original = db.session.commit

        def lost_ack():
            original()
            raise RuntimeError("acknowledgement lost")

        with patch.object(db.session, "commit", side_effect=lost_ack), \
                self.assertLogs("app.routes.equipment_routes", "ERROR") as logs:
            self.assertEqual(500, self.upload().status_code)
        with self.app.app_context():
            certificate = EquipmentCheckCertificate.query.one()
            name = certificate.attachment_path
        self.assertIn(name, "\n".join(logs.output))
        file = self.storage / "equipment-certificates" / name
        self.assertEqual(PDF, file.read_bytes())
        os.utime(file, (NOW - 7200,) * 2)
        before, disk = self.state(), self.disk()
        r = self.cli()
        self.assertEqual((0, "0 referenced, 0 orphaned, 0 too recent, 1 ignored.\n"
                          "Deleted 0 orphaned file(s).\n"
                          "Equipment certificates: 1 referenced, 0 orphaned, 0 too recent, 0 ignored.\n"
                          "Deleted 0 orphaned certificate file(s).\n"), (r.exit_code, r.output))
        self.assertEqual((before, disk), (self.state(), self.disk()))
        r = self.client.get("/equipos/comprobaciones/1/certificado")
        self.assertEqual((200, PDF), (r.status_code, r.data))
        r.close()

    def test_cleanup_scopes_age_dry_run_and_symlink_entries(self):
        # Item 2: real certificate reference; document references supplied at the SELECT boundary.
        self.assertEqual(302, self.upload().status_code)
        sub = self.storage / "equipment-certificates"
        cert, = sub.iterdir()
        os.utime(cert, (NOW - 7200,) * 2)
        doc = "d" * 32
        self.put(self.storage, doc)
        self.put(self.storage, cert.name)  # cert references cannot save a base-dir orphan
        self.put(sub, doc)  # document references cannot save a certificate-dir orphan
        self.put(sub, "a" * 32)
        self.put(sub, "b" * 32, 3599)
        self.put(sub, "notes.pdf")
        (sub / ("e" * 32)).symlink_to(cert)
        (sub / ("f" * 32)).mkdir()
        original = db.session.scalars
        reads = []

        def references(statement, *args, **kwargs):
            reads.append(str(statement))
            if "document_revisions" in str(statement):
                return iter([doc])
            return original(statement, *args, **kwargs)

        remove = document_files.remove

        def checked_remove(base, name):
            self.assertEqual(2, len(reads), "both SELECTs must precede every removal")
            return remove(base, name)

        before, disk = self.state(), self.disk()
        for dry in (True, False):
            reads.clear()
            with patch.object(db.session, "scalars", side_effect=references), \
                    patch.object(document_files, "remove", side_effect=checked_remove):
                r = self.cli(dry)
            head = "1 referenced, 1 orphaned, 0 too recent, 1 ignored.\n"
            tail = "Equipment certificates: 1 referenced, 2 orphaned, 1 too recent, 3 ignored.\n"
            expected = (head + f"Dry run: would delete 1 orphaned file(s): {cert.name}\n" + tail +
                        f"Dry run: would delete 2 orphaned certificate file(s): {'a' * 32}, {doc}\n"
                        if dry else head + "Deleted 1 orphaned file(s).\n" + tail +
                        "Deleted 2 orphaned certificate file(s).\n")
            self.assertEqual((0, expected), (r.exit_code, r.output))
            self.assertEqual(before, self.state())
            if dry:
                self.assertEqual(disk, self.disk())
        self.assertEqual({doc, "equipment-certificates/" + cert.name,
                          "equipment-certificates/" + "b" * 32, "equipment-certificates/notes.pdf"},
                         set(self.disk()))
        self.assertTrue((sub / ("e" * 32)).is_symlink())
        self.assertTrue((sub / ("f" * 32)).is_dir())

    def test_second_reference_query_error_aborts_both_directories(self):
        from sqlalchemy.exc import SQLAlchemyError
        self.put(self.storage, "a" * 32)
        self.put(self.storage / "equipment-certificates", "b" * 32)
        before, disk = self.state(), self.disk()
        with patch.object(db.session, "scalars", side_effect=[iter([]), SQLAlchemyError("down")]), \
                patch.object(document_files, "remove") as remove:
            r = self.cli()
        self.assertEqual((1, "Error: The referenced files could not be read.\n"),
                         (r.exit_code, r.output))
        remove.assert_not_called()
        self.assertEqual((before, disk), (self.state(), self.disk()))

    def test_removal_failure_is_reported_nonzero(self):
        self.put(self.storage / "equipment-certificates", "a" * 32)
        before, disk = self.state(), self.disk()
        with patch.object(document_files, "remove", side_effect=PermissionError("denied")):
            r = self.cli()
        self.assertEqual((1, "0 referenced, 0 orphaned, 0 too recent, 1 ignored.\n"
                          "Deleted 0 orphaned file(s).\n"
                          "Equipment certificates: 0 referenced, 1 orphaned, 0 too recent, 0 ignored.\n"
                          "Deleted 0 orphaned certificate file(s).\n"
                          f"Error: Could not delete: {'a' * 32}\n"), (r.exit_code, r.output))
        self.assertEqual((before, disk), (self.state(), self.disk()))

    def test_certificate_directory_symlink_is_not_traversed(self):
        # Item 2 blocker found by the independent verifier.
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        target = Path(temporary.name)
        victim = self.put(target, "a" * 32)
        (self.storage / "equipment-certificates").symlink_to(target, target_is_directory=True)
        before = self.state()
        original = victim.read_bytes()
        r = self.cli()
        self.assertEqual(0, r.exit_code, r.output)
        self.assertTrue(victim.exists(), "cleanup traversed a directory symlink and deleted its target file")
        self.assertEqual(original, victim.read_bytes())
        self.assertEqual(before, self.state())

    def test_preservation_transcript(self):
        # Exact outputs, validation flashes, successful page HTML unchanged.
        transcript = []
        for dry in (True, False):
            r = self.cli(dry)
            transcript.append([r.exit_code, r.output])
        old = self.put(self.storage, "a" * 32)
        recent = self.put(self.storage, "b" * 32, 3599)
        ignored = self.put(self.storage, "notes.txt")
        link = self.storage / ("c" * 32)
        link.symlink_to(ignored)
        before, disk = self.state(), self.disk()
        from sqlalchemy.exc import SQLAlchemyError
        with patch.object(db.session, "scalars", side_effect=SQLAlchemyError("down")):
            r = self.cli()
        self.assertEqual((1, "Error: The referenced files could not be read.\n"),
                         (r.exit_code, r.output))
        transcript.append([r.exit_code, r.output])
        self.assertEqual((before, disk), (self.state(), self.disk()))
        with patch.object(document_files, "remove", side_effect=PermissionError("denied")):
            r = self.cli()
        self.assertEqual(1, r.exit_code)
        transcript.append([r.exit_code, r.output])
        self.assertEqual((before, disk), (self.state(), self.disk()))
        for dry in (True, False):
            r = self.cli(dry)
            self.assertEqual(0, r.exit_code, r.output)
            transcript.append([r.exit_code, r.output])
            self.assertEqual(before, self.state())
            if dry:
                self.assertEqual(disk, self.disk())
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists() and ignored.exists() and link.is_symlink())
        self.assertFalse((self.storage / "equipment-certificates").exists())
        preserved_disk = self.disk()
        for payload in ({"fecha_proxima": "2019-01-01"}, {"realizado_por": ""}):
            before = self.state()
            r = self.client.post(NEW, data=CHECK | payload)
            transcript.append([r.status_code, r.get_data(as_text=True)])
            self.assertEqual(before, self.state())
        r = self.upload(b"not PDF")
        transcript.append([r.status_code, r.get_data(as_text=True)])
        for kind in (ValidationError, Conflict):
            with patch.object(equipment_certificates, "_record", side_effect=kind("same refusal")):
                r = self.upload()
            transcript.append([r.status_code, r.get_data(as_text=True)])
        self.assertEqual(302, self.client.post(NEW, data=CHECK).status_code)
        for url in ("/equipos/", "/equipos/1", "/equipos/1?page=2&per_page=1"):
            r = self.client.get(url)
            transcript.append([r.status_code, r.get_data(as_text=True)])
        self.assertEqual(preserved_disk, self.disk())
        if os.environ.get("PROBE_TRANSCRIPT"):
            Path(os.environ["PROBE_TRANSCRIPT"]).write_text(json.dumps(transcript, ensure_ascii=False))

    def test_standard_use_boundaries_and_date_id_order(self):
        self.assertEqual(302, self.client.post("/equipos/nuevo", data=MASTER | {"codigo": "STD-2"}).status_code)
        self.assertEqual(302, self.client.post("/equipos/2/comprobaciones/nueva", data=CHECK).status_code)
        expected = []
        for n in range(22):
            if n:
                self.assertEqual(302, self.client.post(NEW, data=CHECK | {
                    "patron_id": "2", "fecha": "2020-01-01" if n < 11 else "2020-01-02"}).status_code)
                expected.insert(0, str(n + 1))
            html = self.client.get("/equipos/2?page=99&per_page=1").get_data(as_text=True)
            uses = html.split("Utilizado como patrón en", 1)[-1] if n else ""
            self.assertEqual(expected[:20], re.findall(r'href="/equipos/comprobaciones/(\d+)"', uses))
            self.assertEqual(n > 20, "Se muestran las" in html)
            if n > 20:
                self.assertIn(f"Se muestran las 20 más recientes de {n}.", html)
        # A later id with an older date must follow every newer-date citation.
        self.assertEqual(302, self.client.post("/equipos/nuevo", data=MASTER | {"codigo": "EQ-3"}).status_code)
        self.assertEqual(302, self.client.post("/equipos/3/comprobaciones/nueva", data=CHECK | {
            "patron_id": "2"}).status_code)
        expected.insert(11, "23")
        html = self.client.get("/equipos/2").get_data(as_text=True)
        uses = html.split("Utilizado como patrón en", 1)[1]
        self.assertEqual(expected[:20], re.findall(r'href="/equipos/comprobaciones/(\d+)"', uses))
        self.assertIn("Se muestran las 20 más recientes de 22.", html)
