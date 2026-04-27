from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from merchants.models import BankAccount, Merchant
from merchants.serializers import BalanceSerializer, BankAccountSerializer, MerchantSerializer


class MerchantListView(APIView):
    def get(self, _request):
        data = MerchantSerializer(Merchant.objects.all(), many=True).data
        return Response(data, status=status.HTTP_200_OK)


class MerchantBalanceView(APIView):
    def get(self, _request, merchant_id):
        merchant = get_object_or_404(Merchant, id=merchant_id)
        data = BalanceSerializer(merchant.get_balance()).data
        return Response(data, status=status.HTTP_200_OK)


class MerchantBankAccountView(APIView):
    def get(self, _request, merchant_id):
        merchant = get_object_or_404(Merchant, id=merchant_id)
        accounts = BankAccount.objects.filter(merchant=merchant, is_active=True)
        data = BankAccountSerializer(accounts, many=True).data
        return Response(data, status=status.HTTP_200_OK)
