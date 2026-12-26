"""The outgoing mail server of the installation (company-settings S3, and the sender of S4).

S3: an administrator saves the server, port, security, user, password and sender in
«Administración › Configuración». The password is write-only and stored encrypted with a key
derived from ``SECRET_KEY``; a blank field keeps it, a checkbox removes it, and a changed
``SECRET_KEY`` makes it unreadable, which the screen says. With no server saved, mail keeps
the settings of the code and the environment. A test message goes to the administrator's own
address. S4: the sender name defaults to the company name.
"""

from __future__ import annotations

import dataclasses
import email
import smtplib
import unittest
from email import policy
from email.utils import parseaddr
from unittest import mock

from flask_mail import sanitize_address

from register_routes import RegisterRoutesBase

from app.extensions import db, mail
from app.models import AuditLog, OrganizationSettings, RoleEnum, SeguridadCorreo, User
from app.services import organization_settings as settings
from app.services.actor import Actor
from app.services.errors import PermissionDenied, ValidationError
from app.utils import outgoing_mail
from app.utils.password_reset_mail import send_reset_email

URL = "/configuracion/"
SECRET = "test-only-secret"
ADMIN = Actor(1, "admin", RoleEnum.ADMINISTRADOR, "web")
SERVER = {
    "smtp_servidor": "smtp.talleresnorte.es",
    "smtp_puerto": 465,
    "smtp_seguridad": "ssl",
    "smtp_usuario": "avisos@talleresnorte.es",
    "smtp_password": "clave-del-correo",
    "quitar_password": False,
    "remitente_email": "Avisos@TalleresNorte.es",
    "remitente_nombre": "",
}


