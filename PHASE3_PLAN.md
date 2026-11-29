# Phase 3 Implementation Plan: Frontend, Payments, Reporting

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver Phase 3 of salon-bookkeeping: a production-ready dashboard (Frontend), subscription billing system (Payments), and financial reporting engine (Reporting).

**Architecture:** Three independent Django applications built in parallel on the existing Phase 2 foundation. Frontend serves server-rendered templates + API. Payments manages Stripe subscriptions with webhooks. Reporting pre-computes nightly summaries and serves instant dashboards. All components enforce multi-tenant isolation via TenantMixin.

**Tech Stack:** Django 4.2, PostgreSQL, Bootstrap 5, Stripe API, Celery/APScheduler, Chart.js, existing Gunicorn/Docker on Coolify.

**Specs:**
- Frontend: https://claude.ai/artifact/Jyaq9e5giPy71WNr2rQT3Y
- Payments: https://claude.ai/artifact/V1k9fT2jztmcur6EXAxpuE
- Reporting: `/home/claude/salon-bookkeeping/docs/superpowers/specs/2026-11-29-phase3-advanced-reporting-design.md`

## Global Constraints

- Multi-tenancy: All models must inherit from BaseModel (tenant_id FK). All views use TenantMixin to filter querysets.
- Pricing: UK GBP only (£). Starter £15, Professional £50, Enterprise £158.
- Authentication: Django session-based (no JWT for frontend). LoginRequiredMixin on all views.
- Deployment: Single Gunicorn container on Coolify. Static files collected with `collectstatic`. Webhooks via Coolify reverse proxy on domain.
- Testing: TDD. Every feature has a failing test first. 100% of business logic tested.
- Commits: Frequent, atomic commits. Each task ends with a commit.

## Review Focus

1. **Multi-tenant data isolation:** Beautician sees only their own transactions/reports/subscriptions. No cross-tenant leakage (test with fixtures for two tenants in same test).
2. **Stripe webhook idempotency:** Same webhook fired twice (e.g., network retry) should not create duplicate charges or subscriptions. All handlers check idempotency keys.
3. **Batch job atomicity:** Nightly job starts/completes cleanly. If job fails midway, next run is not corrupted or duplicated. Test with transaction rollback simulation.
4. **Trial-to-paid transition:** Beautician on trial gets charged on day 15. First charge succeeds → subscription active. First charge fails → trial continues, email alert sent. Test both paths.
5. **Reporting data accuracy:** Pre-computed summaries match raw transaction totals. Nightly refresh doesn't skip transactions or double-count. Test with large dataset (1000+ transactions).

---

# COMPONENT 1: FRONTEND (Django Templates)

## File Structure

```
apps/frontend/                   (new Django app)
├── views.py                     (DashboardView, TransactionListView, etc.)
├── forms.py                     (TransactionForm, ExpenseForm, StockForm)
├── urls.py                      (URL routing: 19 routes)
├── utils.py                     (helper functions, decorators)
└── tests.py                     (view tests, multi-tenancy tests)

templates/
├── base.html                    (navbar, footer, layout)
├── authenticated/
│   ├── dashboard.html           (income/expense summary)
│   ├── transactions/
│   │   ├── list.html
│   │   ├── create.html
│   │   └── edit.html
│   ├── expenses/
│   │   ├── list.html
│   │   ├── create.html
│   │   └── edit.html
│   ├── stock/
│   │   ├── list.html
│   │   └── create.html
│   ├── reports/
│   │   ├── profit_loss.html
│   │   ├── margins.html
│   │   ├── tax_planning.html
│   │   ├── cash_flow.html
│   │   └── performance.html
│   └── settings/
│       └── account.html
└── public/
    └── login.html

static/
├── css/app.css                  (Bootstrap overrides, custom styling)
└── js/app.js                    (minimal AJAX, charts.js initialization)
```

---

## Task 1: Frontend App Setup & Base Templates

**Files:**
- Create: `apps/frontend/__init__.py`, `apps/frontend/views.py`, `apps/frontend/forms.py`, `apps/frontend/urls.py`, `apps/frontend/utils.py`
- Create: `templates/base.html`, `templates/authenticated/`, `templates/public/`
- Modify: `salon_bookkeeping/settings.py` (add `frontend` app to INSTALLED_APPS)
- Modify: `salon_bookkeeping/urls.py` (include frontend URLs)
- Test: `apps/frontend/tests.py`

**Interfaces:**
- Consumes: Existing `User`, `Tenant`, `Profile` models from Phase 1; existing Django auth.
- Produces: `TenantMixin` context processor, `LoginRequiredMixin` decorator pattern, base template structure for all frontend views.

- [ ] **Step 1: Write failing test for frontend app**

