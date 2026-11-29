from django.urls import path
from apps.frontend.views import DashboardView, TransactionListView, TransactionCreateView

app_name = 'frontend'

urlpatterns = [
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('transactions/', TransactionListView.as_view(), name='transaction_list'),
    path('transactions/create/', TransactionCreateView.as_view(), name='transaction_create'),
]
