from itertools import chain

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from ledger.models import Payment
from ledger.serializers import PaymentSerializer, PayoutLedgerSerializer
from merchants.models import Merchant
from payouts.models import Payout


class TransactionListView(APIView):
    def get(self, request):
        merchant_id = request.query_params.get("merchant_id")
        if not merchant_id:
            return Response(
                {"detail": "merchant_id query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        merchant = get_object_or_404(Merchant, id=merchant_id)
        credits = PaymentSerializer(
            Payment.objects.filter(merchant=merchant).order_by("-created_at", "-id"),
            many=True,
        ).data
        debits = PayoutLedgerSerializer(
            Payout.objects.filter(
                merchant=merchant,
                status=Payout.STATUS_COMPLETED,
            ).order_by("-created_at", "-id"),
            many=True,
        ).data
        merged = sorted(
            chain(credits, debits),
            key=lambda row: row["created_at"],
            reverse=True,
        )
        return Response(merged, status=status.HTTP_200_OK)