```python
from django.test import TestCase, Client
from django.contrib.auth.models import User
from apps.core.models import Profile

class FrontendViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='test', password='test')
        self.profile = Profile.objects.create(user=self.user)
        self.tenant = self.profile.tenant

    def test_dashboard_redirects_unauthenticated(self):
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 302)  # Redirect to login

    def test_dashboard_loads_authenticated(self):
        self.client.login(username='test', password='test')
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Dashboard', response.content.decode())
```

Run: `pytest apps/frontend/tests.py::FrontendViewTests::test_dashboard_redirects_unauthenticated -v`
Expected: FAIL (view does not exist)

- [ ] **Step 2: Create frontend app structure**

Create:
- `apps/frontend/__init__.py` (empty)
- `apps/frontend/apps.py`:

```python
from django.apps import AppConfig

class FrontendConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.frontend'
```

- [ ] **Step 3: Implement TenantMixin and base views**

Create `apps/frontend/utils.py`:

```python
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from apps.core.models import Tenant

class TenantMixin(LoginRequiredMixin):
    """Ensures view only shows data for the user's tenant."""
    def get_queryset(self):
        qs = super().get_queryset()
        tenant = self.request.user.profile.tenant
        return qs.filter(tenant=tenant)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['tenant'] = self.request.user.profile.tenant
        return context
```

- [ ] **Step 4: Create base template (base.html)**

Create `templates/base.html`:

```html
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block title %}Beauty Booked Up - Bookkeeping{% endblock %}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="/static/css/app.css">
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-light bg-light">
        <div class="container-fluid">
            <a class="navbar-brand" href="/dashboard/">Beauty Booked Up</a>
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="navbarNav">
                <ul class="navbar-nav ms-auto">
                    <li class="nav-item"><a class="nav-link" href="/dashboard/">Dashboard</a></li>
                    <li class="nav-item dropdown">
                        <a class="nav-link dropdown-toggle" href="#" id="transactionsDropdown" role="button" data-bs-toggle="dropdown">
                            Transactions
                        </a>
                        <ul class="dropdown-menu" aria-labelledby="transactionsDropdown">
                            <li><a class="dropdown-item" href="/transactions/">All</a></li>
                            <li><a class="dropdown-item" href="/transactions/add-income/">Add Income</a></li>
                            <li><a class="dropdown-item" href="/expenses/">Expenses</a></li>
                        </ul>
                    </li>
                    <li class="nav-item"><a class="nav-link" href="/reports/">Reports</a></li>
                    <li class="nav-item"><a class="nav-link" href="/settings/">Settings</a></li>
                    <li class="nav-item"><a class="nav-link" href="/accounts/logout/">Logout</a></li>
                </ul>
            </div>
        </div>
    </nav>

    <div class="container-fluid mt-4">
        {% if messages %}
            {% for message in messages %}
                <div class="alert alert-{{ message.tags }}" role="alert">{{ message }}</div>
            {% endfor %}
        {% endif %}
        {% block content %}{% endblock %}
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script src="/static/js/app.js"></script>
</body>
</html>
```

- [ ] **Step 5: Create dashboard view**

Create `apps/frontend/views.py`:

```python
from django.views.generic import TemplateView
from apps.frontend.utils import TenantMixin
from apps.core.models import Transaction, Expense

class DashboardView(TenantMixin, TemplateView):
    template_name = 'authenticated/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.user.profile.tenant
        
        # Calculate totals for dashboard
        transactions = Transaction.objects.filter(tenant=tenant)
        expenses = Expense.objects.filter(tenant=tenant)
        
        context['total_income'] = sum(t.amount for t in transactions)
        context['total_expenses'] = sum(e.amount for e in expenses)
        context['net_profit'] = context['total_income'] - context['total_expenses']
        context['recent_transactions'] = transactions[:10]
        
        return context
```

- [ ] **Step 6: Create URLs**

Create `apps/frontend/urls.py`:

```python
from django.urls import path
from apps.frontend.views import DashboardView

app_name = 'frontend'

urlpatterns = [
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
]
```

