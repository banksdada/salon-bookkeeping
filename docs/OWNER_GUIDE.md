# Beauty Booked Up Bookkeeping: Owner Guide

This guide explains how the bookkeeping app works, how to get into the owner tools, and what is still to do. It contains no passwords. Ask for those separately.

## What the app is

A bookkeeping app for beauticians. Each salon has its own separate set of records (income, expenses, tax set-aside and reports). Salons can't see each other's data.

## How salons sign up

- Anyone can sign up at `/auth/signup/`. It asks for the business name, email and a password (at least 8 characters).
- After signing up, the salon gets a confirmation email. The link in it activates the account and must be opened before logging in.
- Every new salon gets a **7-day free trial**. The first charge is on day 8.
- Sign-up has protection against automated sign-ups: a hidden field that only bots fill in, a short minimum wait before the form can be submitted, and limits on how many attempts one address or email can make each hour.
- Stripe is in **test mode**. No real money is taken yet.

## Passwords

- Salons can reset a forgotten password from the login page ("Forgot your password?"). The reset link is sent by email and works once.

## Invite codes (optional)

- By default, sign-up is open and no code is needed.
- To make sign-up invite-only again, set `SIGNUP_INVITE_REQUIRED` to `true` in Coolify and redeploy. Codes are then checked against `SIGNUP_INVITE_CODES`, a comma-separated list in Coolify.
- If `SIGNUP_INVITE_REQUIRED` is `true` and `SIGNUP_INVITE_CODES` is empty, nobody can sign up.

## Email

- Emails are sent through the mail account `noreply@beautybookedup.co.uk` on ecowebhosting.
- The settings are in Coolify: `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_SSL`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` and `DEFAULT_FROM_EMAIL`. Port 465 uses `EMAIL_USE_SSL=true`.
- If a salon says it didn't get its confirmation email, check the spam folder first. Then check the container logs in Coolify for "Could not send confirmation email".

## What happens when the trial ends

- The salon can still log in, see its dashboard, see the last 30 days of records and reach the billing page.
- It can't add or change records, open reports, download exports or use the tax planning page.
- A banner asks the salon to add a card and subscribe.

## Getting into the owner tools

Owner accounts are made on the server, not through a public sign-up page.

1. In Coolify, open a terminal in the running app container.
2. Run `python manage.py createsuperuser` and enter the owner's email as the username, with a long, unique password.
3. Log in at `/accounts/login/`. If the dashboard says "User profile not found", link the account to a salon by running the command in the "Linking an owner to a salon" section below.
4. To see every salon's subscription, open `/api/payments/admin/subscriptions/`.

The Django admin is at `/admin/`. It doesn't need a salon link.

### Linking an owner to a salon

Run this in the container terminal, replacing the username and salon name if needed:

```
python manage.py shell -c "
from django.contrib.auth.models import User
from apps.tenants.models import Tenant
from apps.core.models import Profile
u = User.objects.get(username='owner@example.com')
t, _ = Tenant.objects.get_or_create(slug='bbu-admin', defaults={'name': 'Beauty Booked Up (admin)'})
Profile.objects.get_or_create(user=u, defaults={'tenant': t})
print('linked', u.username, 'to', t.name)
"
```

## Before going live with real payments

1. Put the live Stripe secret key, publishable key and webhook secret into Coolify.
2. Create a live webhook endpoint in Stripe and use its signing secret.
3. Replace the placeholder Full Chair price IDs with the live Stripe price IDs. Until this is done, new sign-ups use placeholder IDs and billing won't work for them.
4. Run one full cycle in test mode first: sign up, the trial, a successful charge and a failed charge.

## Known issues

- **Salon data isolation:** fixed. Each salon's records now come from the logged-in user's salon, not from a request header.
- **Failed payments during the trial:** a failed card payment is meant to keep the trial running and email the owner. This is being finished.
- **Dashboard totals:** the dashboard totals currently cover all time, not just this month.
- **Trial reminders:** emails reminding salons before the trial ends are not set up yet.
- **No two-factor sign-in:** use a strong password for owner accounts until this is added.

## Support

Questions about the app go to Bankole.
