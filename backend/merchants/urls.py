from django.urls import path

from merchants.views import MerchantBalanceView, MerchantBankAccountView, MerchantListView

urlpatterns = [
    path("", MerchantListView.as_view(), name="merchant-list"),
    path("<int:merchant_id>/balance/", MerchantBalanceView.as_view(), name="merchant-balance"),
    path(
        "<int:merchant_id>/bank-accounts/",
        MerchantBankAccountView.as_view(),
        name="merchant-bank-accounts",
    ),
]