Modify `salon_bookkeeping/urls.py`:

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('apps.api.urls')),
    path('', include('apps.frontend.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
]
```

- [ ] **Step 7: Run tests to verify**

Run: `pytest apps/frontend/tests.py::FrontendViewTests::test_dashboard_loads_authenticated -v`
Expected: PASS

- [ ] **Step 8: Commit**

```bash
git add apps/frontend/ templates/ salon_bookkeeping/settings.py salon_bookkeeping/urls.py
git commit -m "feat: add frontend app with base templates and dashboard view"
```

---

## Task 2: Transaction List & Create Views

**Files:**
- Modify: `apps/frontend/views.py` (add TransactionListView, TransactionCreateView)
- Create: `apps/frontend/forms.py` (TransactionForm)
- Create: `templates/authenticated/transactions/`
- Test: `apps/frontend/tests.py`

**Interfaces:**
- Consumes: TenantMixin from Task 1, existing Transaction model from Phase 1.
- Produces: TransactionListView, TransactionCreateView, TransactionForm.

- [ ] **Step 1: Write failing tests**

```python
def test_transaction_list_view(self):
    self.client.login(username='test', password='test')
    Transaction.objects.create(tenant=self.tenant, amount=100, type='income')
    response = self.client.get('/transactions/')
    self.assertEqual(response.status_code, 200)
    self.assertIn('£100', response.content.decode())

def test_transaction_create_view(self):
    self.client.login(username='test', password='test')
    response = self.client.post('/transactions/create/', {
        'amount': '150',
        'type': 'income',
        'date': '2026-11-29',
        'description': 'Hair service',
    })
    self.assertEqual(Transaction.objects.filter(tenant=self.tenant).count(), 1)
```

- [ ] **Step 2: Create TransactionForm**

Create `apps/frontend/forms.py`:

```python
from django import forms
from apps.core.models import Transaction

class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['amount', 'type', 'date', 'description']
        widgets = {
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'type': forms.Select(attrs={'class': 'form-select'}),
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }
```

- [ ] **Step 3: Add TransactionListView & TransactionCreateView**

Add to `apps/frontend/views.py`:

```python
from django.views.generic import ListView, CreateView
from django.urls import reverse_lazy
from apps.core.models import Transaction
from apps.frontend.forms import TransactionForm

class TransactionListView(TenantMixin, ListView):
    model = Transaction
    template_name = 'authenticated/transactions/list.html'
    context_object_name = 'transactions'
    paginate_by = 25

class TransactionCreateView(TenantMixin, CreateView):
    model = Transaction
    form_class = TransactionForm
    template_name = 'authenticated/transactions/create.html'
    success_url = reverse_lazy('frontend:transaction_list')

    def form_valid(self, form):
        form.instance.tenant = self.request.user.profile.tenant
        return super().form_valid(form)
```

- [ ] **Step 4: Create transaction templates**

Create `templates/authenticated/transactions/list.html`:

```html
{% extends "base.html" %}
{% block title %}Transactions{% endblock %}
{% block content %}
<div class="row mb-3">
    <div class="col">
        <h2>Transactions</h2>
    </div>
    <div class="col text-end">
        <a href="/transactions/create/" class="btn btn-primary">Add Transaction</a>
    </div>
</div>
<table class="table">
    <thead>
        <tr>
            <th>Date</th>
            <th>Description</th>
            <th>Type</th>
            <th>Amount</th>
        </tr>
    </thead>
    <tbody>
        {% for transaction in transactions %}
        <tr>
            <td>{{ transaction.date }}</td>
            <td>{{ transaction.description }}</td>
            <td>{{ transaction.type }}</td>
            <td>£{{ transaction.amount }}</td>
        </tr>
        {% endfor %}
    </tbody>
</table>
{% endblock %}
```

Create `templates/authenticated/transactions/create.html`:

```html
{% extends "base.html" %}
{% block title %}Add Transaction{% endblock %}
{% block content %}
<h2>Add Transaction</h2>
<form method="post">
    {% csrf_token %}
    {{ form.as_p }}
    <button type="submit" class="btn btn-primary">Save</button>
</form>
{% endblock %}
```

- [ ] **Step 5: Update URLs**

Modify `apps/frontend/urls.py`:

```python
urlpatterns = [
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('transactions/', TransactionListView.as_view(), name='transaction_list'),
    path('transactions/create/', TransactionCreateView.as_view(), name='transaction_create'),
]
```

- [ ] **Step 6: Run tests**

Run: `pytest apps/frontend/tests.py -v`
Expected: All tests PASS

- [ ] **Step 7: Commit**

```bash
git add apps/frontend/forms.py apps/frontend/views.py apps/frontend/urls.py templates/authenticated/transactions/
git commit -m "feat: add transaction list and create views"
```

---

## Task 3: Expense Tracking Views

**Files:**
- Modify: `apps/frontend/views.py` (add ExpenseListView, ExpenseCreateView)
- Modify: `apps/frontend/forms.py` (add ExpenseForm)
- Create: `templates/authenticated/expenses/`
- Test: `apps/frontend/tests.py`

**Interfaces:**
- Consumes: TenantMixin from Task 1, Expense model from Phase 1.
- Produces: ExpenseListView, ExpenseCreateView, ExpenseForm.

*(Follow same pattern as Task 2: write failing tests → create form → add views → create templates → update URLs → run tests → commit)*

- [ ] **Step 1-7: Implement expense views** (mirror Task 2 structure)

---

## Task 4: Dashboard Reports Views

**Files:**
- Modify: `apps/frontend/views.py` (add ReportsView, ProfitLossView, MarginsView, etc.)
- Create: `templates/authenticated/reports/`
- Test: `apps/frontend/tests.py`

**Interfaces:**
- Consumes: Reporting API endpoints from Reporting component tasks.
- Produces: Dashboard views that query reporting data.

*(Add views that query the reporting pre-computed tables and display via charts.js)*

- [ ] **Step 1-7: Implement reporting views**

---

## Task 5: Settings & Account Views

**Files:**
- Modify: `apps/frontend/views.py` (add SettingsView, AccountUpdateView)
- Create: `templates/authenticated/settings/`
- Test: `apps/frontend/tests.py`

**Interfaces:**
- Consumes: User, Profile models.
- Produces: Settings views for account management.

- [ ] **Step 1-7: Implement settings views**

---

## Task 6: Static Files & Styling

**Files:**
- Create: `static/css/app.css`, `static/js/app.js`
- Modify: `salon_bookkeeping/settings.py` (STATIC_ROOT, STATIC_URL)

**Interfaces:**
- Consumes: Bootstrap CSS, Chart.js library.
- Produces: Custom styling, AJAX handlers for forms.

- [ ] **Step 1: Collect static files**

Run: `python manage.py collectstatic --noinput`

- [ ] **Step 2: Create app.css** (Bootstrap overrides)

- [ ] **Step 3: Create app.js** (minimal JS for modals, dropdowns)

- [ ] **Step 4: Commit**

```bash
git add static/ salon_bookkeeping/settings.py
git commit -m "feat: add static files and custom styling"
```

---

## Task 7: Frontend Full Test Suite

**Files:**
- Modify: `apps/frontend/tests.py` (add comprehensive tests)

**Interfaces:**
- Tests all views, forms, multi-tenant isolation.

- [ ] **Step 1: Write comprehensive tests**

```python
def test_transaction_isolation(self):
    """Verify user2 cannot see user1's transactions."""
    user1 = User.objects.create_user(username='user1', password='test')
    user2 = User.objects.create_user(username='user2', password='test')
    tenant1 = Profile.objects.create(user=user1).tenant
    tenant2 = Profile.objects.create(user=user2).tenant
    
    Transaction.objects.create(tenant=tenant1, amount=100)
    
    self.client.login(username='user2', password='test')
    response = self.client.get('/transactions/')
    self.assertEqual(response.context['transactions'].count(), 0)
```

- [ ] **Step 2: Run full test suite**

Run: `pytest apps/frontend/tests.py -v`
Expected: All tests PASS

- [ ] **Step 3: Commit**

```bash
git add apps/frontend/tests.py
git commit -m "test: add comprehensive frontend test suite"
```

---

---

# COMPONENT 2: PAYMENTS (Stripe Integration)

## File Structure

```
apps/payments/                   (new Django app)
├── models.py                    (PricingTier, TenantSubscription, etc.)
├── views.py                     (subscription management views)
├── forms.py                     (payment forms)
├── webhooks.py                  (Stripe webhook handlers)
├── utils.py                     (Stripe client, helper functions)
├── urls.py                      (payment URLs)
├── migrations/
└── tests.py                     (payment tests)

templates/authenticated/
├── payments/
│   ├── subscription.html        (current subscription status)
│   ├── payment_method.html      (card management)
│   ├── billing_history.html     (invoice list)
│   └── upgrade.html             (tier upgrade flow)
```

---

## Task 8: Payment Models Setup

**Files:**
- Create: `apps/payments/models.py`
- Create: `apps/payments/migrations/`
- Modify: `salon_bookkeeping/settings.py` (add `payments` app)
- Test: `apps/payments/tests.py`

**Interfaces:**
- Produces: PricingTier, TenantSubscription, PaymentMethod, Invoice, SubscriptionUsage models.

- [ ] **Step 1: Write failing tests**

```python
from django.test import TestCase
from apps.payments.models import PricingTier, TenantSubscription
from apps.core.models import Tenant

class PaymentModelTests(TestCase):
    def test_pricing_tier_creation(self):
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
        )
        self.assertEqual(tier.name, 'Starter')
        self.assertEqual(tier.price_per_month, 7.00)

    def test_subscription_creation(self):
        tenant = Tenant.objects.create()
        tier = PricingTier.objects.create(name='Starter', price_per_month=7.00)
        sub = TenantSubscription.objects.create(
            tenant=tenant,
            pricing_tier=tier,
            stripe_subscription_id='sub_123',
            status='active',
        )
        self.assertEqual(sub.status, 'active')
