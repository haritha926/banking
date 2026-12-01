from django.urls import path

from .views import CustomerPaymentListCreateView

urlpatterns = [
    path('', CustomerPaymentListCreateView.as_view(), name='customer-payments'),
]
