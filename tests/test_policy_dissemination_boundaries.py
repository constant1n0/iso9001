"""S3: inclusive effective date, exclusive supersession/withdrawal date."""
from datetime import date, timedelta
from test_nonconformity_service import ServiceBase
from test_policy_dissemination import ADMIN, DAY, LOG, PLAN, fixture
from test_communication_independent import hashes
from app.extensions import db
from app.models import AuditLog
from app.services import communication, communication_log, document_revisions
from app.services.errors import ValidationError


class CitationBoundaries(ServiceBase):
    def test_current_superseded_and_withdrawn_intervals(self):
        document_id, revision_id = fixture()
        end = DAY + timedelta(days=3)
        error = 'La revisión citada no estaba vigente en la fecha de comunicación.'

        def probe(revision, on, accepted):
            # A separate plan prevents the existing chronological guard masking
            # the citation-date validator on an earlier historical date.
            plan = communication.items.create(db.session, ADMIN, PLAN)
            db.session.commit()
            before = hashes(), db.session.query(AuditLog).count()
            payload = LOG | dict(plan_id=plan.id, date=on,
                next_date=date(2021, 1, 1), policy_revision_id=revision,
                stakeholder_ids=[1])
            if accepted:
                row = communication_log.items.create(db.session, ADMIN, payload,
                    today=date(2020, 2, 1))
                db.session.commit()
                self.assertEqual((revision, on, [1]),
                    (row.policy_revision_id, row.date, row.stakeholder_ids))
            else:
                with self.assertRaises(ValidationError) as caught:
                    communication_log.items.create(db.session, ADMIN, payload,
                        today=date(2020, 2, 1))
                self.assertEqual(error, caught.exception.message)
                db.session.commit()
                self.assertEqual(before, (hashes(), db.session.query(AuditLog).count()))

        probe(revision_id, DAY - timedelta(days=1), False)
        probe(revision_id, DAY, True)
        draft = document_revisions.start_draft(db.session, ADMIN, document_id,
            dict(author_id=1, change_summary='Second issue'))
        document_revisions.submit(db.session, ADMIN, draft.id)
        document_revisions.approve(db.session, ADMIN, draft.id,
            approver_id=2, today=end)
        document_revisions.publish(db.session, ADMIN, draft.id, today=end)
        db.session.commit()
        probe(revision_id, DAY, True)
        probe(revision_id, end - timedelta(days=1), True)
        probe(revision_id, end, False)
        probe(revision_id, end + timedelta(days=1), False)
        probe(draft.id, end - timedelta(days=1), False)
        probe(draft.id, end, True)
        document_revisions.withdraw(db.session, ADMIN, document_id,
            'Retired', today=end + timedelta(days=2))
        db.session.commit()
        probe(draft.id, end + timedelta(days=1), True)
        probe(draft.id, end + timedelta(days=2), False)