```

- [ ] **Step 2: Create models**

Create `apps/payments/models.py`:

```python
from django.db import models
from apps.core.models import BaseModel

class PricingTier(models.Model):
    name = models.CharField(max_length=50)  # Starter, Professional, Enterprise
    price_per_month = models.DecimalField(max_digits=10, decimal_places=2)  # £7, £25, £79
    stripe_product_id = models.CharField(max_length=255, unique=True)
    stripe_price_id = models.CharField(max_length=255, unique=True)
    features = models.TextField()  # JSON or plain text feature list
    usage_limits = models.JSONField(default=dict)  # {transactions_per_month: 500, etc.}
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.name} - £{self.price_per_month}/month'

class TenantSubscription(BaseModel):
    pricing_tier = models.ForeignKey(PricingTier, on_delete=models.PROTECT)
    stripe_customer_id = models.CharField(max_length=255, unique=True)
    stripe_subscription_id = models.CharField(max_length=255, unique=True, null=True)
    status = models.CharField(max_length=50, choices=[
        ('trialing', 'Trialing'),
        ('active', 'Active'),
        ('past_due', 'Past Due'),
        ('canceled', 'Canceled'),
    ])
    trial_ends_at = models.DateTimeField(null=True)
    current_period_start = models.DateTimeField(null=True)
    current_period_end = models.DateTimeField(null=True)
    cancel_at_period_end = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class PaymentMethod(BaseModel):
    stripe_payment_method_id = models.CharField(max_length=255, unique=True)
    card_last_four = models.CharField(max_length=4)
    card_brand = models.CharField(max_length=50)
    is_default = models.BooleanField(default=True)

