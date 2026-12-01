from decimal import Decimal
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.db import models
from django.contrib.auth.models import User
from apps.salon.receipts import receipt_upload_path, validate_receipt
from apps.core.models import TenantModel, TenantManager, TenantQuerySet


class AppointmentStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"
    NO_SHOW = "no_show", "No Show"


class Client(TenantModel):
    """Client (customer) profile."""
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    service_history = models.TextField(blank=True, help_text="Notes on past services")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ServiceGroup(TenantModel):
    """A salon's own grouping for services, e.g. Lashes or Bridal."""
    name = models.CharField(max_length=60)
    is_hidden = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        unique_together = [("tenant", "name")]

    def __str__(self):
        return self.name


class Service(TenantModel):
    """Service offered by the salon (e.g., Haircut, Color)."""
    name = models.CharField(max_length=255)
    duration_minutes = models.PositiveIntegerField(default=30, null=True, blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    group = models.ForeignKey(ServiceGroup, on_delete=models.PROTECT, null=True, blank=True,
                              related_name="services")
    deposit = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    colour = models.CharField(max_length=7, blank=True)
    active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return f"{self.name} ({self.duration_minutes}min)"


class TransactionService(TenantModel):
    """One service on an income record. Name, group and price are copied at the time of booking."""
    transaction = models.ForeignKey("Transaction", on_delete=models.CASCADE, related_name="service_lines")
    service = models.ForeignKey(Service, on_delete=models.PROTECT, null=True, blank=True,
                                related_name="booking_lines")
    service_name = models.CharField(max_length=255)
    group_name = models.CharField(max_length=60, blank=True)
    price_charged = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return f"{self.name} ({self.duration_minutes}min)"


class Appointment(TenantModel):
    """Appointment: client + service + beautician + time slot."""
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="appointments")
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, related_name="appointments")
    beautician = models.ForeignKey(User, on_delete=models.CASCADE, related_name="appointments")

    start_time = models.DateTimeField()
    status = models.CharField(max_length=20, choices=AppointmentStatus.choices, default=AppointmentStatus.SCHEDULED)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_time"]
        unique_together = [["tenant", "beautician", "start_time"]]

    def __str__(self):
        return f"{self.client.name} - {self.service.name} ({self.start_time})"

    @property
    def end_time(self):
        from datetime import timedelta
        if self.service:
            return self.start_time + timedelta(minutes=self.service.duration_minutes)
        return None


class TransactionType(models.TextChoices):
    INCOME = 'INCOME', 'Income'
    EXPENSE = 'EXPENSE', 'Expense'
    DEPOSIT = 'DEPOSIT', 'Deposit'
    REFUND = 'REFUND', 'Refund'
    DRAWINGS = 'DRAWINGS', "Owner's drawings"
    TAX_SET_ASIDE = 'TAX_SET_ASIDE', 'Tax set-aside'
    TAX_PAID_HMRC = 'TAX_PAID_HMRC', 'Tax paid to HMRC'


class TransactionQuerySet(TenantQuerySet):
    """QuerySet for Transaction that filters out soft-deleted items."""
    pass  # Soft-delete filtering handled by TransactionManager


class TransactionManager(TenantManager):
    """Manager for Transaction with soft-delete support."""
    def get_queryset(self):
        return TransactionQuerySet(self.model, using=self._db).filter(is_deleted=False)


class Transaction(TenantModel):
    beautician = models.ForeignKey(User, on_delete=models.PROTECT)
    transaction_type = models.CharField(max_length=20, choices=TransactionType.choices)
    category = models.CharField(max_length=100, blank=True)
    category_note = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.CharField(max_length=255, blank=True)
    date = models.DateField()
    payment_method = models.CharField(max_length=50, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    stock_item = models.ForeignKey('StockItem', null=True, blank=True, on_delete=models.PROTECT)
    quantity_used = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_deposit = models.BooleanField(default=False)
    is_no_show = models.BooleanField(default=False)
    tax_year = models.CharField(max_length=7, blank=True)  # e.g. 2026-27, tax entries only
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = TransactionManager()
    all_objects = models.Manager()  # for soft-delete recovery

    class Meta:
        ordering = ['-date', '-created_at']

    def delete(self, *args, **kwargs):
        self.is_deleted = True
        self.save()

    def hard_delete(self, *args, **kwargs):
        super().delete(*args, **kwargs)


class HMRCCategory(TenantModel):
    """HMRC-compliant expense categories for tax reporting."""
    DEFAULTS = [
        'Materials',
        'Travel',
        'Training',
        'Insurance',
        'Equipment',
        'Phone & Internet',
        'Utilities',
        'Office Rent',
        'Professional Fees',
        'Other'
    ]

    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    class Meta:
        unique_together = ('tenant', 'name')
        ordering = ['name']

    def __str__(self):
        return self.name


class StockItem(TenantModel):
    """Product/material in stock with cost tracking."""
    name = models.CharField(max_length=255)
    cost_per_unit = models.DecimalField(max_digits=10, decimal_places=2)
    quantity_on_hand = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.quantity_on_hand})"


class Staff(TenantModel):
    """A member of staff the salon pays. Deactivate rather than delete once paid."""

    class EmploymentType(models.TextChoices):
        EMPLOYED = 'EMPLOYED', 'Employed'
        SELF_EMPLOYED = 'SELF_EMPLOYED', 'Self-employed'

    name = models.CharField(max_length=100)
    role = models.CharField(max_length=100, blank=True)
    employment_type = models.CharField(max_length=20, choices=EmploymentType.choices,
                                       default=EmploymentType.EMPLOYED)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class StaffCostPart(models.TextChoices):
    WAGES = 'WAGES', 'Gross pay'
    EMPLOYER_NI = 'EMPLOYER_NI', 'Employer National Insurance'
    PENSION = 'PENSION', 'Pension'


