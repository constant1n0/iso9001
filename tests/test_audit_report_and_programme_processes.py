"""The audit report and the processes of the audit programme (T4: decisions D5 and D6).

D5 (ISO 9001 9.2.2 e): an audit records a conclusion from a closed list, the report date and the
person the results were reported to; all three are needed to complete it, and an audit completed
before they existed keeps saving without them.

D6 (9.2.2 a): a programme lists the processes it covers (frequency, method, importance), an audit
cites the processes it audits, the programme page shows which planned processes have audits, and
a cited process cannot be deleted.

Every service test runs with the audit flush guard (``ServiceBase``); the screens and the MCP
tools are checked through their public interfaces.
"""

from __future__ import annotations

from datetime import date

from mcp_support import McpDbCase, mcp_actor
from test_audit_programmes import AUDIT, CLI, PROGRAMME, Helpers, approved
from test_audit_screens import AUD, AUDITOR, PROG, SYSTEM, ScreensBase
from test_nonconformity_service import ServiceBase, actor, errors

from app.extensions import db
from app.models import (Auditoria, AuditLog, ConclusionAuditoria, EstadoAuditoriaEnum,
                        FrecuenciaAuditoria, MetodoAuditoria, ProgramaProceso, RoleEnum,
                        auditoria_procesos)
from app.services import audit_programmes, audits, process_operations

ADMIN, OPERATIVO = RoleEnum.ADMINISTRADOR, RoleEnum.OPERATIVO
TODAY = date(2026, 10, 10)
LINE = {"frecuencia": "anual", "metodo": "mixta", "importancia": "Resultados previos con desvíos"}
ERRORS = errors


class Base(Helpers, ServiceBase):
    def process(self, name: str = "Compras") -> int:
        return process_operations.create(db.session, CLI, {"proceso": name}).id_proceso

    def report(self, **overrides) -> dict:
        informed = self.person("Marta Gil")
        return {"conclusion": "conforme", "fecha_informe": date(2026, 10, 2),
                "informado_a_id": informed} | overrides

    def complete(self, audit_id: int, **overrides) -> Auditoria:
        return self.update_audit_today(audit_id, {"estado": "COMPLETADA"} | self.report(**overrides))

    def update_audit_today(self, audit_id: int, data: dict, who=CLI, today=TODAY) -> Auditoria:
        found = audits.update(db.session, who, audit_id, data, today=today)
        db.session.commit()
        return found

    def create_audit(self, data: dict | None = None, today=TODAY) -> Auditoria:
        found = audits.create(db.session, CLI, AUDIT | (data or {}), today=today)
        db.session.commit()
        return found

    def legacy_completed(self) -> int:
        """A completed audit as it was stored before the report existed (a core insert)."""
        result = db.session.execute(Auditoria.__table__.insert().values(
            **{"estado": EstadoAuditoriaEnum.COMPLETADA, "area_auditada": "Antigua",
               "fecha": date(2026, 3, 1), "auditor": "Luis", "resultado": "Cerrada"}))
        db.session.commit()
        return result.inserted_primary_key[0]


