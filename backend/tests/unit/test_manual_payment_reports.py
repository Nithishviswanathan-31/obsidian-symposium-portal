import io
import zipfile
from xml.etree import ElementTree

from app.services.admin import AdminService


def test_payment_exports_retain_verification_fields_and_all_pdf_pages():
    service = AdminService(None)
    row = {"participant_name": "Vijay Kumar", "college": "Test College", "event_name": "Byte & Knight; CipherTalk", "team_name": "Cyber Warriors", "registration_number": "OBS-TEST-001", "payment_method": "MANUAL_UPI", "amount_paise": 40000, "utr": "REFERENCE123", "verification_status": "PAID", "submitted_at": "2026-09-11", "verified_at": "2026-09-12", "verified_by": "Finance Reviewer"}
    service.rows = lambda kind: [row] * 10
    csv = service.csv_bytes("payments").decode("utf-8-sig")
    for value in row.values(): assert str(value) in csv
    with zipfile.ZipFile(io.BytesIO(service.xlsx_bytes("payments"))) as archive:
        assert "xl/workbook.xml" in archive.namelist() and "_rels/.rels" in archive.namelist()
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        values = list(sheet.itertext())
        for value in row.values(): assert str(value) in values
    pdf = service.pdf_bytes("payments")
    assert pdf.startswith(b"%PDF-")
    assert pdf.count(b"Finance Reviewer") == 10
    assert b"Payment Method: MANUAL_UPI" in pdf and b"REFERENCE123" in pdf
    assert pdf.count(b"/Type /Page ") >= 3
