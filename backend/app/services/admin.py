"""Bounded Admin operations and human-readable report exports."""

import csv
import html
import io
import textwrap
import zipfile

from app.db.collections import Collection
from app.models.attendance import AttendanceDocument
from app.models.auth import ParticipantDocument
from app.models.judging import JudgeProfileDocument
from app.models.registration import (
    PaymentObligationDocument,
    RegistrationDocument,
    TeamDocument,
)
from app.models.results import CertificateDocument, ResultDocument
from app.repositories.firestore import FirestoreRepository


class AdminService:
    def __init__(self, client):
        self.client = client
        self.models = {
            "participants": (Collection.PARTICIPANTS, ParticipantDocument),
            "registrations": (Collection.REGISTRATIONS, RegistrationDocument),
            "teams": (Collection.TEAMS, TeamDocument),
            "payments": (Collection.PAYMENT_OBLIGATIONS, PaymentObligationDocument),
            "attendance": (Collection.ATTENDANCE, AttendanceDocument),
            "judges": (Collection.JUDGES, JudgeProfileDocument),
            "results": (Collection.EVENT_RESULTS, ResultDocument),
            "certificates": (Collection.CERTIFICATES, CertificateDocument),
        }
        self.report_aliases = {
            "participant-list": "participant-list",
            "college-wise": "college-wise",
            "event-wise": "event-wise",
            "team-list": "team-list",
            "payment-collection": "payment-collection",
            "pending-payment": "pending-payment",
            "on-spot": "on-spot",
            "daily-registration": "daily-registration",
            "daily-collection": "daily-collection",
        }

    def bounded(self, name, limit=100):
        collection, model = self.models[name]
        return FirestoreRepository(self.client, collection, model).bounded_list(limit=min(limit, 100)).items

    def dashboard(self):
        values = {key: len(self.bounded(key)) for key in self.models}
        payments = self.bounded("payments")
        attendance = self.bounded("attendance")
        values.update(
            total_amount_collected=sum(item.amount_paid_paise for item in payments),
            total_amount_pending=sum(max(0, item.amount_paise - item.amount_paid_paise) for item in payments),
            checked_in=sum(item.checked_in for item in attendance),
            checked_out=sum(item.checked_out for item in attendance),
            published_results=sum(item.status.value == "PUBLISHED" for item in self.bounded("results")),
            unread_notifications=0,
        )
        return values

    def _doc(self, collection: Collection, document_id: str | None):
        if not document_id:
            return {}
        snapshot = self.client.collection(collection.value).document(document_id).get()
        return (snapshot.to_dict() or {}) if snapshot.exists else {}

    def _user(self, user_id: str | None):
        return self._doc(Collection.USERS, user_id)

    def _event(self, event_id: str | None):
        return self._doc(Collection.EVENTS, event_id)

    def _team(self, team_id: str | None):
        return self._doc(Collection.TEAMS, team_id)

    def _team_members(self, team_id: str | None):
        if not team_id:
            return []
        return [snapshot.to_dict() or {} for snapshot in self.client.collection(Collection.TEAM_MEMBERS.value).where("team_id", "==", team_id).limit(100).stream()]

    def _participations(self, registration_id: str | None):
        if not registration_id:
            return []
        return [snapshot.to_dict() or {} for snapshot in self.client.collection(Collection.EVENT_PARTICIPATIONS.value).where("registration_id", "==", registration_id).limit(25).stream()]

    def _registration_context(self, registration_id: str | None):
        registration = self._doc(Collection.REGISTRATIONS, registration_id)
        payment = self._doc(Collection.PAYMENT_OBLIGATIONS, registration.get("payment_obligation_id"))
        parts = self._participations(registration_id)
        events = [self._event(part.get("event_id")) for part in parts]
        teams = [self._team(part.get("team_id")) for part in parts if part.get("team_id")]
        return registration, payment, parts, events, teams

    def _participation_rows(self, registration_id: str | None):
        rows = []
        for part in self._participations(registration_id):
            event = self._event(part.get("event_id"))
            team = self._team(part.get("team_id"))
            roster_names = [self._user(member_id).get("full_name", member_id) for member_id in part.get("roster_snapshot", [])]
            rows.append({
                "event_name": event.get("name") or "Unknown event",
                "event_code": event.get("code", ""),
                "team_name": team.get("name", "") if team else "",
                "selected_member_count": len(part.get("roster_snapshot", [])),
                "participation_type": part.get("participation_type", ""),
                "roster_names": "; ".join(roster_names),
            })
        return rows

    def row(self, kind, document):
        if kind == "participants":
            return self.participant_row(document)
        if kind == "registrations":
            registration, payment, _, _, _ = self._registration_context(document.id)
            user = self._user(registration.get("participant_user_id"))
            participant = self._doc(Collection.PARTICIPANTS, registration.get("participant_user_id"))
            contexts = self._participation_rows(document.id)
            return {
                "participant_name": user.get("full_name", ""), "email": user.get("email", ""), "college": participant.get("college", ""),
                "event_name": "; ".join(row["event_name"] for row in contexts), "event_code": "; ".join(row["event_code"] for row in contexts),
                "team_name": "; ".join(dict.fromkeys(row["team_name"] for row in contexts if row["team_name"])),
                "selected_member_count": "; ".join(str(row["selected_member_count"]) for row in contexts),
                "registration_number": registration.get("registration_number", ""), "registration_status": registration.get("status", ""),
                "payment_status": payment.get("status", ""), "amount_paid_paise": int(payment.get("amount_paid_paise", 0)),
                "amount_due_paise": max(0, int(payment.get("amount_paise", 0)) - int(payment.get("amount_paid_paise", 0))),
                "source": registration.get("source", ""), "created_at": str(registration.get("created_at", "")),
            }
        if kind == "payments":
            registration, payment, _, _, _ = self._registration_context(document.registration_id)
            user = self._user(document.participant_user_id)
            contexts = self._participation_rows(document.registration_id)
            order_snapshot = (self.client.collection(Collection.PAYMENT_ORDERS.value).document(payment["manual_payment_id"]).get()
                              if payment.get("manual_payment_id") else next(self.client.collection(Collection.PAYMENT_ORDERS.value).where("obligation_id", "==", document.id).limit(1).stream(), None))
            order = order_snapshot.to_dict() if order_snapshot else {}
            return {
                "payment_method": str(order.get("provider", "")).upper(), "utr": order.get("utr", ""),
                "verification_status": order.get("status", ""), "submitted_at": str(order.get("submitted_at", "")),
                "verified_at": str(order.get("verified_at", "")), "verified_by": self._user(order.get("verified_by")).get("full_name", ""),
                "participant_name": user.get("full_name", ""), "college": self._doc(Collection.PARTICIPANTS, document.participant_user_id).get("college", ""),
                "event_name": "; ".join(row["event_name"] for row in contexts), "team_name": "; ".join(dict.fromkeys(row["team_name"] for row in contexts if row["team_name"])),
                "registration_number": registration.get("registration_number", ""), "payment_provider": order.get("provider", "ON_SPOT" if str(document.id).startswith("onspot:") else ""),
                "payment_reference": order.get("provider_payment_id") or order.get("provider_order_id", ""), "amount_paise": document.amount_paise,
                "amount_paid_paise": document.amount_paid_paise, "payment_status": document.status.value, "payment_date": str(order.get("updated_at", document.updated_at)),
            }
        if kind == "attendance":
            event = self._event(document.event_id); team = self._team(document.team_id); user = self._user(document.participant_id)
            return {"participant_name": user.get("full_name", ""), "event_name": event.get("name") or "Unknown event", "event_code": event.get("code", ""), "team_name": team.get("name", "") if team else "", "event_participation_id": document.event_participation_id, "checked_in": document.checked_in, "checked_out": document.checked_out, "checked_in_at": document.checked_in_at.isoformat() if document.checked_in_at else "", "checked_out_at": document.checked_out_at.isoformat() if document.checked_out_at else ""}
        if kind == "results":
            event = self._event(document.event_id); team = self._team(document.team_id); user = self._user(document.participant_id)
            return {"participant_name": user.get("full_name", ""), "event_name": event.get("name") or "Unknown event", "event_code": event.get("code", ""), "team_name": team.get("name", "") if team else "", "score": document.score, "rank": document.rank, "status": document.status.value}
        if kind == "certificates":
            event = self._event(document.event_id); user = self._user(document.participant_id)
            return {"participant_name": user.get("full_name", ""), "event_name": event.get("name") or "Unknown event", "event_code": event.get("code", ""), "certificate_identifier": document.certificate_identifier, "certificate_type": document.certificate_type, "rank": document.rank or "", "status": document.status.value, "published": document.is_published}
        if kind == "teams":
            owner = self._user(document.owner_user_id); members = self._team_members(document.id)
            member_names = [self._user(member.get("participant_user_id")).get("full_name", member.get("participant_user_id", "")) for member in members if member.get("active", True)]
            event_names = []; registration_numbers = []
            for part in self.client.collection(Collection.EVENT_PARTICIPATIONS.value).where("team_id", "==", document.id).limit(100).stream():
                part_data = part.to_dict() or {}; event_names.append(self._event(part_data.get("event_id")).get("name", "Unknown event"))
                registration = self._doc(Collection.REGISTRATIONS, part_data.get("registration_id"))
                if registration.get("registration_number"): registration_numbers.append(registration["registration_number"])
            return {"team_name": document.name, "leader_name": owner.get("full_name", document.owner_user_id), "member_names": "; ".join(member_names), "member_count": len(member_names), "event_name": "; ".join(dict.fromkeys(event_names)), "registration_number": "; ".join(dict.fromkeys(registration_numbers)), "active": document.active}
        return {key: value.value if hasattr(value, "value") else str(value) for key, value in document.model_dump().items() if key not in {"password_hash"}}

    def participant_row(self, document):
        user = self._user(document.user_id); registrations = list(self.client.collection(Collection.REGISTRATIONS.value).where("participant_user_id", "==", document.user_id).limit(100).stream())
        event_names = []; team_names = []; registration_numbers = []; registration_statuses = []; payment_statuses = []; amount_paid = 0; amount_due = 0; registration_dates = []; sources = []
        for snapshot in registrations:
            registration = snapshot.to_dict() or {}; registration_numbers.append(registration.get("registration_number", "")); registration_statuses.append(registration.get("status", "")); sources.append(registration.get("source", "")); registration_dates.append(str(registration.get("created_at", "")))
            payment = self._doc(Collection.PAYMENT_OBLIGATIONS, registration.get("payment_obligation_id")); payment_statuses.append(payment.get("status", "")); amount_paid += int(payment.get("amount_paid_paise", 0)); amount_due += max(0, int(payment.get("amount_paise", 0)) - int(payment.get("amount_paid_paise", 0)))
            for context in self._participation_rows(snapshot.id):
                event_names.append(context["event_name"])
                if context["team_name"]: team_names.append(context["team_name"])
        return {"full_name": user.get("full_name", ""), "student_id": document.student_id or "", "college": document.college or "", "department": document.department or "", "course": document.course or "", "year_of_study": document.year_of_study or "", "semester": document.semester or "", "mobile": document.contact_phone or "", "whatsapp": document.whatsapp_number or "", "email": user.get("email", ""), "registration_numbers": "; ".join(registration_numbers), "registered_events": "; ".join(dict.fromkeys(event_names)), "teams": "; ".join(dict.fromkeys(team_names)), "registration_status": "; ".join(dict.fromkeys(registration_statuses)), "payment_status": "; ".join(dict.fromkeys(payment_statuses)), "amount_paid_paise": amount_paid, "amount_due_paise": amount_due, "registration_source": "; ".join(dict.fromkeys(sources)), "registration_date": "; ".join(registration_dates)}

    def _derived_rows(self, kind):
        if kind in {"participant-list", "college-wise"}:
            return [self.participant_row(document) for document in self.bounded("participants")]
        if kind == "event-wise":
            rows = []
            for registration in self.bounded("registrations"):
                context = self._registration_context(registration.id); user = self._user(context[0].get("participant_user_id")); participant = self._doc(Collection.PARTICIPANTS, context[0].get("participant_user_id")); payment = context[1]
                for part in self._participation_rows(registration.id): rows.append({"event_name": part["event_name"], "event_code": part["event_code"], "participant_name": user.get("full_name", ""), "college": participant.get("college", ""), "student_id": participant.get("student_id", ""), "mobile": participant.get("contact_phone", ""), "email": user.get("email", ""), "team_name": part["team_name"], "registration_number": context[0].get("registration_number", ""), "payment_status": payment.get("status", "")})
            return rows
        if kind == "team-list": return [self.row("teams", document) for document in self.bounded("teams")]
        if kind in {"payment-collection", "pending-payment", "daily-collection"}:
            rows = [self.row("payments", document) for document in self.bounded("payments")]
            return [row for row in rows if kind == "pending-payment" and row["payment_status"] != "PAID" or kind != "pending-payment" and row["payment_status"] == "PAID"]
        if kind in {"on-spot", "daily-registration"}:
            rows = [self.row("registrations", document) for document in self.bounded("registrations")]
            return [row for row in rows if kind == "daily-registration" or row["source"] == "ON_SPOT"]
        return []

    def rows(self, kind):
        if kind in self.report_aliases: return self._derived_rows(self.report_aliases[kind])
        if kind not in self.models: return []
        return [self.row(kind, document) for document in self.bounded(kind)]

    @staticmethod
    def _display_key(key):
        labels = {"participant_name": "Participant", "full_name": "Participant Name", "event_name": "Event Name", "event_code": "Event Code", "team_name": "Team Name", "registration_number": "Registration Number", "payment_provider": "Payment Provider", "payment_reference": "Payment Reference", "payment_status": "Payment Status", "registration_status": "Registration Status", "amount_paise": "Amount (paise)", "amount_paid_paise": "Amount Paid (paise)", "amount_due_paise": "Amount Due (paise)", "selected_member_count": "Selected Member Count", "registration_source": "Registration Source", "member_names": "Member Names", "member_count": "Member Count", "leader_name": "Leader Name"}
        return labels.get(key, key.replace("_", " ").title())

    def _export_rows(self, kind):
        return [{self._display_key(key): value for key, value in row.items() if key != "id" and not key.endswith("_id")} for row in self.rows(kind)]

    def csv_bytes(self, kind):
        rows = self._export_rows(kind); fields = list(rows[0]) if rows else ["Message"]; output = io.StringIO(newline=""); writer = csv.DictWriter(output, fieldnames=fields); writer.writeheader(); writer.writerows(rows or [{"Message": "No records"}]); return output.getvalue().encode("utf-8-sig")

    def xlsx_bytes(self, kind):
        rows = self._export_rows(kind); fields = list(rows[0]) if rows else ["Message"]; sheet = io.StringIO(); sheet.write('<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>')
        for row in [fields] + [[str(item.get(field, "")) for field in fields] for item in rows]: sheet.write("<row>" + "".join(f'<c t="inlineStr"><is><t>{html.escape(value)}</t></is></c>' for value in row) + "</row>")
        sheet.write("</sheetData></worksheet>"); buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
            archive.writestr("_rels/.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            archive.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Payments" sheetId="1" r:id="rId1"/></sheets></workbook>')
            archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
            archive.writestr("xl/worksheets/sheet1.xml", sheet.getvalue())
        return buffer.getvalue()

    def pdf_bytes(self, kind):
        rows = self._export_rows(kind)
        lines = ["OBSIDIAN REPORT - " + kind.upper(), ""]
        for row in rows:
            for key, value in row.items():
                lines.extend(textwrap.wrap(f"{key}: {value}", width=100) or [""])
            lines.append("")
        if not rows: lines.append("No records")
        pages = [lines[index:index + 52] for index in range(0, len(lines), 52)]
        kids = " ".join(f"{4 + index * 2} 0 R" for index in range(len(pages)))
        objects = [b"<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(), b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
        for index, page in enumerate(pages):
            content_lines = ["BT", "/F1 9 Tf", "36 760 Td"]
            for line_number, line in enumerate(page):
                safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
                if line_number: content_lines.append("0 -13 Td")
                content_lines.append(f"({safe}) Tj")
            content = ("\n".join(content_lines) + "\nET").encode("latin-1", "replace")
            objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {5 + index * 2} 0 R >>".encode())
            objects.append(b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream")
        output = io.BytesIO(); output.write(b"%PDF-1.4\n"); offsets = [0]
        for number, object_data in enumerate(objects, 1): offsets.append(output.tell()); output.write(f"{number} 0 obj\n".encode() + object_data + b"\nendobj\n")
        xref = output.tell(); output.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()); output.write(b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])); output.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()); return output.getvalue()
