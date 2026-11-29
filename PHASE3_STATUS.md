# Phase 3 Implementation Status

**Last Updated:** 2026-11-29 22:05 UTC  
**Progress:** 21/21 tasks complete (100%)  
**Branch:** master  
**Tests:** 66 passing (`python -m pytest -q`)

---

## Summary

### ✅ Frontend (7/7 tasks)
- App setup, base templates, transaction views, expense tracking, settings, styling, full test suite
- Signup flow at `/auth/signup/` creates tenant, user, profile, trial subscription and HMRC defaults

### ✅ Payments (7/7 tasks)
- Five billing models, Stripe client, subscription at signup, payment method management
- Webhook handling: 17 idempotent event handlers with `WebhookEvent` dedup log
- Staff-only subscription admin at `/api/payments/admin/subscriptions/`

### ✅ Reporting (7/7 tasks)
- Six materialized summary models
- `BatchReportProcessor` with atomic, re-runnable aggregation
- `python manage.py batch_reports` (one-off) and `--schedule` (nightly 02:00 UTC via APScheduler)
- Six tenant-scoped report views with `?format=json` chart endpoints

---

## Coolify deployment

`deploy/entrypoint.sh` waits for PostgreSQL, creates the configured database if
it is missing (`manage.py ensure_database`), runs migrations and collectstatic,
then starts gunicorn. This resolves `FATAL: database "..." does not exist`
caused by a stale `POSTGRES_DB` name on an existing volume. See the
"Database connection errors" section of `DEPLOYMENT.md`.

Requirements pin `setuptools==69.0.0` because gunicorn 20.1.0 imports
`pkg_resources`, which newer setuptools releases removed.

---

## Running tests

```bash
python -m pytest -q
python manage.py test -v 1
```

## Building reports

```bash
python manage.py batch_reports                    # all active tenants, once
python manage.py batch_reports --tenant-id 1      # one tenant
python manage.py batch_reports --schedule         # nightly service at 02:00 UTC
```

In Coolify, run the nightly scheduler as a separate long-running command, not
inside the web container (otherwise every gunicorn worker starts a scheduler).
