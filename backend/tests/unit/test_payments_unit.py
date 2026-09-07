import hashlib
import hmac

from app.services.payments import CHARGE_PAISE, TestPaymentProvider


def test_authoritative_charge():
    assert CHARGE_PAISE == 20000 and CHARGE_PAISE * 2 == 40000 and CHARGE_PAISE * 5 == 100000


def test_test_provider_signature_and_amount():
    provider = TestPaymentProvider("secret")
    order = provider.create_order(order_id="o1", amount_paise=20000, currency="INR")
    payment = "p1"
    signature = hmac.new(b"secret", f"{order.order_id}|{payment}".encode(), hashlib.sha256).hexdigest()
    result = provider.verify_payment(order_id=order.order_id, payment_id=payment, signature=signature)
    assert result.settled and result.amount_paise == 20000 and result.currency == "INR"
