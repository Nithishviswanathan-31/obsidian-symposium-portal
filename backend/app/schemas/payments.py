from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.registration import PaymentOrderStatus, PaymentStatus


class PaymentOrderResponse(BaseModel):
    id:str; obligation_id:str; provider:str; provider_order_id:str; payment_session_id:str|None=None; amount_paise:int; currency:str; status:PaymentOrderStatus; created_at:datetime; updated_at:datetime
class PaymentVerifyInput(BaseModel): payment_id:str|None=None; signature:str|None=None
class PaymentSummaryResponse(BaseModel): id:str; amount_paise:int; amount_paid_paise:int; status:PaymentStatus; currency:str
class PaymentAvailabilityResponse(BaseModel): payments_enabled: bool
class OnSpotPaymentInput(BaseModel): amount_paise:int


class PaymentSettingsInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    upi_id: str = Field(default="7904243181-2@ybl", pattern=r"^[A-Za-z0-9._-]+@[A-Za-z0-9.-]+$", max_length=120)
    payee_name: str = Field(default="Nithish Viswanathan", min_length=1, max_length=120)
    payment_mobile: str = Field(default="7904243181", pattern=r"^[0-9]{10}$")
    instructions: str = Field(default="Pay the exact amount due, then submit a UTR or payment screenshot for Admin verification.", max_length=2000)
    qr_image: str = Field(default="/payment/phonepe-qr.png", max_length=1000000)

    @model_validator(mode="after")
    def safe_qr(self):
        if self.qr_image != "/payment/phonepe-qr.png":
            from app.services.manual_payments import decode_image
            decode_image(self.qr_image)
        return self


class ManualPaymentInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    utr: str | None = Field(default=None, max_length=120, pattern=r"^[A-Za-z0-9 /_-]*$")
    screenshot: str | None = Field(default=None, max_length=1000000)

    @model_validator(mode="after")
    def proof_required(self):
        if not self.utr and not self.screenshot:
            raise ValueError("Provide a UTR / Transaction ID OR a payment screenshot.")
        return self


class ManualReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: str = Field(pattern="^(APPROVE|REJECT)$")
    reason: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def rejection_reason_required(self):
        if self.action == "REJECT" and not self.reason:
            raise ValueError("A rejection reason is required")
        return self
