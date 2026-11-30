from django.urls import path

from apps.reporting.views import (
    ServicesReportCsvView, ServicesReportView,
    StaffCostCsvView, StaffCostReportView,
    TaxEntryDeleteView, TaxEntryEditView, TaxPotAddView,
    CashFlowView,
    MarginsView,
    PerformanceView,
    ProfitLossView,
    ReportsDashboardView,
    TaxPlanningView,
)

app_name = 'reporting'

urlpatterns = [
    path('reports/', ReportsDashboardView.as_view(), name='dashboard'),
    path('reports/profit-loss/', ProfitLossView.as_view(), name='profit_loss'),
    path('reports/margins/', MarginsView.as_view(), name='margins'),
    path('reports/tax-planning/', TaxPlanningView.as_view(), name='tax_planning'),
    path('reports/services/', ServicesReportView.as_view(), name='services_report'),
    path('reports/services/csv/', ServicesReportCsvView.as_view(), name='services_report_csv'),
    path('reports/staff-costs/', StaffCostReportView.as_view(), name='staff_costs'),
    path('reports/staff-costs/csv/', StaffCostCsvView.as_view(), name='staff_costs_csv'),
    path('reports/tax-planning/pot/add/', TaxPotAddView.as_view(), name='tax_pot_add'),
    path('reports/tax-planning/entries/<int:pk>/edit/', TaxEntryEditView.as_view(), name='tax_entry_edit'),
    path('reports/tax-planning/entries/<int:pk>/delete/', TaxEntryDeleteView.as_view(), name='tax_entry_delete'),
    path('reports/cash-flow/', CashFlowView.as_view(), name='cash_flow'),
    path('reports/performance/', PerformanceView.as_view(), name='performance'),
]
