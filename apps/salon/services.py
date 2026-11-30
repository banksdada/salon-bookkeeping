from datetime import datetime, timedelta
from decimal import Decimal
from django.db.models import Q, Sum
from apps.salon.models import Appointment, AppointmentStatus, Transaction


def check_appointment_conflict(tenant, beautician, start_time, duration_minutes, exclude_id=None):
    """Check if beautician has overlapping appointment."""
    if isinstance(start_time, str):
        start_time = datetime.fromisoformat(start_time)

    end_time = start_time + timedelta(minutes=duration_minutes)

    overlapping = Appointment.objects.filter(
        tenant=tenant,
        beautician=beautician,
        status__in=[AppointmentStatus.SCHEDULED, AppointmentStatus.COMPLETED]
    )

    for appt in overlapping:
        appt_end = appt.end_time
        if start_time < appt_end and end_time > appt.start_time:
            if exclude_id and appt.id == exclude_id:
                continue
            return True

    return False


def calculate_income(tenant, start_date, end_date):
    """Calculate income for date range (COMPLETED appointments only)."""
    if isinstance(start_date, str):
        start_date = datetime.strptime(start_date, "%Y-%m-%d")
    if isinstance(end_date, str):
        end_date = datetime.strptime(end_date, "%Y-%m-%d")

    end_date = end_date + timedelta(days=1)

    appointments = Appointment.objects.filter(
        tenant=tenant,
        status=AppointmentStatus.COMPLETED,
        start_time__gte=start_date,
        start_time__lt=end_date
    ).select_related("service", "beautician")

    total = 0.0
    by_beautician = {}
    by_service = {}

    for appt in appointments:
        price = float(appt.service.price) if appt.service else 0.0
        total += price

        beautician_id = appt.beautician.id
        if beautician_id not in by_beautician:
            by_beautician[beautician_id] = 0.0
        by_beautician[beautician_id] += price

        service_id = appt.service.id if appt.service else None
        if service_id:
            if service_id not in by_service:
                by_service[service_id] = 0.0
            by_service[service_id] += price

    return {
        "total": total,
        "by_beautician": by_beautician,
        "by_service": by_service,
    }


def calculate_totals(tenant, beautician, start_date, end_date):
    """Calculate income/expense totals by category"""
    transactions = Transaction.objects.filter(
        tenant=tenant,
        beautician=beautician,
        date__range=[start_date, end_date]
    )

    income = transactions.filter(transaction_type='INCOME').aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    expenses = transactions.filter(transaction_type='EXPENSE').aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    by_category = {}
    for txn in transactions:
        if txn.transaction_type not in ('INCOME', 'EXPENSE'):
            continue  # owner's drawings and other types are not business income or expense
        sign = 1 if txn.transaction_type == 'INCOME' else -1
        by_category[txn.category] = by_category.get(txn.category, Decimal('0.00')) + (txn.amount * sign)

    return {
        'total': income - expenses,
        'by_category': by_category,
        'income': income,
        'expenses': expenses
    }


def calculate_tax_setaside(tenant, beautician, start_date, end_date, tax_rate=0.20):
    """Calculate recommended tax set-aside based on income"""
    totals = calculate_totals(tenant, beautician, start_date, end_date)
    income = totals['income']

    return {
        'gross_income': income,
        'tax_rate': tax_rate,
        'recommended_setaside': income * Decimal(str(tax_rate)),
        'period': f"{start_date} to {end_date}"
    }