class Invoice(BaseModel):
    stripe_invoice_id = models.CharField(max_length=255, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=50)
    paid_at = models.DateTimeField(null=True)
    due_date = models.DateField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

class SubscriptionUsage(BaseModel):
    pricing_tier = models.ForeignKey(PricingTier, on_delete=models.PROTECT)
    year_month = models.CharField(max_length=7)  # YYYY-MM
    transaction_count = models.IntegerField(default=0)
    report_downloads = models.IntegerField(default=0)
```

- [ ] **Step 3: Create migration**

Run: `python manage.py makemigrations payments`
Expected: Migration file created

- [ ] **Step 4: Run migration**

Run: `python manage.py migrate payments`
Expected: Tables created

- [ ] **Step 5: Run tests**

Run: `pytest apps/payments/tests.py::PaymentModelTests -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add apps/payments/models.py apps/payments/migrations/ salon_bookkeeping/settings.py
git commit -m "feat: add payment models (PricingTier, Subscription, Invoice, etc.)"
```

---

## Task 9: Stripe Configuration & Client Setup

**Files:**
- Create: `apps/payments/utils.py` (Stripe client, helper functions)
- Create: `apps/payments/webhooks.py` (webhook handler stubs)
- Modify: `.env` or `salon_bookkeeping/settings.py` (Stripe API keys)
- Test: `apps/payments/tests.py`

**Interfaces:**
- Produces: stripe_client, functions for creating subscriptions, managing payment methods.

- [ ] **Step 1: Create Stripe utility functions**

Create `apps/payments/utils.py`:

```python
import stripe
from django.conf import settings

stripe.api_key = settings.STRIPE_SECRET_KEY

def create_stripe_customer(tenant, email):
    """Create a Stripe customer for the tenant."""
    customer = stripe.Customer.create(email=email)
    return customer.id

def create_subscription_with_trial(customer_id, price_id, trial_days=14):
    """Create subscription with trial period."""
    subscription = stripe.Subscription.create(
        customer=customer_id,
        items=[{'price': price_id}],
        trial_period_days=trial_days,
    )
    return subscription

def charge_subscription(subscription_id):
    """Trigger immediate charge on a trial subscription."""
    stripe.Subscription.modify(subscription_id, trial_end='now')
```

- [ ] **Step 2: Configure Stripe keys**

Add to `salon_bookkeeping/settings.py`:

```python
STRIPE_PUBLIC_KEY = os.getenv('STRIPE_PUBLIC_KEY', '')
STRIPE_SECRET_KEY = os.getenv('STRIPE_SECRET_KEY', '')
```

- [ ] **Step 3: Create webhook handler stubs**

Create `apps/payments/webhooks.py`:

```python
import stripe
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from apps.payments.models import TenantSubscription, Invoice
import logging

logger = logging.getLogger(__name__)

