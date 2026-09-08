from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.auth import require_admin, require_participant
from app.db.firestore import get_firestore_client
from app.schemas.payments import *
from app.services.payments import (
    PaymentConflict,
    PaymentError,
    PaymentNotFound,
    PaymentService,
    ProviderNotConfigured,
    UnconfiguredPaymentProvider,
)

router=APIRouter(tags=["payments"])
def service(request:Request):
    item=getattr(request.app.state,"payment_service",None)
    if item is None:
        client = get_firestore_client(request.app.state.database._settings)
        try:item=PaymentService(client,request.app.state.database._settings)
        except ProviderNotConfigured:item=PaymentService(client,request.app.state.database._settings,provider=UnconfiguredPaymentProvider())
        request.app.state.payment_service=item
    return item
def err(e):
    if isinstance(e,ProviderNotConfigured):return HTTPException(503,"Payment provider is unavailable")
    if isinstance(e,PaymentConflict):return HTTPException(409,str(e))
    if isinstance(e,PaymentNotFound):return HTTPException(404,"Resource not found")
    return HTTPException(422,str(e))
@router.post("/api/v1/me/registrations/{registration_id}/payment-order",response_model=PaymentOrderResponse)
def create_order(registration_id:str,user:Annotated[object,Depends(require_participant)],svc:Annotated[PaymentService,Depends(service)]):
    try:return svc.create_order(user.user.id,registration_id)
    except (PaymentError,PaymentNotFound) as e:raise err(e) from None
@router.post("/api/v1/me/registrations/{registration_id}/payment/verify",response_model=PaymentSummaryResponse)
def verify(registration_id:str,payload:PaymentVerifyInput,user:Annotated[object,Depends(require_participant)],svc:Annotated[PaymentService,Depends(service)]):
    try:return svc.verify(user.user.id,registration_id,payload.payment_id,payload.signature)
    except (PaymentError,PaymentNotFound) as e:raise err(e) from None
@router.post("/api/v1/payments/webhook")
async def webhook(request:Request,svc:Annotated[PaymentService,Depends(service)]):
    try:return {"processed":svc.webhook(await request.body(),request.headers.get("x-razorpay-signature",request.headers.get("x-payment-signature", "")))}
    except (PaymentError,PaymentNotFound) as e:raise err(e) from None
@router.get("/api/v1/admin/payments",response_model=list[PaymentSummaryResponse])
def admin_payments(_:Annotated[object,Depends(require_admin)],svc:Annotated[PaymentService,Depends(service)]):return list(svc.obligations.bounded_list(limit=100).items)
@router.post("/api/v1/admin/registrations/{registration_id}/payment",response_model=PaymentSummaryResponse)
def on_spot(registration_id:str,payload:OnSpotPaymentInput,user:Annotated[object,Depends(require_admin)],svc:Annotated[PaymentService,Depends(service)]):
    try:return svc.on_spot(registration_id,payload.amount_paise,actor_user_id=user.user.id)
    except (PaymentError,PaymentNotFound) as e:raise err(e) from None
