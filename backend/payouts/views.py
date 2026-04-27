import uuid

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from merchants.models import Merchant
from payouts.models import IdempotencyRecord, Payout
from payouts.serializers import PayoutCreateSerializer, PayoutSerializer


class PayoutView(APIView):
    def get(self, request):
        merchant_id = request.query_params.get("merchant_id")
        if not merchant_id:
            return Response(
                {"detail": "merchant_id query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        merchant = get_object_or_404(Merchant, id=merchant_id)
        payouts = Payout.objects.filter(merchant=merchant).select_related(
            "bank_account",
            "idempotency_record",
        )
        data = PayoutSerializer(payouts, many=True).data
        return Response(data, status=status.HTTP_200_OK)

    def post(self, request):
        try:
            merchant = self._get_request_merchant(request)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        key_header = request.headers.get("Idempotency-Key")
        if not key_header:
            return Response(
                {"detail": "Idempotency-Key header is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            parsed_key = uuid.UUID(key_header)
        except ValueError:
            return Response(
                {"detail": "Idempotency-Key must be a valid UUID."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        idempotency_record, replay_response = self._get_or_create_idempotency_record(
            merchant=merchant, key=parsed_key
        )
        if replay_response is not None:
            return replay_response

        serializer = PayoutCreateSerializer(data=request.data, context={"merchant": merchant})
        serializer.is_valid(raise_exception=True)
        amount_paise = serializer.validated_data["amount_paise"]
        bank_account = serializer.validated_data["bank_account"]

        with transaction.atomic():
            locked_merchant = Merchant.objects.select_for_update().get(id=merchant.id)
            balance = locked_merchant.get_balance()
            if balance["available_paise"] < amount_paise:
                idempotency_record.delete()
                return Response(
                    {"detail": "Insufficient balance."},
                    status=status.HTTP_402_PAYMENT_REQUIRED,
                )

            payout = Payout.objects.create(
                merchant=locked_merchant,
                bank_account=bank_account,
                amount_paise=amount_paise,
                status=Payout.STATUS_PENDING,
                idempotency_record=idempotency_record,
            )

            response_data = PayoutSerializer(payout).data
            idempotency_record.response_body = response_data
            idempotency_record.response_status_code = status.HTTP_201_CREATED
            idempotency_record.save(
                update_fields=["response_body", "response_status_code"]
            )

        return Response(response_data, status=status.HTTP_201_CREATED)

    def _get_request_merchant(self, request):
        merchant_id = request.headers.get("X-Merchant-ID")
        if not merchant_id:
            raise ValueError("X-Merchant-ID header is required.")
        if not str(merchant_id).isdigit():
            raise ValueError("X-Merchant-ID must be a valid integer.")
        merchant = get_object_or_404(Merchant, id=merchant_id)
        return merchant

    def _get_or_create_idempotency_record(self, merchant, key):
        try:
            with transaction.atomic():
                record = IdempotencyRecord.objects.create(
                    merchant=merchant,
                    key=key,
                    response_body=None,
                    response_status_code=None,
                    expires_at=IdempotencyRecord.make_expires_at(),
                )
            return record, None
        except IntegrityError:
            if transaction.get_connection().in_atomic_block:
                transaction.set_rollback(False)
            existing = IdempotencyRecord.objects.get(merchant=merchant, key=key)
            if existing.is_expired():
                existing.delete()
                with transaction.atomic():
                    record = IdempotencyRecord.objects.create(
                        merchant=merchant,
                        key=key,
                        response_body=None,
                        response_status_code=None,
                        expires_at=IdempotencyRecord.make_expires_at(),
                    )
                return record, None

            if existing.response_body is None:
                return existing, Response(
                    {"status": "processing"},
                    status=status.HTTP_409_CONFLICT,
                )

            return existing, Response(
                existing.response_body,
                status=existing.response_status_code or status.HTTP_200_OK,
            )