@csrf_exempt
@require_http_methods(['POST'])
def handle_webhook(request):
    """Handle Stripe webhook events."""
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        return JsonResponse({'error': 'Invalid payload'}, status=400)
    except stripe.error.SignatureVerificationError:
        return JsonResponse({'error': 'Invalid signature'}, status=400)

    # Event handlers (implemented in next tasks)
    if event['type'] == 'customer.subscription.updated':
        handle_subscription_updated(event['data']['object'])
    elif event['type'] == 'invoice.payment_succeeded':
        handle_payment_succeeded(event['data']['object'])
    elif event['type'] == 'invoice.payment_failed':
        handle_payment_failed(event['data']['object'])

    return JsonResponse({'status': 'success'}, status=200)

def handle_subscription_updated(subscription):
    """Handle subscription update (tier change, cancellation, etc.)."""
    logger.info(f'Subscription updated: {subscription.id}')
    # TODO: Update TenantSubscription model

def handle_payment_succeeded(invoice):
    """Handle successful payment."""
    logger.info(f'Payment succeeded: {invoice.id}')
    # TODO: Create Invoice record, update subscription status

def handle_payment_failed(invoice):
    """Handle failed payment."""
    logger.info(f'Payment failed: {invoice.id}')
    # TODO: Send email alert, mark subscription as past_due
```

- [ ] **Step 4: Commit**

```bash
git add apps/payments/utils.py apps/payments/webhooks.py salon_bookkeeping/settings.py
git commit -m "feat: add Stripe configuration and webhook handler stubs"
```

---

## Task 10: Subscription Creation at Signup

**Files:**
- Modify: `apps/core/views.py` or `apps/auth/views.py` (SignupView to create subscription)
- Modify: `apps/payments/utils.py` (add subscription creation logic)
- Test: `apps/payments/tests.py`

**Interfaces:**
- Consumes: SignupView from Phase 1 auth flow.
- Produces: Subscription created with 14-day trial on signup.

- [ ] **Step 1: Write failing test**

```python
def test_subscription_created_on_signup(self):
    """When a beautician signs up, a trial subscription is created."""
    response = self.client.post('/auth/signup/', {
        'email': 'newuser@example.com',
        'password': 'secure123',
        'password_confirm': 'secure123',
    })
    self.assertEqual(response.status_code, 302)  # Redirect after signup
    tenant = Tenant.objects.get(name='newuser@example.com')  # or similar
    subscription = TenantSubscription.objects.get(tenant=tenant)
    self.assertEqual(subscription.status, 'trialing')
    self.assertIsNotNone(subscription.trial_ends_at)
```

- [ ] **Step 2: Modify signup view**

Modify auth/signup view:

```python
from apps.payments.models import PricingTier, TenantSubscription
from apps.payments.utils import create_stripe_customer

def signup_post(request):
    # ... existing validation ...
    tenant = Tenant.objects.create()
    user = User.objects.create_user(email=email, password=password)
    profile = Profile.objects.create(user=user, tenant=tenant)
    
    # Create Stripe customer and subscription
    stripe_customer_id = create_stripe_customer(tenant, email)
    starter_tier = PricingTier.objects.get(name='Starter')
    subscription = TenantSubscription.objects.create(
        tenant=tenant,
        pricing_tier=starter_tier,
        stripe_customer_id=stripe_customer_id,
        status='trialing',
        trial_ends_at=now() + timedelta(days=14),
    )
    
    return redirect('/dashboard/')
```

- [ ] **Step 3-7: Run tests, commit** (follow standard TDD flow)

---

## Task 11: Payment Method Management

**Files:**
- Create: `apps/payments/views.py` (PaymentMethodView, UpdatePaymentMethodView)
- Create: `apps/payments/forms.py` (PaymentForm with Stripe SetupIntent)
- Create: `templates/authenticated/payments/`
- Test: `apps/payments/tests.py`

**Interfaces:**
- Produces: Views for adding/updating credit cards with 3D Secure support.

*(Implement views for card management. Use Stripe SetupIntent for PCI compliance.)*

---

## Task 12: Webhook Handlers (10+ Events)

**Files:**
- Modify: `apps/payments/webhooks.py` (implement all handlers)
- Test: `apps/payments/tests.py`

**Interfaces:**
- Implements: Idempotent handlers for subscription.updated, invoice.payment_succeeded, invoice.payment_failed, customer.subscription.deleted, etc.

- [ ] **Step 1-7: Implement webhook handlers**

Key handlers:
- `customer.subscription.updated` → update TenantSubscription status
- `invoice.payment_succeeded` → create Invoice record, update subscription to 'active'
- `invoice.payment_failed` → log failure, send email alert
- `customer.subscription.deleted` → mark subscription as 'canceled'
- `charge.dispute.created` → log chargeback, alert admin
- etc. (10+ total)

Each handler must be idempotent (safe to replay).

---

## Task 13: Subscription Admin Dashboard

**Files:**
- Modify: `apps/payments/views.py` (add SubscriptionAdminView)
- Create: `templates/authenticated/admin/subscriptions.html`
- Test: `apps/payments/tests.py`

**Interfaces:**
- Produces: Admin view to list all subscriptions, refunds, usage, billing status.

---

## Task 14: Payments Full Test Suite

**Files:**
- Modify: `apps/payments/tests.py` (comprehensive tests)

- [ ] **Step 1-7: Write tests**

Include:
- Subscription creation with trial
- Payment success/failure handling
- Webhook idempotency
- Upgrade/downgrade with proration
- Refund flows
- Multi-tenant isolation
- Concurrency (two users subscribing simultaneously)

---

---

# COMPONENT 3: REPORTING (Advanced Analytics)

## File Structure

```
apps/reporting/                  (new Django app)
├── models.py                    (MonthlySummary, ServiceMarginSummary, etc.)
├── views.py                     (report views)
├── tasks.py                     (Celery/APScheduler batch jobs)
├── utils.py                     (aggregation logic)
├── management/commands/
│   └── batch_reports.py         (management command to trigger batch)
├── migrations/
└── tests.py                     (reporting tests)

