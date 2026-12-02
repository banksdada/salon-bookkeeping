from django.urls import path
from apps.assistant.views import AssistantView
from apps.frontend.views import DataExportView, ReceiptView
from apps.frontend.business_views import BusinessProfileView
from apps.frontend.calendar_views import (CalendarRecordView, CalendarSettingsView, CalendarStaffConnectView,
                                          CalendarSyncView, CalendarView)
from apps.frontend.invoice_views import InvoiceCreateView, InvoiceDeleteView, InvoiceListView, InvoicePayView, InvoicePrintView
from apps.frontend.bill_views import BillCreateView, BillDeleteView, BillListView, BillPayView
from apps.frontend.staff_views import (
    StaffCreateView, StaffDeleteView, StaffListView, StaffPaydayView, StaffUpdateView,
)
from apps.frontend.service_views import (
    ServiceCreateView, ServiceDeleteView, ServiceDuplicateView, ServiceGroupView, ServiceListView,
    ServiceMoveView, ServiceQuickCreateView, ServiceToggleView, ServiceUpdateView,
)
from apps.frontend.views import (
    DashboardView,
    HelpSearchMissView,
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
    path('expenses/<int:pk>/receipt/', ReceiptView.as_view(), name='receipt'),
    path('settings/', SettingsView.as_view(), name='settings'),
    path('help/', HelpView.as_view(), name='help'),
    path('help/search-miss/', HelpSearchMissView.as_view(), name='help-search-miss'),
    path('assistant/', AssistantView.as_view(), name='assistant'),
    path('settings/services/', ServiceListView.as_view(), name='service_list'),
    path('settings/services/new/', ServiceCreateView.as_view(), name='service_create'),
    path('settings/services/<int:pk>/edit/', ServiceUpdateView.as_view(), name='service_edit'),
    path('settings/services/<int:pk>/toggle/', ServiceToggleView.as_view(), name='service_toggle'),
    path('settings/services/<int:pk>/duplicate/', ServiceDuplicateView.as_view(), name='service_duplicate'),
    path('settings/services/<int:pk>/move/<str:direction>/', ServiceMoveView.as_view(), name='service_move'),
    path('settings/services/<int:pk>/delete/', ServiceDeleteView.as_view(), name='service_delete'),
    path('settings/services/groups/', ServiceGroupView.as_view(), name='service_group_create'),
    path('settings/services/groups/<int:pk>/', ServiceGroupView.as_view(), name='service_group_update'),
    path('services/quick-create/', ServiceQuickCreateView.as_view(), name='service_quick_create'),
    path('staff/', StaffListView.as_view(), name='staff_list'),
    path('bills/', BillListView.as_view(), name='bill_list'),
    path('calendar/', CalendarView.as_view(), name='calendar_view'),
    path('calendar/team/', CalendarSettingsView.as_view(), name='calendar_settings'),
    path('calendar/team/<int:pk>/connect/', CalendarStaffConnectView.as_view(), name='calendar_staff_connect'),
    path('calendar/sync/<int:pk>/', CalendarSyncView.as_view(), name='calendar_sync'),
    path('calendar/appointments/<int:pk>/record/', CalendarRecordView.as_view(), name='calendar_record'),
    path('business/', BusinessProfileView.as_view(), name='business_profile'),
    path('invoices/', InvoiceListView.as_view(), name='invoice_list'),
    path('invoices/new/', InvoiceCreateView.as_view(), name='invoice_create'),
    path('invoices/<int:pk>/', InvoicePrintView.as_view(), name='invoice_print'),
    path('invoices/<int:pk>/pay/', InvoicePayView.as_view(), name='invoice_pay'),
    path('invoices/<int:pk>/delete/', InvoiceDeleteView.as_view(), name='invoice_delete'),
    path('bills/new/', BillCreateView.as_view(), name='bill_create'),
    path('bills/<int:pk>/pay/', BillPayView.as_view(), name='bill_pay'),
    path('bills/<int:pk>/delete/', BillDeleteView.as_view(), name='bill_delete'),
    path('settings/data-export/', DataExportView.as_view(), name='data_export'),
    path('staff/new/', StaffCreateView.as_view(), name='staff_create'),
    path('staff/<int:pk>/edit/', StaffUpdateView.as_view(), name='staff_edit'),
    path('staff/<int:pk>/delete/', StaffDeleteView.as_view(), name='staff_delete'),
    path('staff/payday/', StaffPaydayView.as_view(), name='staff_payday'),
    path('terms/', TermsView.as_view(), name='terms'),
    path('account/delete/', AccountDeleteView.as_view(), name='account_delete'),
    path('account/closed/', AccountClosedView.as_view(), name='account_closed'),
    path('privacy/', PrivacyView.as_view(), name='privacy'),
    path('account/update/', AccountUpdateView.as_view(), name='account_update'),
]
