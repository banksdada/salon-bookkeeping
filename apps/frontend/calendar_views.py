from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction as db_transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from apps.frontend.calendar_forms import CalendarSettingsForm, RecordAppointmentForm
from apps.payments.access import WriteRequiresAccessMixin
from apps.salon.calendar_feed import fetch_ics, parse_events
from apps.salon.models import CalendarFeed, ImportedAppointment, Transaction, TransactionType

GENERIC_FETCH_ERROR = 'Could not read the calendar feed. Check the link and try again.'


def _tenant(request):
    return request.user.profile.tenant


class CalendarSettingsView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/calendar/settings.html'

    def get(self, request):
        feed = CalendarFeed.objects.filter(tenant=_tenant(request)).first()
        initial = {'name': feed.name} if feed else {}
        return render(request, self.template_name, {'form': CalendarSettingsForm(initial=initial), 'feed': feed})

    def post(self, request):
        tenant = _tenant(request)
        form = CalendarSettingsForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name,
                          {'form': form, 'feed': CalendarFeed.objects.filter(tenant=tenant).first()})
        feed, _ = CalendarFeed.objects.get_or_create(tenant=tenant, defaults={'feed_url_encrypted': ''})
        feed.name = form.cleaned_data['name']
        feed.feed_url = form.cleaned_data['feed_url']
        feed.save()
        messages.success(request, 'Calendar saved. Click Sync now to read your appointments.')
        return redirect('frontend:calendar_settings')


class CalendarSyncView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request):
        feed = get_object_or_404(CalendarFeed, tenant=_tenant(request))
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
                tenant=feed.tenant, uid=event['uid'],
                defaults={'feed': feed, 'starts_at': event['starts_at'], 'ends_at': event['ends_at']})
        feed.last_synced_at = timezone.now()
        feed.last_error = ''
        feed.save(update_fields=['last_synced_at', 'last_error'])
        messages.success(request, f'Read {len(events)} appointments from your calendar.')
        return redirect('frontend:calendar_appointments')


class CalendarAppointmentsView(LoginRequiredMixin, View):
    template_name = 'authenticated/calendar/appointments.html'

    def get(self, request):
        appointments = ImportedAppointment.objects.filter(
            tenant=_tenant(request), transaction__isnull=True).order_by('starts_at')
        return render(request, self.template_name, {'appointments': appointments})


class CalendarRecordView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request, pk):
        appointment = get_object_or_404(ImportedAppointment, tenant=_tenant(request), pk=pk)
        form = RecordAppointmentForm(request.POST)
        if not form.is_valid():
            messages.error(request, 'Please enter the amount you charged and the date paid.')
            return redirect('frontend:calendar_appointments')
        with db_transaction.atomic():
            appointment = ImportedAppointment.objects.select_for_update().get(pk=appointment.pk)
            if appointment.transaction_id:
                messages.info(request, 'This appointment has already been recorded.')
                return redirect('frontend:calendar_appointments')
            txn = Transaction.objects.create(
                tenant=appointment.tenant, beautician=request.user,
                transaction_type=TransactionType.INCOME, amount=form.cleaned_data['amount'],
                date=form.cleaned_data['date'], description='Appointment from calendar')
            appointment.transaction = txn
            appointment.save(update_fields=['transaction'])
        messages.success(request, 'Appointment recorded as income.')
        return redirect('frontend:calendar_appointments')
