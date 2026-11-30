from apps.payments.access import FullAccessRequiredMixin
from django.http import JsonResponse
from django.views.generic import TemplateView

from apps.frontend.utils import TenantMixin
from apps.reporting.models import (
    DailyCashFlow,
    MonthlySummary,
    ServiceMarginSummary,
    TaxSetAsideTracker,
    WeeklyCashFlow,
)


def money(value):
    return str(value)


class ReportJsonMixin:
    def render_to_response(self, context, **response_kwargs):
        if self.request.GET.get('format') == 'json':
            return JsonResponse(self.json_data(context))
        return super().render_to_response(context, **response_kwargs)


class ReportsDashboardView(FullAccessRequiredMixin, TenantMixin, ReportJsonMixin, TemplateView):
    template_name = 'authenticated/reports/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.user.profile.tenant
        summaries = MonthlySummary.objects.filter(tenant=tenant).order_by('-year_month')[:12]
        context['summaries'] = summaries
        context['trackers'] = TaxSetAsideTracker.objects.filter(tenant=tenant).order_by(
            '-year_month'
        )[:12]
        context['latest'] = summaries.first()
        return context

    def json_data(self, context):
        return {
            'summaries': [
                {
                    'year_month': item.year_month,
                    'gross_income': money(item.gross_income),
                    'total_expenses': money(item.total_expenses),
                    'net_profit': money(item.net_profit),
                }
                for item in context['summaries']
            ]
        }


class ProfitLossView(FullAccessRequiredMixin, TenantMixin, ReportJsonMixin, TemplateView):
    template_name = 'authenticated/reports/profit_loss.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.user.profile.tenant
        context['months'] = list(
            MonthlySummary.objects.filter(tenant=tenant).order_by('-year_month')[:12]
        )
        return context

    def json_data(self, context):
        return {
            'months': [
                {
                    'year_month': item.year_month,
                    'income': money(item.gross_income),
                    'expenses': money(item.total_expenses),
                    'profit': money(item.net_profit),
                    'tax_estimate': money(item.tax_estimate),
                }
                for item in context['months']
            ]
        }


class MarginsView(FullAccessRequiredMixin, TenantMixin, ReportJsonMixin, TemplateView):
    template_name = 'authenticated/reports/margins.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.user.profile.tenant
        latest = MonthlySummary.objects.filter(tenant=tenant).order_by('-year_month').first()
        context['year_month'] = latest.year_month if latest else None
        rows = ServiceMarginSummary.objects.filter(tenant=tenant)
        if latest:
            rows = rows.filter(year_month=latest.year_month)
        context['margins'] = list(rows)
        return context

    def json_data(self, context):
        return {
            'year_month': context['year_month'],
            'margins': [
                {
                    'service_name': item.service_name,
                    'gross_revenue': money(item.gross_revenue),
                    'cost_of_goods': money(item.cost_of_goods),
                    'margin_percentage': item.margin_percentage,
                }
                for item in context['margins']
            ],
        }


class TaxPlanningView(FullAccessRequiredMixin, TenantMixin, ReportJsonMixin, TemplateView):
    template_name = 'authenticated/reports/tax_planning.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.user.profile.tenant
        trackers = list(TaxSetAsideTracker.objects.filter(tenant=tenant).order_by('-year_month'))
        context['trackers'] = trackers
        context['total_set_aside'] = sum((item.tax_set_aside for item in trackers), 0)
        context['settled'] = sum(
            (item.tax_set_aside for item in trackers if item.is_settled), 0
        )
        return context

    def json_data(self, context):
        return {
            'total_set_aside': money(context['total_set_aside']),
            'settled': money(context['settled']),
            'trackers': [
                {
                    'year_month': item.year_month,
                    'net_profit': money(item.net_profit),
                    'tax_rate': money(item.tax_rate),
                    'tax_set_aside': money(item.tax_set_aside),
                    'is_settled': item.is_settled,
                }
                for item in context['trackers']
            ],
        }


class CashFlowView(FullAccessRequiredMixin, TenantMixin, ReportJsonMixin, TemplateView):
    template_name = 'authenticated/reports/cash_flow.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.user.profile.tenant
        context['daily'] = list(DailyCashFlow.objects.filter(tenant=tenant).order_by('-date')[:30])
        context['weekly'] = list(
            WeeklyCashFlow.objects.filter(tenant=tenant).order_by('-week_start')[:12]
        )
        return context

    def json_data(self, context):
        return {
            'daily': [
                {
                    'date': str(item.date),
                    'income': money(item.gross_income),
                    'expenses': money(item.total_expenses),
                    'net': money(item.net_cash_flow),
                }
                for item in context['daily']
            ],
            'weekly': [
                {
                    'week_start': str(item.week_start),
                    'income': money(item.gross_income),
                    'expenses': money(item.total_expenses),
                    'net': money(item.net_cash_flow),
                }
                for item in context['weekly']
            ],
        }


class PerformanceView(FullAccessRequiredMixin, TenantMixin, ReportJsonMixin, TemplateView):
    template_name = 'authenticated/reports/performance.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.user.profile.tenant
        summaries = list(
            MonthlySummary.objects.filter(tenant=tenant).order_by('-year_month')[:12]
        )
        context['summaries'] = summaries
        context['best_month'] = max(summaries, key=lambda item: item.net_profit, default=None)
        context['average_profit'] = (
            sum((item.net_profit for item in summaries), 0) / len(summaries)
            if summaries else 0
        )
        context['growth'] = self.growth(summaries)
        return context

    def growth(self, summaries):
        if len(summaries) < 2 or not summaries[1].net_profit:
            return 0.0
        previous = summaries[1].net_profit
        return float((summaries[0].net_profit - previous) / previous * 100)

    def json_data(self, context):
        best = context['best_month']
        return {
            'average_profit': money(context['average_profit']),
            'growth_percentage': round(context['growth'], 2),
            'best_month': best.year_month if best else None,
        }