class MailServiceTestCase(RegisterRoutesBase):
    def save(self, data, actor: Actor = ADMIN, secret: str = SECRET) -> None:
        with self.app.app_context():
            settings.update_mail(db.session, actor, data, secret_key=secret)
            db.session.commit()

    def saved(self, secret: str = SECRET):
        with self.app.app_context():
            return settings.mail_settings(db.session, secret_key=secret)

    def test_the_server_is_saved_with_the_password_encrypted_and_out_of_the_audit_log(self) -> None:
        self.save(SERVER)
        row = self.fetch(OrganizationSettings, 1)
        self.assertEqual("smtp.talleresnorte.es", row.smtp_servidor)
        self.assertEqual(465, row.smtp_puerto)
        self.assertIs(SeguridadCorreo.ssl, row.smtp_seguridad)
        self.assertEqual("avisos@talleresnorte.es", row.remitente_email)
        self.assertNotIn("clave-del-correo", row.smtp_password_cifrada)
        self.assertIsNotNone(row.smtp_clave_cambiada_en)
        with self.app.app_context():
            entry = AuditLog.query.one()
            self.assertNotIn("smtp_password_cifrada", entry.after)
            self.assertNotIn("clave-del-correo", str(entry.after))
            self.assertIn("smtp_clave_cambiada_en", entry.after)
        current = self.saved()
        self.assertEqual(("smtp.talleresnorte.es", 465, False, True),
                         (current.server, current.port, current.use_tls, current.use_ssl))
        self.assertEqual("clave-del-correo", current.password)
        self.assertFalse(current.password_unreadable)

    def test_a_blank_password_keeps_the_saved_one_and_the_checkbox_removes_it(self) -> None:
        self.save(SERVER)
        first = self.fetch(OrganizationSettings, 1).smtp_password_cifrada
        self.save({**SERVER, "smtp_password": "", "smtp_puerto": 587, "smtp_seguridad": "starttls"})
        row = self.fetch(OrganizationSettings, 1)
        self.assertEqual(first, row.smtp_password_cifrada)
        self.assertEqual("clave-del-correo", self.saved().password)
        self.save({**SERVER, "smtp_password": "", "quitar_password": True})
        self.assertIsNone(self.fetch(OrganizationSettings, 1).smtp_password_cifrada)
        self.assertIsNone(self.saved().password)
        self.assertEqual(["create", "update", "update"], self.actions())

    def test_a_changed_secret_key_makes_the_password_unreadable(self) -> None:
        self.save(SERVER)
        current = self.saved(secret="another-secret")
        self.assertIsNone(current.password)
        self.assertTrue(current.password_unreadable)

    def test_without_a_server_the_installation_settings_stay(self) -> None:
        self.assertIsNone(self.saved())
        self.save({**SERVER, "smtp_servidor": "", "smtp_password": ""})
        self.assertIsNone(self.saved())
        self.assertEqual(0, self.count(OrganizationSettings))  # nothing left to keep

    def test_blanking_the_server_clears_the_whole_server_and_its_password(self) -> None:
        # A sender or password kept without a server would look saved but never be used.
        self.save(SERVER)
        self.save({**SERVER, "smtp_servidor": "", "smtp_password": ""})
        row = self.fetch(OrganizationSettings, 1)
        for column in ("smtp_puerto", "smtp_seguridad", "smtp_usuario", "smtp_password_cifrada",
                       "remitente_email", "remitente_nombre"):
            self.assertIsNone(getattr(row, column), column)
        self.assertIsNone(self.saved())

    def test_a_new_server_or_an_unencrypted_one_needs_the_password_again(self) -> None:
        # The saved password is never sent to a server it was not typed for.
        self.save(SERVER)
        for change in ({"smtp_servidor": "smtp.otro.example"},
                       {"smtp_seguridad": "ninguna", "smtp_puerto": 25}):
            with self.subTest(change=change), self.app.app_context():
                with self.assertRaises(ValidationError) as caught:
                    settings.update_mail(db.session, ADMIN, {**SERVER, **change, "smtp_password": ""},
                                         secret_key=SECRET)
                self.assertEqual(settings.PASSWORD_RETYPE, caught.exception.message)
                db.session.rollback()
        self.assertEqual("smtp.talleresnorte.es", self.saved().server)
        self.save({**SERVER, "smtp_puerto": 2465, "smtp_password": ""})  # same server: kept
        self.assertEqual("clave-del-correo", self.saved().password)
        self.save({**SERVER, "smtp_servidor": "smtp.otro.example", "smtp_password": "otra-clave"})
        self.assertEqual(("smtp.otro.example", "otra-clave"),
                         (self.saved().server, self.saved().password))
        self.save({**SERVER, "smtp_servidor": "smtp.tercero.example", "smtp_password": "",
                   "quitar_password": True})
        self.assertIsNone(self.saved().password)

    def test_invalid_values_are_refused_and_nothing_is_stored(self) -> None:
        cases = {
            "smtp_servidor": ("smtp mal escrito", settings.SERVER_INVALID),
            "smtp_puerto": (70000, "El campo «smtp_puerto» está fuera del rango permitido."),
            "smtp_seguridad": ("tls13", "El valor del campo «smtp_seguridad» no es válido."),
            "remitente_email": ("sin-arroba", "Introduce una dirección de correo electrónico válida."),
        }
        for key, (value, message) in cases.items():
            with self.subTest(key=key), self.app.app_context():
                with self.assertRaises(ValidationError) as caught:
                    settings.update_mail(db.session, ADMIN, {**SERVER, key: value}, secret_key=SECRET)
                self.assertEqual(message, caught.exception.message)
                db.session.rollback()
        for key in ("smtp_puerto", "smtp_seguridad", "remitente_email"):
            with self.subTest(missing=key), self.app.app_context():
                with self.assertRaises(ValidationError) as caught:
                    settings.update_mail(db.session, ADMIN, {**SERVER, key: None}, secret_key=SECRET)
                self.assertEqual(settings.SERVER_INCOMPLETE, caught.exception.message)
                db.session.rollback()
        self.assertEqual(0, self.count(OrganizationSettings))

    def test_an_ip_address_is_a_valid_server(self) -> None:
        self.save({**SERVER, "smtp_servidor": "192.168.1.20"})
        self.assertEqual("192.168.1.20", self.saved().server)

    def test_only_administrators_in_the_web_change_the_server(self) -> None:
        for actor in (Actor(2, "auditor", RoleEnum.AUDITOR, "web"),
                      Actor(3, "operativo", RoleEnum.OPERATIVO, "web"),
                      Actor(1, "agent", RoleEnum.ADMINISTRADOR, "mcp")):
            with self.subTest(role=actor.role.name, channel=actor.channel), self.app.app_context():
                with self.assertRaises(PermissionDenied):
                    settings.update_mail(db.session, actor, SERVER, secret_key=SECRET)
        self.assertEqual(0, self.count(OrganizationSettings))