class ReportTestCase(Base):
    def test_a_report_is_stored_shown_and_audited(self) -> None:
        found = self.create_audit(self.report())
        self.assertEqual((ConclusionAuditoria.conforme, date(2026, 10, 2)),
                         (found.conclusion, found.fecha_informe))
        row = self.rows("auditorias")[-1]
        self.assertEqual(("Conforme", "2026-10-02", found.informado_a_id),
                         (row.after["conclusion"], row.after["fecha_informe"],
                          row.after["informado_a_id"]))

    def test_the_conclusion_is_a_closed_list_given_as_member_or_name(self) -> None:
        found = self.create_audit({"conclusion": ConclusionAuditoria.no_conforme})
        self.assertIs(ConclusionAuditoria.no_conforme, found.conclusion)
        self.assertIs(ConclusionAuditoria.con_observaciones, self.update_audit_today(
            found.id, {"conclusion": "con_observaciones"}).conclusion)
        self.assertIsNone(self.update_audit_today(found.id, {"conclusion": ""}).conclusion)
        for bad in ("Conforme", "otra", 3, ["conforme"]):
            with self.subTest(value=bad):
                self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                             {"conclusion": bad})

    def test_the_person_reported_to_must_exist_and_be_active_when_chosen(self) -> None:
        found = self.create_audit()
        self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                     {"informado_a_id": 999})
        person = self.person("Baja")
        self.deactivate(person)
        message = self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                               {"informado_a_id": person})
        self.assertIn("informado_a_id", message)

    def test_the_report_date_is_never_in_the_future_nor_before_the_audit(self) -> None:
        found = self.create_audit()  # audited on 2026-10-01
        self.assertEqual(TODAY, self.update_audit_today(
            found.id, {"fecha_informe": TODAY}).fecha_informe)  # today is allowed
        message = self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                               {"fecha_informe": date(2026, 10, 11)}, today=TODAY)
        self.assertEqual(audits.REPORT_FUTURE, message)
        message = self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                               {"fecha_informe": date(2026, 9, 30)}, today=TODAY)
        self.assertEqual(audits.REPORT_BEFORE_AUDIT, message)
        self.assertEqual(date(2026, 10, 1), self.update_audit_today(
            found.id, {"fecha_informe": date(2026, 10, 1)}).fecha_informe)  # the audit day
        # Moving the audit after its report is refused too.
        self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                     {"fecha": date(2026, 10, 5)})
        for bad in ("2026-10-02", 20261002, True):
            with self.subTest(value=bad):
                self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                             {"fecha_informe": bad}, today=TODAY)

    def test_a_date_already_stored_is_kept_without_today(self) -> None:
        found = self.create_audit({"fecha_informe": date(2026, 10, 2)})
        self.assertEqual("Nuevo", self.update_audit_today(
            found.id, {"resultado": "Nuevo", "fecha_informe": date(2026, 10, 2)},
            today=None).resultado)
        with self.assertRaises(ValueError):  # a new date needs the adapter's date
            audits.update(db.session, CLI, found.id, {"fecha_informe": date(2026, 10, 3)})
        db.session.rollback()

    def test_completing_needs_the_conclusion_the_date_and_the_person(self) -> None:
        found = self.create_audit()
        message = self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                               {"estado": "COMPLETADA"})
        for needed in ("la conclusión", "la fecha del informe", "la persona a quien se informó"):
            self.assertIn(needed, message)
        report = self.report()
        for missing in report:
            with self.subTest(missing=missing):
                partial = {key: value for key, value in report.items() if key != missing}
                self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                             {"estado": "COMPLETADA"} | partial, today=TODAY)
        self.refused(ERRORS().ValidationError, audits.create, CLI,
                     AUDIT | {"estado": "COMPLETADA"}, today=TODAY)
        self.assertIs(EstadoAuditoriaEnum.COMPLETADA, self.complete(found.id).estado)
        created = self.create_audit({"estado": "COMPLETADA"} | self.report())
        self.assertIs(EstadoAuditoriaEnum.COMPLETADA, created.estado)

    def test_a_report_saved_earlier_completes_the_audit_later(self) -> None:
        found = self.create_audit(self.report())
        self.assertIs(EstadoAuditoriaEnum.COMPLETADA, self.update_audit_today(
            found.id, {"estado": "COMPLETADA"}).estado)

    def test_a_completed_audit_with_a_report_cannot_lose_it(self) -> None:
        found = self.complete(self.create_audit().id)
        self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                     {"conclusion": None})
        self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                     {"conclusion": None, "fecha_informe": None, "informado_a_id": None})
        self.update_audit_today(found.id, {"estado": "EN_PROCESO", "conclusion": None})

    def test_an_audit_completed_before_the_report_existed_keeps_saving(self) -> None:
        old = self.legacy_completed()
        self.assertEqual("Texto", self.update_audit_today(
            old, {"resultado": "Texto", "estado": "COMPLETADA"}).resultado)
        found = db.session.get(Auditoria, old)
        self.assertEqual((None, None, None),
                         (found.conclusion, found.fecha_informe, found.informado_a_id))
        # Giving only part of a report is refused: it is all or nothing.
        self.refused(ERRORS().ValidationError, audits.update, CLI, old, {"conclusion": "conforme"})
        self.assertIs(ConclusionAuditoria.conforme, self.complete(old).conclusion)

    def test_an_audit_that_is_not_completed_needs_no_report(self) -> None:
        for state in ("PENDIENTE", "EN_PROCESO", "CANCELADA"):
            with self.subTest(state=state):
                self.assertIsNone(self.create_audit({"estado": state}).conclusion)


