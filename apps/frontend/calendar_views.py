from datetime import date, datetime, timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction as db_transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from apps.frontend.calendar_forms import CalendarSettingsForm, RecordAppointmentForm
from apps.payments.access import WriteRequiresAccessMixin
from apps.salon.calendar_feed import fetch_ics, parse_events
from apps.salon.models import (CalendarFeed, ImportedAppointment, Service, Staff, Transaction,
                               TransactionService, TransactionType)

GENERIC_FETCH_ERROR = 'Could not read the calendar feed. Check the link and try again.'


def _tenant(request):
    return request.user.profile.tenant


class CalendarSettingsView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/calendar/settings.html'

    def get(self, request):
        tenant = _tenant(request)
        rows = [{'staff': s, 'feed': CalendarFeed.objects.filter(staff=s).first()}
                for s in Staff.objects.filter(tenant=tenant, is_active=True).order_by('name')]
        return render(request, self.template_name, {'rows': rows})


class CalendarStaffConnectView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/calendar/connect.html'

    def _staff(self, request, pk):
        return get_object_or_404(Staff, tenant=_tenant(request), pk=pk)

    def get(self, request, pk):
        staff = self._staff(request, pk)
        feed = CalendarFeed.objects.filter(staff=staff).first()
        form = CalendarSettingsForm(initial={'name': feed.name} if feed else {'name': f"{staff.name}'s bookings"})
        return render(request, self.template_name, {'staff': staff, 'form': form, 'feed': feed})

    def post(self, request, pk):
        staff = self._staff(request, pk)
        form = CalendarSettingsForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {'staff': staff, 'form': form, 'feed': None})
        feed, _ = CalendarFeed.objects.get_or_create(
            staff=staff, defaults={'tenant': staff.tenant, 'feed_url_encrypted': ''})
        feed.name = form.cleaned_data['name']
        feed.feed_url = form.cleaned_data['feed_url']
        feed.save()
        messages.success(request, f"{staff.name}'s calendar is saved. Click Sync now to read the appointments.")
        return redirect('frontend:calendar_settings')


class CalendarSyncView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request, pk):
        feed = get_object_or_404(CalendarFeed, tenant=_tenant(request), pk=pk)
        try:
            events = parse_events(fetch_ics(feed.feed_url))
        except Exception:
            # Never store the exception text: it can contain the feed link.
            feed.last_error = GENERIC_FETCH_ERROR
            feed.save(update_fields=['last_error'])
            messages.error(request, GENERIC_FETCH_ERROR)
            return redirect('frontend:calendar_settings')
        for event in events:
            ImportedAppointment.objects.get_or_create(
                feed=feed, uid=event['uid'],
                defaults={'tenant': feed.tenant, 'staff': feed.staff,
                          'starts_at': event['starts_at'], 'ends_at': event['ends_at']})
        feed.last_synced_at = timezone.now()
        feed.last_error = ''
        feed.save(update_fields=['last_synced_at', 'last_error'])
        messages.success(request, f'Read {len(events)} appointments.')
        return redirect('frontend:calendar_view')


class CalendarView(LoginRequiredMixin, View):
    template_name = 'authenticated/calendar/view.html'

    def get(self, request):
        tenant = _tenant(request)
        start = _parse_day(request.GET.get('start')) or timezone.now().date()
        end = start + timedelta(days=6)
        appointments = ImportedAppointment.objects.filter(
            tenant=tenant, starts_at__date__gte=start, starts_at__date__lte=end
        ).select_related('staff', 'transaction').order_by('starts_at')
        days = [{'day': start + timedelta(days=i), 'items': []} for i in range(7)]
        index = {d['day']: d for d in days}
        for appt in appointments:
            index[appt.starts_at.date()]['items'].append(appt)
        return render(request, self.template_name, {
            'days': days, 'start': start, 'previous': start - timedelta(days=7),
            'next': start + timedelta(days=7),
            'service_options': Service.objects.filter(tenant=tenant, active=True).order_by('sort_order', 'name'),
        })


def _parse_day(text):
    if not text:
        return None
    try:
        return datetime.strptime(text, '%Y-%m-%d').date()
    except ValueError:
        return None


class CalendarRecordView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request, pk):
        tenant = _tenant(request)
        appointment = get_object_or_404(ImportedAppointment, tenant=tenant, pk=pk)
        form = RecordAppointmentForm(request.POST, tenant=tenant)
        if not form.is_valid():
            messages.error(request, ' '.join(
                error for errors in form.errors.values() for error in errors) or 'Please check the entry.')
            return redirect('frontend:calendar_view')
        with db_transaction.atomic():
            appointment = ImportedAppointment.objects.select_for_update().get(pk=appointment.pk)
            if appointment.transaction_id:
                messages.info(request, 'This appointment has already been recorded.')
                return redirect('frontend:calendar_view')
            service = form.cleaned_data['service']
            who = appointment.staff.name if appointment.staff else 'Calendar'
            txn = Transaction.objects.create(
                tenant=tenant, beautician=request.user, transaction_type=TransactionType.INCOME,
                amount=form.cleaned_data['amount'], date=form.cleaned_data['date'],
                description=f'{service.name} with {who}')
            TransactionService.objects.create(
                tenant=tenant, transaction=txn, service=service, service_name=service.name,
                price_charged=form.cleaned_data['amount'])
            appointment.transaction = txn
            appointment.save(update_fields=['transaction'])
        messages.success(request, 'Appointment recorded as income.')
        return redirect('frontend:calendar_view')