class OutgoingMailTestCase(RegisterRoutesBase):
    def save_server(self, **extra) -> None:
        with self.app.app_context():
            settings.update_mail(db.session, ADMIN, {**SERVER, **extra}, secret_key=SECRET)
            db.session.commit()

    def test_without_saved_settings_the_installation_settings_are_used(self) -> None:
        with self.app.app_context():
            state = outgoing_mail.effective_state()
            base = self.app.extensions["mail"]
            self.assertEqual((base.server, base.port, base.use_tls, base.username),
                             (state.server, state.port, state.use_tls, state.username))
            self.assertEqual(self.app.config.get("MAIL_DEFAULT_SENDER"), outgoing_mail.default_sender())

    def test_saved_settings_drive_the_connection_and_the_sender(self) -> None:
        self.save_server()
        with self.app.app_context():
            state = outgoing_mail.effective_state()
            self.assertEqual(("smtp.talleresnorte.es", 465, False, True),
                             (state.server, state.port, state.use_tls, state.use_ssl))
            self.assertEqual(("avisos@talleresnorte.es", "clave-del-correo"),
                             (state.username, state.password))
            self.assertTrue(state.suppress)  # tests never reach a real server
            self.assertEqual("avisos@talleresnorte.es", outgoing_mail.default_sender())
            settings.update_company(db.session, ADMIN, {"nombre_comercial": "Talleres Norte"})
            db.session.commit()
            self.assertEqual('"Talleres Norte" <avisos@talleresnorte.es>',
                             outgoing_mail.default_sender())
            settings.update_mail(db.session, ADMIN, {**SERVER, "smtp_password": "",
                                                    "remitente_nombre": "Calidad"},
                                 secret_key=SECRET)
            db.session.commit()
            self.assertEqual('"Calidad" <avisos@talleresnorte.es>', outgoing_mail.default_sender())

    def test_the_company_name_also_names_the_installation_sender(self) -> None:
        self.app.config["MAIL_DEFAULT_SENDER"] = "qms@example.invalid"
        with self.app.app_context():
            settings.update_company(db.session, ADMIN, {"nombre_comercial": "Talleres Norte"})
            db.session.commit()
            self.assertEqual('"Talleres Norte" <qms@example.invalid>', outgoing_mail.default_sender())

    def test_existing_mail_goes_out_with_the_saved_sender(self) -> None:
        self.save_server(remitente_nombre="Calidad")
        with self.app.test_request_context(), mail.record_messages() as outbox:
            self.app.config["PASSWORD_RESET_BASE_URL"] = "https://calidad.example.invalid"
            user = db.session.get(User, 3)
            send_reset_email(user)
        self.assertEqual(1, len(outbox))
        self.assertEqual('"Calidad" <avisos@talleresnorte.es>', outbox[0].sender)

    def test_a_company_name_with_commas_or_accents_keeps_the_sender_address(self) -> None:
        # «Talleres Norte, S.L.» is an ordinary legal name: unquoted, the comma would split it.
        self.app.config["MAIL_DEFAULT_SENDER"] = "qms@example.invalid"
        self.app.config["PASSWORD_RESET_BASE_URL"] = "https://calidad.example.invalid"
        for name in ("Talleres Norte, S.L.", 'Fundición "La Leganense", S.A.',
                     "Línea\r\nBcc: otro@example.invalid"):
            with self.subTest(name=name), self.app.test_request_context():
                settings.update_company(db.session, ADMIN, {"nombre_comercial": name})
                db.session.commit()
                with mail.record_messages() as outbox:
                    send_reset_email(db.session.get(User, 3))
                sent = outbox[0]
                parsed = email.message_from_string(sent.as_string(), policy=policy.default)
                (sender,) = parsed["From"].addresses
                self.assertEqual("qms@example.invalid", sender.addr_spec)
                self.assertEqual(" ".join(name.split()), sender.display_name)
                self.assertIsNone(parsed["Bcc"])
                self.assertEqual("qms@example.invalid", parseaddr(sanitize_address(sent.sender))[1])

    def test_an_unreadable_password_stops_the_send_with_its_cause(self) -> None:
        self.save_server()
        self.app.config["SECRET_KEY"] = "another-secret"
        with self.app.app_context(), self.assertLogs("app.utils.outgoing_mail", "ERROR") as logs, \
                self.assertRaises(outgoing_mail.UnreadableMailPassword):
            outgoing_mail.effective_state()
        self.assertIn("SECRET_KEY", "\n".join(logs.output))
        with self.app.app_context():  # without a user to log in, nothing needs the password
            settings.update_mail(db.session, ADMIN, {**SERVER, "smtp_usuario": "",
                                                    "smtp_password": ""}, secret_key="another-secret")
            db.session.commit()
            self.assertIsNone(outgoing_mail.effective_state().username)

    def test_a_reset_link_with_an_unreadable_password_takes_its_normal_failure_path(self) -> None:
        from app.utils.password_reset_mail import ResetEmailDeliveryError

        self.save_server()
        self.app.config["SECRET_KEY"] = "another-secret"
        self.app.config["PASSWORD_RESET_BASE_URL"] = "https://calidad.example.invalid"
        with self.app.test_request_context(), self.assertLogs("app.utils.outgoing_mail", "ERROR"), \
                self.assertRaises(ResetEmailDeliveryError) as caught:
            send_reset_email(db.session.get(User, 3))
        self.assertIsInstance(caught.exception.__cause__, outgoing_mail.UnreadableMailPassword)

    def test_the_test_message_waits_less_than_background_mail(self) -> None:
        state = outgoing_mail.MailState(
            server="smtp.talleresnorte.es", port=587, use_tls=False, use_ssl=False,
            username=None, password=None, default_sender=None, debug=0, max_emails=None,
            suppress=False, ascii_attachments=False)
        with mock.patch.object(outgoing_mail.smtplib, "SMTP") as smtp:
            with outgoing_mail.interactive():
                outgoing_mail.TimedConnection(state).configure_host()
            outgoing_mail.TimedConnection(state).configure_host()
        timeouts = [call.kwargs["timeout"] for call in smtp.call_args_list]
        self.assertEqual([outgoing_mail.INTERACTIVE_TIMEOUT_SECONDS,
                          outgoing_mail.SMTP_TIMEOUT_SECONDS], timeouts)
        self.assertLess(outgoing_mail.INTERACTIVE_TIMEOUT_SECONDS, outgoing_mail.SMTP_TIMEOUT_SECONDS)

    def test_connections_verify_certificates_and_never_wait_forever(self) -> None:
        state = outgoing_mail.MailState(
            server="smtp.talleresnorte.es", port=587, use_tls=True, use_ssl=False,
            username="u", password="p", default_sender=None, debug=0, max_emails=None,
            suppress=False, ascii_attachments=False)
        with mock.patch.object(outgoing_mail.smtplib, "SMTP") as smtp:
            outgoing_mail.TimedConnection(state).configure_host()
        smtp.assert_called_once_with("smtp.talleresnorte.es", 587,
                                     timeout=outgoing_mail.SMTP_TIMEOUT_SECONDS)
        context = smtp.return_value.starttls.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        smtp.return_value.login.assert_called_once_with("u", "p")
        ssl_state = dataclasses.replace(state, use_tls=False, use_ssl=True, port=465)
        with mock.patch.object(outgoing_mail.smtplib, "SMTP_SSL") as smtp_ssl:
            outgoing_mail.TimedConnection(ssl_state).configure_host()
        self.assertEqual(outgoing_mail.SMTP_TIMEOUT_SECONDS, smtp_ssl.call_args.kwargs["timeout"])
        self.assertTrue(smtp_ssl.call_args.kwargs["context"].check_hostname)