class ProcessCitationTestCase(Base):
    def test_an_audit_cites_processes_and_the_list_replaces_them(self) -> None:
        buys, sales = self.process("Compras"), self.process("Ventas")
        found = self.create_audit({"proceso_ids": [sales, buys, buys]})
        self.assertEqual(sorted((buys, sales)), found.proceso_ids)
        self.assertEqual(sorted((buys, sales)), self.rows("auditorias")[-1].after["proceso_ids"])
        self.assertEqual([sales], self.update_audit_today(found.id, {"proceso_ids": [sales]}).proceso_ids)
        row = self.rows("auditorias")[-1]
        self.assertEqual(([buys, sales], [sales]), (row.before["proceso_ids"],
                                                    row.after["proceso_ids"]))
        self.assertEqual([], self.update_audit_today(found.id, {"proceso_ids": []}).proceso_ids)
        self.assertEqual([buys], self.update_audit_today(found.id, {"proceso_ids": [buys]}).proceso_ids)

    def test_the_same_citations_write_nothing(self) -> None:
        buys = self.process()
        found = self.create_audit({"proceso_ids": [buys]})
        before = len(self.rows("auditorias"))
        self.update_audit_today(found.id, {"proceso_ids": [buys]})
        self.assertEqual(before, len(self.rows("auditorias")))

    def test_unknown_processes_and_malformed_lists_are_refused(self) -> None:
        found = self.create_audit()
        for bad in ([999], [True], "1", [1.5], {"1": 1}):
            with self.subTest(value=bad):
                self.refused(ERRORS().ValidationError, audits.update, CLI, found.id,
                             {"proceso_ids": bad})
        self.assertEqual([], db.session.get(Auditoria, found.id).proceso_ids)

    def test_deleting_an_audit_removes_its_citations(self) -> None:
        buys = self.process()
        found = self.create_audit({"proceso_ids": [buys]})
        audits.delete(db.session, actor(ADMIN), found.id)
        db.session.commit()
        self.assertEqual([], db.session.execute(auditoria_procesos.select()).all())
        self.assertEqual([buys], [p.id_proceso for p in db.session.query(
            process_operations.ProcesoOperacion).all()])  # the process itself is kept

    def test_a_process_an_audit_cites_cannot_be_deleted(self) -> None:
        buys = self.process()
        found = self.create_audit({"proceso_ids": [buys]})
        message = self.refused(ERRORS().Conflict, process_operations.delete, actor(ADMIN), buys)
        self.assertEqual(process_operations.CITED_BY_AUDITS, message)
        self.update_audit_today(found.id, {"proceso_ids": []})
        process_operations.delete(db.session, actor(ADMIN), buys)
        db.session.commit()

    def test_a_process_a_programme_plans_cannot_be_deleted(self) -> None:
        buys = self.process()
        plan = self.programme()
        audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": buys})
        db.session.commit()
        message = self.refused(ERRORS().Conflict, process_operations.delete, actor(ADMIN), buys)
        self.assertEqual(process_operations.CITED_BY_PROGRAMMES, message)

    def test_the_process_lists_the_audits_and_programme_lines_citing_it(self) -> None:
        buys = self.process()
        plan = self.programme()
        line = audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": buys})
        found = self.create_audit({"proceso_ids": [buys]})
        db.session.commit()
        citations = process_operations.cited_by(db.session, actor(ADMIN), buys)
        self.assertEqual([found.id], [a.id for a in citations.auditorias])
        self.assertEqual([(line.id, plan.id)],
                         [(l.id, p.id) for l, p in citations.lineas_programa])
        nobody = process_operations.cited_by(db.session, actor(OPERATIVO), buys)
        self.assertEqual((None, None), (nobody.auditorias, nobody.lineas_programa))


