from app.services.admin import AdminService


def test_report_formats_are_supported():
    assert callable(AdminService.csv_bytes) and callable(AdminService.xlsx_bytes) and callable(AdminService.pdf_bytes)
