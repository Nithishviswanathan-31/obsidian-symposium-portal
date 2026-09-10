from datetime import datetime

from pydantic import BaseModel

from app.models.registration import PaymentOrderStatus, PaymentStatus


class PaymentOrderResponse(BaseModel):
    id:str; obligation_id:str; provider:str; provider_order_id:str; payment_session_id:str|None=None; amount_paise:int; currency:str; status:PaymentOrderStatus; created_at:datetime; updated_at:datetime
class PaymentVerifyInput(BaseModel): payment_id:str|None=None; signature:str|None=None
class PaymentSummaryResponse(BaseModel): id:str; amount_paise:int; amount_paid_paise:int; status:PaymentStatus; currency:str
class PaymentAvailabilityResponse(BaseModel): payments_enabled: bool
class OnSpotPaymentInput(BaseModel): amount_paise:int