class LinesTestCase(Base):
    def test_a_line_is_added_changed_and_removed_with_its_own_audit_rows(self) -> None:
        buys = self.process()
        plan = self.programme()
        line = audit_programmes.add_line(db.session, actor(RoleEnum.AUDITOR, user_id=8),
                                         plan.id, LINE | {"proceso_id": buys})
        db.session.commit()
        self.assertEqual((plan.id, buys, FrecuenciaAuditoria.anual, MetodoAuditoria.mixta, 8),
                         (line.programa_id, line.proceso_id, line.frecuencia, line.metodo,
                          line.created_by_id))
        self.assertEqual(("create", "Anual", "Mixta"),
                         (self.rows("programa_procesos")[-1].action,
                          self.rows("programa_procesos")[-1].after["frecuencia"],
                          self.rows("programa_procesos")[-1].after["metodo"]))
        audit_programmes.update_line(db.session, CLI, plan.id, line.id,
                                     {"frecuencia": "bienal", "metodo": "remota",
                                      "importancia": "Riesgo alto"})
        db.session.commit()
        self.assertEqual((FrecuenciaAuditoria.bienal, MetodoAuditoria.remota, "Riesgo alto"),
                         (line.frecuencia, line.metodo, line.importancia))
        self.assertEqual("update", self.rows("programa_procesos")[-1].action)
        before = len(self.rows("programa_procesos"))
        audit_programmes.update_line(db.session, CLI, plan.id, line.id, {"frecuencia": "bienal"})
        self.assertEqual(before, len(self.rows("programa_procesos")))  # nothing changed
        audit_programmes.remove_line(db.session, CLI, plan.id, line.id)
        db.session.commit()
        self.assertEqual("delete", self.rows("programa_procesos")[-1].action)
        self.assertEqual(0, db.session.query(ProgramaProceso).count())

    def test_the_pair_is_unique_and_the_rest_is_validated(self) -> None:
        buys, sales = self.process("Compras"), self.process("Ventas")
        plan = self.programme()
        audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": buys})
        db.session.commit()
        self.assertEqual(audit_programmes.LINE_DUPLICATE, self.refused(
            ERRORS().Conflict, audit_programmes.add_line, CLI, plan.id,
            LINE | {"proceso_id": buys}))
        base = LINE | {"proceso_id": sales}
        cases = {
            "no process": {k: v for k, v in base.items() if k != "proceso_id"},
            "unknown process": base | {"proceso_id": 999},
            "no frequency": {k: v for k, v in base.items() if k != "frecuencia"},
            "bad frequency": base | {"frecuencia": "Anual"},
            "daily": base | {"frecuencia": "diaria"},
            "no method": {k: v for k, v in base.items() if k != "metodo"},
            "bad method": base | {"metodo": "En el lugar"},
            "no importance": {k: v for k, v in base.items() if k != "importancia"},
            "blank importance": base | {"importancia": "   "},
            "null importance": base | {"importancia": None},
            "too long": base | {"importancia": "x" * 1001},
            "unknown key": base | {"estado": "x"},
            "programme key": base | {"programa_id": 1},
        }
        for name, data in cases.items():
            with self.subTest(case=name):
                self.refused(ERRORS().ValidationError, audit_programmes.add_line, CLI, plan.id,
                             data)
        audit_programmes.add_line(db.session, CLI, plan.id,
                                  base | {"importancia": "x" * 1000})  # up to 1000
        db.session.commit()
        self.assertEqual(["Mensual", "Trimestral", "Semestral", "Anual", "Bienal"],
                         [f.value for f in FrecuenciaAuditoria])
        self.assertEqual(["En el lugar", "A distancia", "Revisión documental", "Mixta"],
                         [m.value for m in MetodoAuditoria])

    def test_the_process_of_a_line_never_changes_and_lines_stay_in_their_programme(self) -> None:
        buys, sales = self.process("Compras"), self.process("Ventas")
        plan, other = self.programme(), self.programme(anio=2027)
        line = audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": buys})
        db.session.commit()
        self.assertEqual(audit_programmes.LINE_PROCESS_FIXED, self.refused(
            ERRORS().ValidationError, audit_programmes.update_line, CLI, plan.id, line.id,
            {"proceso_id": sales}))
        for call in (audit_programmes.update_line, audit_programmes.get_line):
            with self.subTest(call=call.__name__):
                args = (other.id, line.id) + (({"importancia": "x"},)
                                              if call is audit_programmes.update_line else ())
                self.refused(ERRORS().NotFound, call, CLI, *args)
        self.refused(ERRORS().NotFound, audit_programmes.remove_line, CLI, other.id, line.id)

    def test_an_approved_programme_still_edits_its_lines(self) -> None:
        buys, sales = self.process("Compras"), self.process("Ventas")
        plan = self.programme()
        line = audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": buys})
        self.approve(plan.id, self.person())
        self.assertIs(approved(), db.session.get(type(plan), plan.id).estado)
        audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": sales})
        audit_programmes.update_line(db.session, CLI, plan.id, line.id, {"metodo": "documental"})
        audit_programmes.remove_line(db.session, CLI, plan.id, line.id)
        db.session.commit()
        self.assertEqual([sales], [l.proceso_id for l in audit_programmes.lines_of(db.session,
                                                                                  plan.id)])
        # The only thing approval locks is the year (unchanged rule).
        self.refused(ERRORS().ValidationError, audit_programmes.update, CLI, plan.id,
                     {"anio": 2027})

    def test_lines_follow_the_programme_grants(self) -> None:
        buys = self.process()
        plan = self.programme()
        data = LINE | {"proceso_id": buys}
        for who in (actor(OPERATIVO), actor(ADMIN, scopes={"read"})):
            with self.subTest(actor=who):
                self.refused(ERRORS().PermissionDenied, audit_programmes.add_line, who, plan.id,
                             data)
        self.refused(ERRORS().NotFound, audit_programmes.add_line, CLI, 999, data)
        agent = actor(RoleEnum.AUDITOR, channel="mcp")
        line = audit_programmes.add_line(db.session, agent, plan.id, data)
        audit_programmes.remove_line(db.session, agent, plan.id, line.id)  # editing, not deleting
        db.session.commit()

    def test_deleting_a_programme_deletes_its_lines_first(self) -> None:
        buys = self.process()
        plan = self.programme()
        audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": buys})
        db.session.commit()
        audit_programmes.delete(db.session, actor(ADMIN), plan.id)
        db.session.commit()
        self.assertEqual(0, db.session.query(ProgramaProceso).count())
        self.assertEqual(["create", "delete"], [r.action for r in self.rows("programa_procesos")])
        self.assertEqual("delete", self.rows("programas_auditoria")[-1].action)

    def test_the_lines_field_replaces_the_set_keyed_by_process(self) -> None:
        buys, sales, plant = self.process("Compras"), self.process("Ventas"), self.process("Planta")
        plan = audit_programmes.create(db.session, CLI, PROGRAMME | {"lineas": {
            str(buys): LINE, str(sales): LINE | {"frecuencia": "mensual"}}})
        db.session.commit()
        self.assertEqual({buys: FrecuenciaAuditoria.anual, sales: FrecuenciaAuditoria.mensual},
                         {l.proceso_id: l.frecuencia
                          for l in audit_programmes.lines_of(db.session, plan.id)})
        audit_programmes.update(db.session, CLI, plan.id, {"lineas": {
            str(sales): {"metodo": "remota"}, plant: LINE}})  # an int key is accepted too
        db.session.commit()
        lines = {l.proceso_id: l for l in audit_programmes.lines_of(db.session, plan.id)}
        self.assertEqual({sales, plant}, lines.keys())  # Compras was left out: removed
        self.assertEqual((MetodoAuditoria.remota, FrecuenciaAuditoria.mensual),
                         (lines[sales].metodo, lines[sales].frecuencia))
        audit_programmes.update(db.session, CLI, plan.id, {"lineas": {}})
        db.session.commit()
        self.assertEqual([], audit_programmes.lines_of(db.session, plan.id))
        for bad in ([], "x", {"abc": LINE}, {str(buys): "x"}, {str(buys): LINE | {"x": 1}},
                    {str(buys): {"frecuencia": "anual"}}, {"999": LINE},
                    {f"0{buys}": LINE}, {str(buys): LINE, f"0{buys}": LINE}, {"0": LINE}):
            with self.subTest(value=bad):
                self.refused(ERRORS().ValidationError, audit_programmes.update, CLI, plan.id,
                             {"lineas": bad})
        self.assertEqual([], audit_programmes.lines_of(db.session, plan.id))
        audit_programmes.update(db.session, CLI, plan.id, {"alcance": "Nuevo"})  # untouched
        self.assertEqual("Nuevo", db.session.get(type(plan), plan.id).alcance)


