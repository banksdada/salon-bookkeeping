from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from apps.payments.access import FullAccessRequiredMixin, WriteRequiresAccessMixin
from apps.reporting.tax import (
    TAX_TYPES, tax_entries, tax_months, tax_totals, tax_year_choices, tax_year_for,
    tax_year_summaries,
)
from apps.reporting.tax_forms import TaxPotForm
from apps.salon.models import Transaction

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
        from apps.reporting.drawings import drawings_by_month
        drawings = drawings_by_month(tenant)
        context['month_rows'] = [(item, drawings.get(item.year_month, 0)) for item in context['months']]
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
        today = timezone.now().date()
        valid = [value for value, _ in tax_year_choices(today)]
        requested = self.request.GET.get('tax_year', '')
        tax_year = requested if requested in valid else tax_year_for(today)
        summary = tax_totals(tenant, tax_year)
        context['tax_year'] = tax_year
        context['tax_year_choices'] = tax_year_choices(today)
        context['summary'] = summary
        context['progress'] = (
            min(100, int(summary['set_aside'] * 100 / summary['suggested']))
            if summary['suggested'] else 0
        )
        context['entries'] = list(tax_entries(tenant, tax_year))
        context['months'] = tax_months(tenant, tax_year)
        context['tax_years'] = tax_year_summaries(tenant)
        context['pot_form'] = TaxPotForm(initial={'date': today, 'kind': 'SET_ASIDE'})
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


def _tax_redirect(tax_year=None):
    url = reverse('reporting:tax_planning')
    return redirect(f'{url}?tax_year={tax_year}' if tax_year else url)


class TaxPotAddView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request):
        form = TaxPotForm(request.POST)
        if not form.is_valid():
            for errors in form.errors.values():
                messages.error(request, errors[0])
            return _tax_redirect()
        txn = form.apply_to(Transaction(tenant=request.user.profile.tenant, beautician=request.user))
        txn.save()
        messages.success(request, f'£{txn.amount:.2f} added to your tax pot.')
        return _tax_redirect(txn.tax_year)


def _tax_entry(request, pk):
    entry = get_object_or_404(
        Transaction.objects.filter(tenant=request.user.profile.tenant, transaction_type__in=TAX_TYPES),
        pk=pk,
    )
    return entry


class TaxEntryEditView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/reports/tax_entry_form.html'

    def get(self, request, pk):
        entry = _tax_entry(request, pk)
        form = TaxPotForm(initial=TaxPotForm.initial_for(entry))
        return render(request, self.template_name, {'form': form, 'entry': entry})

    def post(self, request, pk):
        entry = _tax_entry(request, pk)
        form = TaxPotForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {'form': form, 'entry': entry})
        form.apply_to(entry).save()
        messages.success(request, 'Tax entry updated.')
        return _tax_redirect(entry.tax_year)


class TaxEntryDeleteView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request, pk):
        entry = _tax_entry(request, pk)
        year = entry.tax_year
        entry.delete()  # soft delete
        messages.success(request, 'Tax entry deleted.')
        return _tax_redirect(year)


class StaffCostReportView(FullAccessRequiredMixin, TemplateView):
    template_name = 'authenticated/reports/staff_costs.html'

    def get_context_data(self, **kwargs):
        from apps.reporting.staff_costs import staff_cost_rows
        context = super().get_context_data(**kwargs)
        today = timezone.now().date()
        valid = [value for value, _ in tax_year_choices(today)]
        requested = self.request.GET.get('tax_year', '')
        tax_year = requested if requested in valid else tax_year_for(today)
        context['tax_year'] = tax_year
        context['tax_year_choices'] = tax_year_choices(today)
        context.update(staff_cost_rows(self.request.user.profile.tenant, tax_year))
        return context


class StaffCostCsvView(FullAccessRequiredMixin, View):
    def get(self, request):
        from apps.reporting.staff_costs import staff_cost_csv
        today = timezone.now().date()
        valid = [value for value, _ in tax_year_choices(today)]
        requested = request.GET.get('tax_year', '')
        tax_year = requested if requested in valid else tax_year_for(today)
        response = HttpResponse(staff_cost_csv(request.user.profile.tenant, tax_year), content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="staff-costs-{tax_year}.csv"'
        return response


def _period(request):
    """The period asked for, or the current tax year. Bad dates fall back to the tax year."""
    from datetime import date as _date
    from apps.reporting.tax import tax_year_bounds
    default = tax_year_bounds(tax_year_for(timezone.now().date()))
    try:
        start = _date.fromisoformat(request.GET.get('start', ''))
        end = _date.fromisoformat(request.GET.get('end', ''))
    except ValueError:
        return default
    return (start, end) if start <= end else default


class ServicesReportView(FullAccessRequiredMixin, TemplateView):
    template_name = 'authenticated/reports/services.html'

    def get_context_data(self, **kwargs):
        from apps.reporting.services_report import services_report
        context = super().get_context_data(**kwargs)
        start, end = _period(self.request)
        context.update(services_report(self.request.user.profile.tenant, start, end))
        context['start'], context['end'] = start, end
        return context


class ServicesReportCsvView(FullAccessRequiredMixin, View):
    def get(self, request):
        from apps.reporting.services_report import services_csv
        start, end = _period(request)
        response = HttpResponse(services_csv(request.user.profile.tenant, start, end), content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="services-{start}-{end}.csv"'
        return response
