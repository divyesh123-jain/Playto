from django.urls import path

from payouts.views import PayoutView

urlpatterns = [
    path("", PayoutView.as_view(), name="payouts"),
]