class CoverageTestCase(Base):
    def test_each_line_shows_the_audits_of_the_programme_citing_its_process(self) -> None:
        buys, sales, plant = self.process("Compras"), self.process("Ventas"), self.process("Planta")
        plan, other = self.programme(), self.programme(anio=2027)
        for process in (buys, sales, plant):
            audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": process})
        first = self.create_audit({"programa_id": plan.id, "proceso_ids": [buys, sales],
                                   "fecha": date(2026, 6, 1)})
        second = self.create_audit({"programa_id": plan.id, "proceso_ids": [buys],
                                    "fecha": date(2026, 3, 1)})
        self.create_audit({"programa_id": other.id, "proceso_ids": [plant],
                           "fecha": date(2027, 1, 5)})  # another programme: not counted
        self.create_audit({"proceso_ids": [plant]})  # no programme: not counted
        db.session.commit()
        covered = audit_programmes.coverage(db.session, actor(RoleEnum.AUDITOR), plan.id)
        self.assertEqual(["Compras", "Planta", "Ventas"], [c.proceso.proceso for c in covered])
        self.assertEqual([[second.id, first.id], [], [first.id]],
                         [[a.id for a in c.auditorias] for c in covered])  # by audit date
        self.refused(ERRORS().PermissionDenied, audit_programmes.coverage, actor(OPERATIVO),
                     plan.id)


    def test_a_cancelled_audit_does_not_cover_a_line(self) -> None:
        buys = self.process("Compras")
        plan = self.programme()
        audit_programmes.add_line(db.session, CLI, plan.id, LINE | {"proceso_id": buys})
        cancelled = self.create_audit({"programa_id": plan.id, "proceso_ids": [buys]})
        self.update_audit_today(cancelled.id, {"estado": "CANCELADA"})
        (line,) = audit_programmes.coverage(db.session, actor(RoleEnum.AUDITOR), plan.id)
        self.assertEqual([], line.auditorias)


class InformedPersonTestCase(Base):
    def test_the_person_a_report_went_to_cannot_be_deleted(self) -> None:
        from app.services import people

        audit = self.create_audit()
        self.complete(audit.id)
        informed = db.session.get(Auditoria, audit.id).informado_a_id
        self.refused(ERRORS().Conflict, people.delete, CLI, informed)

