"""Bounded Admin operations and deterministic report exports."""
import csv
import html
import io
import zipfile
from datetime import UTC, datetime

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
 def __init__(self,client):
  self.client=client
  self.models={"participants":(Collection.PARTICIPANTS,ParticipantDocument),"registrations":(Collection.REGISTRATIONS,RegistrationDocument),"teams":(Collection.TEAMS,TeamDocument),"payments":(Collection.PAYMENT_OBLIGATIONS,PaymentObligationDocument),"attendance":(Collection.ATTENDANCE,AttendanceDocument),"judges":(Collection.JUDGES,JudgeProfileDocument),"results":(Collection.EVENT_RESULTS,ResultDocument),"certificates":(Collection.CERTIFICATES,CertificateDocument)}
 def bounded(self,name,limit=100):
  collection,model=self.models[name];return FirestoreRepository(self.client,collection,model).bounded_list(limit=min(limit,100)).items
 def dashboard(self):
  vals={k:len(self.bounded(k)) for k in self.models};payments=self.bounded("payments");attendance=self.bounded("attendance");vals.update(total_amount_collected=sum(x.amount_paid_paise for x in payments),total_amount_pending=sum(max(0,x.amount_paise-x.amount_paid_paise) for x in payments),checked_in=sum(x.checked_in for x in attendance),checked_out=sum(x.checked_out for x in attendance),published_results=sum(x.status.value=="PUBLISHED" for x in self.bounded("results")),unread_notifications=0);return vals
 def rows(self,kind):
  docs=self.bounded(kind)
  return [self.row(kind,d) for d in docs]
 def row(self,kind,d):
  if kind=="participants":return self.participant_row(d)
  if kind=="registrations":return {"registration_number":d.registration_number,"participant_id":d.participant_user_id,"status":d.status.value,"source":d.source,"payment_obligation_id":d.payment_obligation_id,"created_at":d.created_at.isoformat()}
  if kind=="payments":return {"id":d.id,"registration_id":d.registration_id,"participant_id":d.participant_user_id,"amount_paise":d.amount_paise,"amount_paid_paise":d.amount_paid_paise,"status":d.status.value,"currency":d.currency}
  if kind=="attendance":return {"id":d.id,"participant_id":d.participant_id,"event_id":d.event_id,"checked_in":d.checked_in,"checked_out":d.checked_out,"checked_in_at":d.checked_in_at.isoformat() if d.checked_in_at else "","checked_out_at":d.checked_out_at.isoformat() if d.checked_out_at else ""}
  if kind=="results":return {"id":d.id,"event_id":d.event_id,"participant_id":d.participant_id,"team_id":d.team_id or "","score":d.score,"rank":d.rank,"status":d.status.value}
  if kind=="certificates":return {"id":d.id,"certificate_identifier":d.certificate_identifier,"participant_id":d.participant_id,"event_id":d.event_id,"certificate_type":d.certificate_type,"rank":d.rank or "","published":d.is_published}
  return {k:v.value if hasattr(v,"value") else str(v) for k,v in d.model_dump().items() if k not in {"password_hash"}}
 def participant_row(self,d):
  user_snapshot=self.client.collection(Collection.USERS.value).document(d.user_id).get()
  user=user_snapshot.to_dict() or {}
  registrations=[]; events=[]; teams=[]; registration_numbers=[]; registration_statuses=[]; payment_statuses=[]; amount_paid=0; amount_due=0; registration_dates=[]
  for snapshot in self.client.collection(Collection.REGISTRATIONS.value).where("participant_user_id","==",d.user_id).limit(100).stream():
   registration=snapshot.to_dict() or {}; registrations.append(registration); registration_numbers.append(registration.get("registration_number","")); registration_statuses.append(registration.get("status","")); registration_dates.append(str(registration.get("created_at", "")))
   payment=self.client.collection(Collection.PAYMENT_OBLIGATIONS.value).document(registration.get("payment_obligation_id", "")).get().to_dict() or {}
   payment_statuses.append(payment.get("status","")); amount_paid+=int(payment.get("amount_paid_paise",0)); amount_due+=max(0,int(payment.get("amount_paise",0))-int(payment.get("amount_paid_paise",0)))
   for participation_snapshot in self.client.collection(Collection.EVENT_PARTICIPATIONS.value).where("registration_id","==",snapshot.id).limit(25).stream():
    participation=participation_snapshot.to_dict() or {}; event=self.client.collection(Collection.EVENTS.value).document(participation.get("event_id", "")).get().to_dict() or {}; event_name=event.get("name") or participation.get("event_id",""); events.append(event_name)
    if participation.get("team_id"):
     team=self.client.collection(Collection.TEAMS.value).document(participation["team_id"]).get().to_dict() or {}; teams.append(team.get("name") or participation["team_id"])
  return {"full_name":user.get("full_name", ""),"student_id":d.student_id or "","college":d.college or "","department":d.department or "","course":d.course or "","year_of_study":d.year_of_study or "","semester":d.semester or "","mobile":d.contact_phone or "","whatsapp":d.whatsapp_number or "","email":user.get("email", ""),"registration_numbers":"; ".join(registration_numbers),"registered_events":"; ".join(dict.fromkeys(events)),"teams":"; ".join(dict.fromkeys(teams)),"registration_status":"; ".join(dict.fromkeys(registration_statuses)),"payment_status":"; ".join(dict.fromkeys(payment_statuses)),"amount_paid_paise":amount_paid,"amount_due_paise":amount_due,"registration_source":"ON_SPOT" if any("ON_SPOT" in str(x) for x in registrations) else "ONLINE","registration_date":"; ".join(registration_dates)}
 def csv_bytes(self,kind):
  rows=self.rows(kind);fields=list(rows[0]) if rows else ["message"];out=io.StringIO(newline="");w=csv.DictWriter(out,fieldnames=fields);w.writeheader();w.writerows(rows or [{"message":"No records"}]);return out.getvalue().encode("utf-8-sig")
 def xlsx_bytes(self,kind):
  rows=self.rows(kind);fields=list(rows[0]) if rows else ["message"];sheet=io.StringIO();sheet.write('<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>')
  for row in [fields]+[[str(r.get(f,"")) for f in fields] for r in rows]:sheet.write('<row>'+''.join(f'<c t="inlineStr"><is><t>{html.escape(v)}</t></is></c>' for v in row)+'</row>')
  sheet.write('</sheetData></worksheet>');buf=io.BytesIO();z=zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED);z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>');z.writestr("xl/worksheets/sheet1.xml",sheet.getvalue());z.close();return buf.getvalue()
 def pdf_bytes(self,kind):return (f"%PDF-1.4\n% OBSIDIAN REPORT {kind.upper()}\nGenerated {datetime.now(UTC).isoformat()}\n%%EOF\n").encode()
