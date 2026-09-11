import base64
import io

import pytest
from PIL import Image
from pydantic import ValidationError

from app.schemas.payments import (
    ManualPaymentInput,
    ManualReviewInput,
    PaymentSettingsInput,
)
from app.services.manual_payments import decode_image
from app.services.payments import PaymentError


def test_manual_input_rules_and_server_owned_fields():
    for data in ({}, {"utr": "   "}, {"utr": "ok", "amount_paise": 1}, {"utr": "ok", "status": "PAID"}, {"utr": "ok", "participant_user_id": "other"}):
        with pytest.raises(ValidationError): ManualPaymentInput.model_validate(data)
    for data in ({"utr": "123"}, {"screenshot": "image"}, {"utr": "123", "screenshot": "image"}):
        assert ManualPaymentInput.model_validate(data)
    with pytest.raises(ValidationError): ManualReviewInput(action="REJECT", reason="  ")
    with pytest.raises(ValidationError): ManualReviewInput(action="PAID")


@pytest.mark.parametrize("value", ["data:image/svg+xml;base64,PHN2Zz4=", "data:image/png;base64,AAAA", "data:image/jpeg;base64,!!!!", "../../secret", "data:image/png;base64," + "A" * 1000000], ids=["svg", "invalid-png", "invalid-base64", "path", "oversize"])
def test_invalid_or_oversize_proof(value):
    with pytest.raises(PaymentError): decode_image(value)


def test_image_mime_validation_and_exact_bytes():
    stream = io.BytesIO()
    Image.new("RGB", (8, 8)).save(stream, format="PNG")
    raw = stream.getvalue()
    encoded = base64.b64encode(raw).decode()
    assert decode_image("data:image/png;base64," + encoded) == (raw, "image/png")
    with pytest.raises(PaymentError): decode_image("data:image/jpeg;base64," + encoded)
    with pytest.raises(ValidationError): PaymentSettingsInput(qr_image="https://untrusted.example/qr.svg")
    assert PaymentSettingsInput(qr_image="data:image/png;base64," + encoded).qr_image.endswith(encoded)