class WebTestCase(ScreensBase):
    def process(self, name: str = "Compras") -> int:
        with self.app.app_context():
            found = process_operations.create(db.session, SYSTEM, {"proceso": name})
            db.session.commit()
            return found.id_proceso

    def line(self, programme_id: int, process_id: int, **values) -> int:
        with self.app.app_context():
            found = audit_programmes.add_line(db.session, SYSTEM, programme_id,
                                              LINE | {"proceso_id": process_id} | values)
            db.session.commit()
            return found.id

    def form(self, **values) -> dict:
        return {"area_auditada": "Compras", "fecha": "2026-10-05", "auditor": "Luis",
                "resultado": "Dos hallazgos", "accion_correctiva": "", "estado": "PENDIENTE",
                "conclusion": "", "fecha_informe": "", "informado_a_id": ""} | values

    def test_the_audit_form_saves_the_report_and_the_processes_and_the_page_shows_them(self) -> None:
        buys = self.process("Compras")
        self.login(AUDITOR)
        form = self.html(f"{AUD}/nueva")
        for label in ("Conclusión del informe", "Fecha del informe", "Informado a",
                      "Procesos auditados"):
            self.assertIn(label, form)
        self.assertIn("Conforme con observaciones", form)
        self.post(f"{AUD}/nueva", self.form(
            estado="COMPLETADA", conclusion="con_observaciones", fecha_informe="2026-10-06",
            informado_a_id=str(self.eva), proceso_ids=str(buys)))
        audit_id = self.count(Auditoria)
        found = self.load(Auditoria, audit_id)
        self.assertEqual((ConclusionAuditoria.con_observaciones, date(2026, 10, 6), self.eva),
                         (found.conclusion, found.fecha_informe, found.informado_a_id))
        page = self.html(self.detail(audit_id))
        for text in ("Conforme con observaciones", "06/10/2026", "Eva Ruiz", "Compras"):
            self.assertIn(text, page)
        self.assertIn(f"/procesos/{buys}", page)
        html = self.pdf_html(f"{AUD}/exportar_pdf/{audit_id}", "app.routes.auditoria_routes")
        fields = self.pdf_fields(html)
        self.assertEqual(("Conforme con observaciones", "06/10/2026", "Eva Ruiz", "Compras"),
                         (fields["Conclusión del informe"], fields["Fecha del informe"],
                          fields["Informado a"], fields["Procesos auditados"]))

    def test_completing_without_the_report_is_refused_and_the_input_is_kept(self) -> None:
        self.login(AUDITOR)
        page = self.rerendered(f"{AUD}/nueva", self.form(estado="COMPLETADA", resultado="Texto X"))
        self.assertIn("Para completar la auditoría indica la conclusión", page)
        self.assertIn("Texto X", page)
        self.assertEqual(0, self.count(Auditoria))

    def test_a_future_report_date_is_refused_on_the_form(self) -> None:
        self.login(AUDITOR)
        from unittest.mock import patch

        with patch("app.routes.auditoria_routes.local_today", return_value=date(2026, 10, 10)):
            page = self.rerendered(f"{AUD}/nueva", self.form(fecha_informe="2026-10-11"))
        self.assertIn("no puede ser posterior a hoy", page)

    def test_a_legacy_completed_audit_still_saves_from_the_form(self) -> None:
        audit_id = self.audit()
        with self.app.app_context():
            db.session.execute(Auditoria.__table__.update().values(
                estado=EstadoAuditoriaEnum.COMPLETADA))
            db.session.commit()
        self.login(AUDITOR)
        self.post(f"{AUD}/editar/{audit_id}", self.form(estado="COMPLETADA", resultado="Nuevo"))
        self.assertEqual("Nuevo", self.load(Auditoria, audit_id).resultado)

    def test_the_programme_page_manages_its_lines_and_flags_the_unaudited(self) -> None:
        buys, sales = self.process("Compras"), self.process("Ventas")
        pid = self.programme(2026)
        self.login(AUDITOR)
        page = self.html(f"{PROG}/{pid}")
        self.assertIn("Este programa todavía no planifica ningún proceso.", page)
        new = f"{PROG}/{pid}/procesos/nuevo"
        form = self.html(new)
        for text in ("Frecuencia de auditoría", "Método de auditoría", "Importancia del proceso",
                     "En el lugar", "Revisión documental", "Bienal"):
            self.assertIn(text, form)
        bad = self.rerendered(new, {"proceso_id": str(buys), "frecuencia": "anual",
                                    "metodo": "mixta", "importancia": ""})
        self.assertIn("Este campo es obligatorio", bad)
        self.post(new, {"proceso_id": str(buys), "frecuencia": "anual", "metodo": "mixta",
                        "importancia": "Hubo desvíos"}, expect=f"{PROG}/{pid}")
        self.post(new, {"proceso_id": str(sales), "frecuencia": "mensual", "metodo": "remota",
                        "importancia": "Riesgo de proveedor"}, expect=f"{PROG}/{pid}")
        self.assertNotIn("Compras", self.select(self.html(new), "proceso_id"))  # already planned
        audit_id = self.audit(programa_id=pid, proceso_ids=[buys])
        page = self.html(f"{PROG}/{pid}")
        self.assertIn("Procesos planificados", page)
        self.assertIn("Hubo desvíos", page)
        self.assertIn(f'href="{AUD}/{audit_id}"', page)  # the audit citing Compras
        self.assertEqual(1, page.count("Sin auditar"))  # only Ventas has none
        with self.app.app_context():
            line = db.session.query(ProgramaProceso).filter_by(proceso_id=buys).one().id
        edit = f"{PROG}/{pid}/procesos/{line}/editar"
        self.assertNotIn("proceso_id", self.html(edit))
        self.post(edit, {"frecuencia": "bienal", "metodo": "documental", "importancia": "Nuevo"},
                  expect=f"{PROG}/{pid}")
        found = self.load(ProgramaProceso, line)
        self.assertEqual((FrecuenciaAuditoria.bienal, MetodoAuditoria.documental, "Nuevo"),
                         (found.frecuencia, found.metodo, found.importancia))
        pdf = self.pdf_html(f"{PROG}/{pid}/pdf", "app.routes.audit_programme_routes")
        self.assertIn("Procesos planificados", pdf)
        self.assertIn("<td>Compras</td><td>Bienal</td><td>Revisión documental</td>", pdf)
        self.post(f"{PROG}/{pid}/procesos/{line}/eliminar", expect=f"{PROG}/{pid}")
        self.assertIsNone(self.load(ProgramaProceso, line))

    def test_an_approved_programme_still_takes_lines_and_a_line_of_another_is_a_404(self) -> None:
        buys = self.process()
        pid, other = self.programme(2026, approved=True), self.programme(2027)
        line = self.line(other, buys)
        self.login(AUDITOR)
        self.post(f"{PROG}/{pid}/procesos/nuevo", {
            "proceso_id": str(buys), "frecuencia": "anual", "metodo": "mixta",
            "importancia": "x"}, expect=f"{PROG}/{pid}")
        self.assertEqual(404, self.client.get(f"{PROG}/{pid}/procesos/{line}/editar").status_code)
        self.assertEqual(404, self.client.post(
            f"{PROG}/{pid}/procesos/{line}/eliminar", data={}).status_code)

    def test_lines_are_for_writers_of_audits_only(self) -> None:
        pid = self.programme()
        self.login(RoleEnum.OPERATIVO)
        self.denied("get", f"{PROG}/{pid}/procesos/nuevo")
        self.denied("post", f"{PROG}/{pid}/procesos/1/eliminar")

    def test_the_process_page_lists_its_audits_and_programme_lines_and_refuses_its_delete(self) -> None:
        buys, free = self.process("Compras"), self.process("Libre")
        pid = self.programme(2026)
        self.line(pid, buys)
        audit_id = self.audit(proceso_ids=[buys])
        self.login(ADMIN)
        page = self.html(f"/procesos/{buys}")
        for text in ("Auditorías · 9.2", "Programas de auditoría · 9.2.2", "Programa 2026",
                     f"Auditoría n.º {audit_id}"):
            self.assertIn(text, page)
        self.assertNotIn("Eliminar", page)  # cited: no delete offered
        response = self.client.post(f"/procesos/{buys}/eliminar", data={})
        self.assertEqual(302, response.status_code)
        self.assertIn(("danger", process_operations.CITED_BY_AUDITS), self.flashes())
        self.assertIsNotNone(self.load(process_operations.ProcesoOperacion, buys))
        # An uncited process is still deleted as before.
        self.assertIn("Eliminar", self.html(f"/procesos/{free}"))
        self.post(f"/procesos/{free}/eliminar", expect="/procesos/")
        self.assertIsNone(self.load(process_operations.ProcesoOperacion, free))
        # A reader of processes who may not read audits sees no audit cards.
        self.login(RoleEnum.OPERATIVO)
        self.assertNotIn("Auditorías · 9.2", self.html(f"/procesos/{buys}"))

    def test_an_audit_row_is_written_for_each_line_change(self) -> None:
        buys = self.process()
        pid = self.programme()
        self.line(pid, buys)
        with self.app.app_context():
            rows = db.session.query(AuditLog).filter_by(entity_type="programa_procesos").count()
        self.assertEqual(1, rows)