class Expense(TenantModel):
    """Business expense for the salon (supplies, utilities, etc.)."""
    category = models.CharField(max_length=100)
    category_note = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField(blank=True)
    date = models.DateField()
    staff = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.PROTECT,
                              related_name='expenses')
    staff_cost_part = models.CharField(max_length=20, blank=True, choices=StaffCostPart.choices)
    receipt = models.FileField(upload_to=receipt_upload_path, blank=True, null=True,
                               validators=[validate_receipt])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f"{self.category} - £{self.amount} ({self.date})"


@receiver(post_delete, sender=Expense)
def remove_receipt_file(sender, instance, **kwargs):
    """A receipt file goes when its expense goes."""
    if instance.receipt:
        instance.receipt.delete(save=False)


@receiver([post_save, post_delete], sender=Transaction)
@receiver([post_save, post_delete], sender=Expense)
def refresh_dashboard_totals(sender, instance, **kwargs):
    """A changed entry makes the salon's cached totals stale."""
    from apps.salon.cache_version import bump
    bump(instance.tenant_id)


class Bill(TenantModel):
    """A supplier bill. Unpaid bills are not expenses; paying one creates a single expense."""
    supplier = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    category = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    bill_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, default='UNPAID',
                              choices=[('UNPAID', 'Unpaid'), ('PAID', 'Paid')])
    paid_date = models.DateField(null=True, blank=True)
    expense = models.OneToOneField(Expense, null=True, blank=True, on_delete=models.PROTECT,
                                   related_name='bill')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['status', 'due_date', 'bill_date']

    @property
    def is_overdue(self):
        from django.utils import timezone
        return (self.status == 'UNPAID' and self.due_date is not None
                and self.due_date < timezone.now().date())


class ClientInvoice(TenantModel):
    """A client invoice, numbered per salon. Marking it paid records one income transaction."""
    number = models.PositiveIntegerField()
    client_name = models.CharField(max_length=100)
    client_email = models.EmailField(blank=True)
    issue_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, default='UNPAID',
                              choices=[('UNPAID', 'Unpaid'), ('PAID', 'Paid')])
    paid_date = models.DateField(null=True, blank=True)
    transaction = models.OneToOneField(Transaction, null=True, blank=True, on_delete=models.PROTECT,
                                       related_name='client_invoice')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-number']
        constraints = [models.UniqueConstraint(fields=['tenant', 'number'], name='unique_client_invoice_number_per_tenant')]

    @staticmethod
    def next_number(tenant):
        last = ClientInvoice.objects.filter(tenant=tenant).order_by('-number').first()
        return (last.number if last else 0) + 1

    @property
    def reference(self):
        profile = BusinessProfile.objects.filter(tenant_id=self.tenant_id).first()
        prefix = profile.invoice_prefix if profile else 'INV'
        return f'{prefix}-{self.number:04d}'

    @property
    def total(self):
        return sum((line.amount for line in self.lines.all()), Decimal('0.00'))

    def mailto_link(self, business_name, page_url):
        """A mailto: link that opens a draft in the salon's own mail app. Nothing is sent by the app."""
        from urllib.parse import quote
        if not self.client_email:
            return ''
        subject = f'Invoice {self.reference} from {business_name}'
        body = (f'Hello {self.client_name},\n\n'
                f'Please find invoice {self.reference} for £{self.total}.\n'
                f'You can view it here: {page_url}\n\n'
                f'Thank you,\n{business_name}')
        return f'mailto:{self.client_email}?subject={quote(subject)}&body={quote(body)}'


class ClientInvoiceLine(models.Model):
    invoice = models.ForeignKey(ClientInvoice, on_delete=models.CASCADE, related_name='lines')
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=10, decimal_places=2)


class BusinessProfile(models.Model):
    """The salon's own details, printed on its invoices instead of Beauty Booked Up's."""
    tenant = models.OneToOneField('tenants.Tenant', on_delete=models.CASCADE, related_name='business_profile')
    business_name = models.CharField(max_length=255)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    invoice_prefix = models.CharField(max_length=10, default='INV')
    bank_details = models.TextField(blank=True, help_text='Shown on invoices so clients know how to pay.')

    def __str__(self):
        return self.business_name


class CalendarFeed(models.Model):
    """One staff member's calendar feed. The link is stored encrypted, because it grants access to the calendar."""
    tenant = models.ForeignKey('tenants.Tenant', on_delete=models.CASCADE, related_name='calendar_feeds')
    staff = models.OneToOneField(Staff, null=True, blank=True, on_delete=models.PROTECT,
                                 related_name='calendar_feed')
    name = models.CharField(max_length=100)
    feed_url_encrypted = models.TextField()
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=255, blank=True)

    @property
    def feed_url(self):
        from apps.salon.calendar_feed import decrypt_link
        return decrypt_link(self.feed_url_encrypted)

    @feed_url.setter
    def feed_url(self, url):
        from apps.salon.calendar_feed import encrypt_link
        self.feed_url_encrypted = encrypt_link(url)


class ImportedAppointment(TenantModel):
    """An appointment read from a calendar. Only its times are kept, not the client's name."""
    feed = models.ForeignKey(CalendarFeed, on_delete=models.CASCADE, related_name='appointments')
    staff = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.PROTECT, related_name='appointments')
    uid = models.CharField(max_length=255)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    transaction = models.OneToOneField(Transaction, null=True, blank=True, on_delete=models.PROTECT,
                                       related_name='calendar_appointment')

    class Meta:
        ordering = ['starts_at']
        constraints = [models.UniqueConstraint(fields=['feed', 'uid'], name='unique_appointment_per_feed')]
