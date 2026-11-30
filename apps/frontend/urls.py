from django.urls import path
from apps.assistant.views import AssistantView
from apps.frontend.views import (
    DashboardView,
    HelpView,
    TermsView,
    AccountDeleteView,
    AccountClosedView,
    PrivacyView,
    TransactionListView,
    TransactionCreateView,
    ExpenseListView,
    ExpenseCreateView,
    SettingsView,
    AccountUpdateView,
)

app_name = 'frontend'

urlpatterns = [
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('transactions/', TransactionListView.as_view(), name='transaction_list'),
    path('transactions/create/', TransactionCreateView.as_view(), name='transaction_create'),
    path('expenses/', ExpenseListView.as_view(), name='expense_list'),
    path('expenses/create/', ExpenseCreateView.as_view(), name='expense_create'),
    path('settings/', SettingsView.as_view(), name='settings'),
    path('help/', HelpView.as_view(), name='help'),
    path('assistant/', AssistantView.as_view(), name='assistant'),
    path('terms/', TermsView.as_view(), name='terms'),
    path('account/delete/', AccountDeleteView.as_view(), name='account_delete'),
    path('account/closed/', AccountClosedView.as_view(), name='account_closed'),
    path('privacy/', PrivacyView.as_view(), name='privacy'),
    path('account/update/', AccountUpdateView.as_view(), name='account_update'),
]