class McpTestCase(McpDbCase):
    async def test_audit_report_and_processes_through_mcp(self) -> None:
        who = mcp_actor(RoleEnum.AUDITOR)
        process = (await self.call(who, "qms_create", {
            "module": "procesos", "data": {"proceso": "Compras"}})).structured_content["id"]
        person = (await self.call(who, "qms_create", {
            "module": "personas", "data": {"nombre": "Marta Gil"}})).structured_content["id"]
        data = {"area_auditada": "Calidad", "fecha": "2026-10-01", "auditor": "Ana",
                "resultado": "Sin hallazgos", "proceso_ids": [process]}
        created = await self.call(who, "qms_create", {"module": "auditorias", "data": data})
        self.assertFalse(created.is_error, created.content)
        record = created.structured_content
        self.assertEqual(([process], None, None, None),
                         (record["proceso_ids"], record["conclusion"], record["fecha_informe"],
                          record["informado_a_id"]))
        refused = await self.call(who, "qms_update", {
            "module": "auditorias", "id": record["id"], "data": {"estado": "COMPLETADA"}})
        self.assertTrue(refused.is_error)
        self.assertIn("Para completar la auditoría", refused.content[0].text)
        future = await self.call(who, "qms_update", {"module": "auditorias", "id": record["id"],
                                                     "data": {"fecha_informe": "2999-01-01"}})
        self.assertTrue(future.is_error)
        self.assertIn("posterior a hoy", future.content[0].text)
        completed = await self.call(who, "qms_update", {
            "module": "auditorias", "id": record["id"],
            "data": {"estado": "COMPLETADA", "conclusion": "no_conforme",
                     "fecha_informe": "2026-10-02", "informado_a_id": person,
                     "proceso_ids": []}})
        self.assertFalse(completed.is_error, completed.content)
        self.assertEqual(("Completada", "No conforme", "2026-10-02", person, []),
                         tuple(completed.structured_content[k] for k in (
                             "estado", "conclusion", "fecha_informe", "informado_a_id",
                             "proceso_ids")))
        modules = (await self.call(who, "qms_modules")).structured_content
        described = {m["slug"]: m for m in modules["modules"]}["auditorias"]
        by_name = {f["name"]: f for f in described["fields"]}
        self.assertEqual(["conforme", "con_observaciones", "no_conforme"],
                         list(by_name["conclusion"]["allowed"]))
        self.assertFalse({"conclusion", "fecha_informe", "informado_a_id",
                          "proceso_ids"} & {f["name"] for f in described["fields"] if f["required"]})

    async def test_programme_lines_through_mcp(self) -> None:
        who = mcp_actor(RoleEnum.AUDITOR)
        process = (await self.call(who, "qms_create", {
            "module": "procesos", "data": {"proceso": "Compras"}})).structured_content["id"]
        created = await self.call(who, "qms_create", {"module": "programas_auditoria", "data": {
            "anio": 2026, "objetivos": "Todo", "alcance": "SGC",
            "lineas": {str(process): LINE}}})
        self.assertFalse(created.is_error, created.content)
        self.assertEqual({str(process): {"frecuencia": "Anual", "metodo": "Mixta",
                                         "importancia": LINE["importancia"]}},
                         created.structured_content["lineas"])
        updated = await self.call(who, "qms_update", {
            "module": "programas_auditoria", "id": created.structured_content["id"],
            "data": {"lineas": {str(process): {"frecuencia": "mensual"}}}})
        self.assertFalse(updated.is_error, updated.content)
        self.assertEqual("Mensual", updated.structured_content["lineas"][str(process)]["frecuencia"])
        got = await self.call(who, "qms_get", {"module": "programas_auditoria",
                                               "id": created.structured_content["id"]})
        self.assertEqual(updated.structured_content["lineas"], got.structured_content["lineas"])
        bad = await self.call(who, "qms_update", {
            "module": "programas_auditoria", "id": created.structured_content["id"],
            "data": {"lineas": {"x": LINE}}})
        self.assertTrue(bad.is_error)
        self.assertIn("lineas", bad.content[0].text)
        cleared = await self.call(who, "qms_update", {
            "module": "programas_auditoria", "id": created.structured_content["id"],
            "data": {"lineas": {}}})
        self.assertEqual({}, cleared.structured_content["lineas"])

    async def test_a_cited_process_cannot_be_deleted_through_the_web_service_after_mcp(self) -> None:
        who = mcp_actor(RoleEnum.AUDITOR)
        process = (await self.call(who, "qms_create", {
            "module": "procesos", "data": {"proceso": "Compras"}})).structured_content["id"]
        await self.call(who, "qms_create", {"module": "auditorias", "data": {
            "area_auditada": "Calidad", "fecha": "2026-10-01", "auditor": "Ana",
            "resultado": "OK", "proceso_ids": [process]}})
        with self.assertRaises(errors().Conflict):
            process_operations.delete(db.session, actor(ADMIN), process)
        db.session.rollback()