class MailScreenTestCase(RegisterRoutesBase):
    def post_server(self, **extra):
        data = {**SERVER, **extra}
        data["quitar_password"] = "y" if data.pop("quitar_password") else ""
        if not data["quitar_password"]:
            data.pop("quitar_password")
        return self.client.post(f"{URL}correo", data=data)

    def test_the_administrator_saves_the_server_and_never_sees_the_password_again(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        html = self.client.get(URL).get_data(as_text=True)
        self.assertIn('name="smtp_servidor"', html)
        self.assertIn(settings.USING_INSTALLATION, html)
        response = self.post_server()
        self.assertEqual(302, response.status_code)
        self.assertIn(("success", "Servidor de correo guardado."), self.flashes())
        html = self.client.get(URL).get_data(as_text=True)
        self.assertIn('value="smtp.talleresnorte.es"', html)
        self.assertNotIn("clave-del-correo", html)
        self.assertIn(settings.PASSWORD_SAVED, html)
        self.assertIn("smtp.talleresnorte.es:465", html)

    def test_an_unreadable_password_is_announced(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        self.post_server()
        self.app.config["SECRET_KEY"] = "another-secret"
        self.login(RoleEnum.ADMINISTRADOR)  # the session is signed with the new key
        html = self.client.get(URL).get_data(as_text=True)
        self.assertIn(settings.PASSWORD_UNREADABLE, html)

    def test_a_refused_server_keeps_what_was_typed(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        response = self.post_server(remitente_email="")
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        self.assertIn(settings.SERVER_INCOMPLETE, html)
        self.assertIn('value="smtp.talleresnorte.es"', html)
        self.assertNotIn("clave-del-correo", html)
        self.assertEqual(0, self.count(OrganizationSettings))

    def test_a_test_message_goes_to_the_administrator_only(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        with mail.record_messages() as outbox:
            self.client.post(f"{URL}correo/prueba")
        self.assertEqual([], outbox)  # no sender anywhere yet
        self.assertIn(("danger", "Falta el correo del remitente: indícalo en «Servidor de correo» "
                                 "antes de enviar la prueba."), self.flashes())
        self.post_server()
        with mail.record_messages() as outbox:
            response = self.client.post(f"{URL}correo/prueba")
        self.assertEqual(302, response.status_code)
        self.assertEqual(1, len(outbox))
        self.assertEqual(["administrador@example.com"], outbox[0].recipients)
        self.assertEqual("avisos@talleresnorte.es", outbox[0].sender)
        self.assertIn(("success", "Correo de prueba enviado a administrador@example.com."),
                      self.flashes())

    def test_a_failed_test_message_says_why_without_details(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        self.app.config["MAIL_DEFAULT_SENDER"] = "qms@example.invalid"
        failures = [
            (smtplib.SMTPAuthenticationError(535, b"5.7.8 bad credentials for clave"),
             settings.TEST_REFUSED_LOGIN),
            (ConnectionRefusedError("refused"), settings.TEST_NO_CONNECTION),
            (smtplib.SMTPRecipientsRefused({}), settings.TEST_FAILED),
        ]
        for error, message in failures:
            with self.subTest(error=type(error).__name__), \
                    mock.patch.object(mail, "send", side_effect=error):
                self.client.post(f"{URL}correo/prueba")
                flashed = self.flashes()
                self.assertIn(("danger", message), flashed)
                self.assertNotIn("clave", str(flashed))
            with self.client.session_transaction() as session:
                session.pop("_flashes", None)

    def test_a_test_message_with_an_unreadable_password_says_so(self) -> None:
        self.login(RoleEnum.ADMINISTRADOR)
        self.post_server()
        self.app.config["SECRET_KEY"] = "another-secret"
        self.login(RoleEnum.ADMINISTRADOR)
        with mail.record_messages() as outbox:
            self.client.post(f"{URL}correo/prueba")
        self.assertEqual([], outbox)
        self.assertIn(("danger", settings.PASSWORD_UNREADABLE), self.flashes())

    def test_other_roles_cannot_save_a_server_or_send_a_test(self) -> None:
        for role in RoleEnum:
            if role is RoleEnum.ADMINISTRADOR:
                continue
            with self.subTest(role=role.name), mail.record_messages() as outbox:
                self.login(role)
                for response in (self.post_server(), self.client.post(f"{URL}correo/prueba")):
                    self.assertTrue(response.headers["Location"].endswith("/dashboard/"))
                self.assertEqual([], outbox)
        self.assertEqual(0, self.count(OrganizationSettings))



class TestMessageLimitTestCase(unittest.TestCase):
    """At most 10 test messages per hour per administrator (R3-004 of the review)."""

    def test_the_eleventh_test_in_an_hour_is_refused_for_that_administrator_only(self) -> None:
        import test_auth_bootstrap as bootstrap
        from werkzeug.security import generate_password_hash

        from app import session_lifetime
        from app.extensions import limiter

        app = bootstrap.build_app(RATELIMIT_ENABLED=True)
        self.addCleanup(setattr, limiter, "enabled", False)
        with app.app_context():
            db.create_all()
            for name in ("primera", "segunda"):
                db.session.add(User(username=name, email=f"{name}@example.com",
                                    password=generate_password_hash("x" * 12),
                                    role=RoleEnum.ADMINISTRADOR))
            db.session.commit()
            ids = [user.id for user in User.query.order_by(User.id)]

        def cleanup() -> None:
            with app.app_context():
                db.session.remove()
                db.drop_all()

        self.addCleanup(cleanup)

        def client_for(user_id: int):
            client = app.test_client()
            with client.session_transaction() as session:
                session["_user_id"] = str(user_id)
                session_lifetime.start(session)
            return client

        first, second = client_for(ids[0]), client_for(ids[1])
        for _ in range(10):
            self.assertEqual(302, first.post(f"{URL}correo/prueba").status_code)
        self.assertEqual(429, first.post(f"{URL}correo/prueba").status_code)
        self.assertEqual(302, second.post(f"{URL}correo/prueba").status_code)


if __name__ == "__main__":
    unittest.main()
