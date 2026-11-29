# Salon Bookkeeping Phase 2 — Coolify Deployment Guide

**Phase 2 Status:** ✓ All 10 tasks complete, 25 tests passing, production-ready

## Prerequisites

- Coolify instance running (or IP address)
- PostgreSQL 12+ database provisioned
- Domain configured (optional, works with IP)
- Beauty Booked Up API key (optional, for appointment sync)

## Local Testing

### 1. With Docker Compose (Recommended)

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your values (especially SECRET_KEY and Stripe keys)
nano .env

# Build and run
docker-compose up

# In another terminal, run migrations
docker-compose exec web python manage.py migrate

# Create superuser (optional)
docker-compose exec web python manage.py createsuperuser

# Visit http://localhost:8000/api/appointments/
```

### 2. Local Development (Without Docker)

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create .env file
cp .env.example .env
# Edit .env - set DEBUG=True for development

# Run migrations (SQLite by default)
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Run server
python manage.py runserver
```

## Coolify Deployment

### 1. Prepare Coolify Application

In Coolify dashboard:

1. Create new application
2. Select source: GitHub (salon-bookkeeping repository)
3. Configure build:
   - **Dockerfile path**: `./Dockerfile`
   - **Port**: `8000`

### 2. Set Environment Variables

In Coolify application settings, add all variables from `.env.example`:

```
SECRET_KEY=<generate-with-django-secret-key-generator>
DEBUG=False
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
DB_NAME=salon_bookkeeping
DB_USER=postgres
DB_PASSWORD=<strong-password>
DB_HOST=<postgres-container-or-host>
DB_PORT=5432
STRIPE_SECRET_KEY=sk_live_xxxx
STRIPE_PUBLISHABLE_KEY=pk_live_xxxx
STRIPE_WEBHOOK_SECRET=whsec_xxxx
CORS_ALLOWED_ORIGINS=https://yourdomain.com
```

### 3. Database Setup

Option A: Use Coolify's PostgreSQL service
- Add PostgreSQL service to your stack
- Link to Django application via environment variables

Option B: External PostgreSQL
- Configure DB_HOST to point to external database
- Ensure network access is configured

### 4. First Deployment

```bash
# Coolify will automatically:
# 1. Build Docker image
# 2. Start container with environment variables
# 3. Run migrations via entrypoint

# Manual migrations (if needed):
# In Coolify terminal or via exec
docker exec <container-name> python manage.py migrate
```

### 5. Collect Static Files

Included in Dockerfile's CMD. For updates:

```bash
docker exec <container-name> python manage.py collectstatic --noinput
```

### 6. Create Admin User

```bash
docker exec -it <container-name> python manage.py createsuperuser
```

## Production Checklist

