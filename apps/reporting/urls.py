from django.urls import path

from apps.reporting.views import (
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
    path('reports/cash-flow/', CashFlowView.as_view(), name='cash_flow'),
    path('reports/performance/', PerformanceView.as_view(), name='performance'),
]