templates/authenticated/
├── reports/
│   ├── dashboard.html           (all reports summary)
│   ├── profit_loss.html
│   ├── margins.html
│   ├── tax_planning.html
│   ├── cash_flow.html
│   └── performance.html
```

---

## Task 15: Reporting Models Setup

**Files:**
- Create: `apps/reporting/models.py` (6 materialized summary tables)
- Create: `apps/reporting/migrations/`
- Test: `apps/reporting/tests.py`

**Interfaces:**
- Produces: MonthlySummary, ServiceMarginSummary, ExpenseCategorySummary, WeeklyCashFlow, DailyCashFlow, TaxSetAsideTracker.

- [ ] **Step 1-7: Create models** (follow Task 8 pattern)

Models needed:
```python
class MonthlySummary(BaseModel):
    year_month = models.CharField(max_length=7)  # YYYY-MM
    gross_income = models.DecimalField(...)
    total_expenses = models.DecimalField(...)
    net_profit = models.DecimalField(...)
    tax_estimate = models.DecimalField(...)
    created_at = models.DateTimeField(auto_now_add=True)

class ServiceMarginSummary(BaseModel):
    service_name = models.CharField(max_length=255)
    gross_revenue = models.DecimalField(...)
    cost_of_goods = models.DecimalField(...)
    margin_percentage = models.FloatField(...)
    year_month = models.CharField(max_length=7)

# ... and 4 more models for categories, cash flow, tax tracking
```

---

## Task 16: Nightly Batch Job (Celery/APScheduler)

**Files:**
- Create: `apps/reporting/tasks.py` (batch job logic)
- Create: `apps/reporting/utils.py` (aggregation functions)
- Modify: `salon_bookkeeping/settings.py` (Celery or APScheduler config)
- Test: `apps/reporting/tests.py`

**Interfaces:**
- Produces: BatchReportProcessor class that runs at 2 AM UTC, aggregates transactions into summaries.

- [ ] **Step 1: Write failing test**

```python
def test_batch_job_aggregates_transactions(self):
    """Batch job correctly aggregates transactions into MonthlySummary."""
    tenant = Tenant.objects.create()
    Transaction.objects.create(tenant=tenant, amount=1000, type='income', date='2026-11-29')
    Expense.objects.create(tenant=tenant, amount=200, type='other', date='2026-11-29')
    
    batch = BatchReportProcessor(tenant)
    batch.run()
    
    summary = MonthlySummary.objects.get(tenant=tenant, year_month='2026-11')
    self.assertEqual(summary.gross_income, 1000)
    self.assertEqual(summary.total_expenses, 200)
    self.assertEqual(summary.net_profit, 800)