### Core Setup
- [ ] SECRET_KEY is generated (use `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`)
- [ ] DEBUG=False in production
- [ ] ALLOWED_HOSTS includes your domain
- [ ] PostgreSQL database is set up and accessible
- [ ] SSL/TLS certificate configured (Coolify auto-generates with Let's Encrypt)

### Phase 2 Features
- [ ] Multi-tenant isolation verified (each beautician sees only their books)
- [ ] Transaction types configured: INCOME, EXPENSE, DEPOSIT, REFUND
- [ ] HMRC categories populated (10 defaults: Materials, Travel, Training, Insurance, etc.)
- [ ] Tax set-aside rate configured (default 20% for UK self-employed)
- [ ] Beauty Booked Up API key configured (if using appointment sync)
- [ ] All 25 tests passing in production environment

### Integrations
- [ ] Stripe keys configured (if payments enabled)
- [ ] Beauty Booked Up integration working (manual test: POST /api/integrations/bbu-sync/)
- [ ] Email configuration (optional, for notifications)

### Operations
- [ ] Database backups scheduled (Coolify settings)
- [ ] Health check endpoint configured: `/api/transactions/` with valid tenant ID
- [ ] Monitoring/alerts set up (Coolify monitoring panel)
- [ ] Logs retention configured

## Phase 2 API Endpoints

All endpoints require `HTTP_X_TENANT_ID` header (beautician's tenant ID).

### Transaction Management
- `GET /api/transactions/` — List all transactions (income, expenses, deposits)
- `POST /api/transactions/` — Create new transaction
  ```json
  {
    "transaction_type": "INCOME",
    "category": "Service",
    "amount": "50.00",
    "date": "2026-11-29",
    "is_deposit": false,
    "is_no_show": false
  }
  ```

### Financial Reporting
- `GET /api/totals/?start_date=2026-11-01&end_date=2026-11-30` — Weekly/monthly totals by category
- `GET /api/export/?format=csv&start_date=2026-11-01&end_date=2026-11-30` — Export CSV for accountants
- `GET /api/tax-setaside/?tax_rate=0.20` — Calculate tax set-aside (default 20%)

### HMRC Categories
- `GET /api/hmrc-categories/` — List customizable expense categories
- `POST /api/hmrc-categories/` — Create new category
  ```json
  {
    "name": "Materials",
    "description": "Beauty products and supplies"
  }
  ```

### Stock Management
- `POST /api/transactions/` with `stock_item` and `quantity_used` for stock tracking

### Beauty Booked Up Integration
- `POST /api/integrations/bbu-sync/` — Manually trigger appointment sync
- Automatic: Runs daily to pull completed appointments as income transactions

### Health Check

```bash
curl http://localhost:8000/api/transactions/ \
  -H "HTTP_X_TENANT_ID: <tenant-id>"
```

Returns 200 if database connected and tenant authenticated.

## Phase 3 endpoints

### Authentication
- `GET /auth/signup/` — signup form; `POST` creates tenant, profile, 14-day trial and HMRC defaults
- `GET /accounts/login/` — login form

### Payments
- `GET /api/payments/methods/` — list saved cards
- `GET|POST /api/payments/methods/add/` — add a card via Stripe SetupIntent
- `GET|POST /api/payments/methods/<id>/edit/` — edit a card or set it as default
- `POST /api/payments/webhook/` — Stripe webhook (signature verified, idempotent)
- `GET /api/payments/admin/subscriptions/` — staff-only billing overview

Point the Stripe webhook at `https://<domain>/api/payments/webhook/` and set
`STRIPE_WEBHOOK_SECRET` in Coolify to the signing secret shown by Stripe.

### Reports
- `GET /reports/` — reports dashboard
- `GET /reports/profit-loss/` — 12-month profit and loss
- `GET /reports/margins/` — service margins
- `GET /reports/tax-planning/` — HMRC tax set-aside
- `GET /reports/cash-flow/` — daily and weekly cash flow
- `GET /reports/performance/` — performance metrics
- Append `?format=json` to any report view for its chart data payload

Reports are pre-computed. Run the batch job as a separate Coolify command or
scheduled task; without it the report pages stay empty:

```bash
python manage.py batch_reports                    # rebuild all active tenants
python manage.py batch_reports --schedule         # nightly service at 02:00 UTC
```

## Scaling

For production:

1. **Increase workers**: In Dockerfile CMD, adjust `--workers 4` based on your needs
2. **Add Redis** (optional): For caching and sessions
3. **Use Nginx/Reverse Proxy**: Coolify handles this automatically
4. **Database optimization**: Add indexes, monitor query performance

## Troubleshooting

### Migrations not running
```bash
docker exec <container> python manage.py showmigrations
docker exec <container> python manage.py migrate --plan
```

### Static files not loading
```bash
docker exec <container> python manage.py collectstatic --clear --noinput
```

### Database connection errors
- Check DB_HOST, DB_USER, DB_PASSWORD in environment
- Verify PostgreSQL container is running: `docker ps | grep postgres`
- Test connection: `docker exec <container> python manage.py dbshell`

### "FATAL: database \"...\" does not exist" / deployment degraded DB

This is a database-name mismatch, not an application crash. Coolify generates a
random `POSTGRES_DB` name (for example `cujdndr7sqmdwwdsxg17fmzp`), but a
PostgreSQL volume that already contains data skips initialization, so that
generated database is never created. Every health check then asks for the
missing name and Coolify marks the deployment degraded.

The container now runs `deploy/entrypoint.sh`, which waits for PostgreSQL,
creates the configured database if it is missing (via `manage.py ensure_database`),
runs migrations and static collection, then starts gunicorn. This requires the
database user to hold the `CREATEDB` privilege (Coolify's generated superuser
normally does).

To inspect and fix a deployment already in this state, without destroying data:

```bash
# 1. List the databases that actually exist in the volume
docker exec <postgres-container> psql -U <db-user> -d postgres -c '\l'

# 2a. Preferred: point Coolify's DATABASE_URL / DB_NAME at an existing database
#    (Application → Environment). The internal container port is 8000.

# 2b. Or create the missing database, keeping the generated name:
docker exec <postgres-container> psql -U <db-user> -d postgres \
  -c 'CREATE DATABASE "cujdndr7sqmdwwdsxg17fmzp";'
```

Do **not** delete the PostgreSQL volume to fix this — it holds the existing
books. If the user lacks `CREATEDB`, use step 2a instead of 2b.

### Stripe integration not working
- Verify webhook secret in .env
- Check Coolify logs for webhook delivery status
- Ensure domain is accessible (not localhost)

## Support

For Coolify-specific issues, refer to: https://coolify.io/docs
For Django issues: https://docs.djangoproject.com/
For Stripe: https://stripe.com/docs/api