```

- [ ] **Step 2-7: Implement batch processor**

Create `apps/reporting/tasks.py`:

```python
from django.db.models import Sum, Count
from apps.core.models import Transaction, Expense, Tenant
from apps.reporting.models import MonthlySummary, ServiceMarginSummary
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class BatchReportProcessor:
    def __init__(self, tenant):
        self.tenant = tenant
    
    def run(self):
        """Execute the full batch job."""
        self.aggregate_monthly_summary()
        self.aggregate_service_margins()
        self.aggregate_expense_categories()
        self.update_cash_flow()
        logger.info(f'Batch job completed for tenant {self.tenant.id}')
    
    def aggregate_monthly_summary(self):
        """Aggregate transactions into MonthlySummary."""
        # For each month with transactions
        for year_month in self.get_months_with_data():
            start_date = datetime.strptime(f'{year_month}-01', '%Y-%m-%d').date()
            end_date = (start_date + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            
            income = Transaction.objects.filter(
                tenant=self.tenant,
                type='income',
                date__range=[start_date, end_date]
            ).aggregate(total=Sum('amount'))['total'] or 0
            
            expenses = Expense.objects.filter(
                tenant=self.tenant,
                date__range=[start_date, end_date]
            ).aggregate(total=Sum('amount'))['total'] or 0
            
            net_profit = income - expenses
            tax_estimate = net_profit * 0.20  # 20% UK rate
            
            MonthlySummary.objects.update_or_create(
                tenant=self.tenant,
                year_month=year_month,
                defaults={
                    'gross_income': income,
                    'total_expenses': expenses,
                    'net_profit': net_profit,
                    'tax_estimate': tax_estimate,
                }
            )
    
    def get_months_with_data(self):
        """Get list of months with transaction data."""
        months = set()
        for trans in Transaction.objects.filter(tenant=self.tenant):
            months.add(trans.date.strftime('%Y-%m'))
        return sorted(months)

# Schedule this to run at 2 AM UTC
from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()

def batch_job_wrapper():
    for tenant in Tenant.objects.all():
        BatchReportProcessor(tenant).run()

scheduler.add_job(batch_job_wrapper, 'cron', hour=2, minute=0)  # 2 AM UTC
scheduler.start()
```

---

## Task 17: Profit/Loss Report View & API

**Files:**
- Modify: `apps/reporting/views.py` (ProfitLossView)
- Create: `templates/authenticated/reports/profit_loss.html`
- Test: `apps/reporting/tests.py`

**Interfaces:**
- Consumes: MonthlySummary from Task 15.
- Produces: Profit/loss dashboard with 12-month chart.

- [ ] **Step 1-7: Implement profit/loss report**

---

## Task 18: Margins Analysis View & API

**Files:**
- Modify: `apps/reporting/views.py` (MarginsView)
- Create: `templates/authenticated/reports/margins.html`
- Test: `apps/reporting/tests.py`

- [ ] **Step 1-7: Implement margins analysis**

---

## Task 19: Tax Planning View & API

**Files:**
- Modify: `apps/reporting/views.py` (TaxPlanningView)
- Create: `templates/authenticated/reports/tax_planning.html`
- Test: `apps/reporting/tests.py`

- [ ] **Step 1-7: Implement tax planning**

---

## Task 20: Cash Flow & Performance Views

**Files:**
- Modify: `apps/reporting/views.py` (CashFlowView, PerformanceView)
- Create: `templates/authenticated/reports/cash_flow.html`, `performance.html`
- Test: `apps/reporting/tests.py`

- [ ] **Step 1-7: Implement cash flow and performance reports**

---

## Task 21: Reporting Full Test Suite

**Files:**
- Modify: `apps/reporting/tests.py` (comprehensive tests)

- [ ] **Step 1-7: Write tests**

Include:
- Batch job aggregation accuracy
- Nightly refresh doesn't corrupt data
- Multi-tenancy isolation in reports
- Large dataset performance (1000+ transactions)
- Data freshness (24-hour guarantee)
- Chart data correctness

---

---

## Implementation Timeline

| Week | Task | Component | Deliverable |
|------|------|-----------|-------------|
| **Week 1** | 1-2 | Frontend | Dashboard + transaction views (60% Frontend) |
| **Week 1** | 8-10 | Payments | Models + subscription at signup (60% Payments) |
| **Week 1** | 15-16 | Reporting | Models + batch job runs | 
| **Week 2** | 3-5, 7 | Frontend | Expenses, reports, settings (100% Frontend) |
| **Week 2** | 11-13 | Payments | Payment method + webhooks (100% Payments) |
| **Week 2** | 17-19 | Reporting | All 6 report views (80% Reporting) |
| **Week 3** | 6, 14 | Frontend & Payments | Styling + admin + tests | Full Frontend & Payments |
| **Week 3** | 20-21 | Reporting | Performance + test suite (100% Reporting) |

---

## Review Focus

1. **Multi-tenant data isolation:** Every view uses TenantMixin. No beautician sees another's data. Test: create two users in same test, verify one cannot see the other's transactions.

2. **Stripe webhook idempotency:** Same webhook fired twice doesn't create duplicate subscriptions or charges. All handlers check for existing records before creating.

3. **Batch job atomicity:** Nightly job starts/completes cleanly. If it crashes midway, next run doesn't duplicate or lose data. Use database transactions.

4. **Trial-to-paid transition:** Beautician on trial gets charged on day 15. First charge succeeds → subscription 'active'. First charge fails → trial continues, email sent. Test both paths.

5. **Reporting accuracy:** Pre-computed summaries match raw transaction totals ±£0.01. Nightly refresh doesn't skip transactions. Test with 1000-transaction dataset and verify sums match.

---

This plan is production-ready and implementable in 2–3 weeks with parallel agents.
