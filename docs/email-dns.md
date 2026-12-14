# Email DNS — beautybookedup.co.uk (global_test.md #7)

Sending domain: `beautybookedup.co.uk` (`DEFAULT_FROM_EMAIL` in
`config/settings.py` — update there if it ever changes). Publish these
at the DNS host for beautybookedup.co.uk. The `<provider>` parts come
from your SMTP provider's dashboard — copy them exactly.

## SPF (name: `@`)

```
v=spf1 include:<provider-spf-include> ~all
```

Provider examples (use the one matching your `EMAIL_HOST`):
SendGrid `include:sendgrid.net` · Mailgun `include:mailgun.org` ·
Amazon SES `include:amazonses.com` · Resend `include:amazonses.com`.
One SPF record only — merge includes if more than one sender exists.

## DKIM (name: `<selector>._domainkey`)

Create the selector in your provider (e.g. `google` / `s1` / `resend`),
then publish exactly the CNAME/TXT it gives you, typically:

```
<selector>._domainkey.beautybookedup.co.uk.  CNAME  <selector>._domainkey.<provider>. …
```

## DMARC (name: `_dmarc`)

Start in monitoring mode, read reports for 2–4 weeks, then tighten:

```
_dmarc.beautybookedup.co.uk.  TXT  v=DMARC1; p=none; rua=mailto:dmarc@beautybookedup.co.uk; fo=1
```

Then `p=quarantine; pct=25` → `pct=100` → `p=reject`. Never jump
straight to reject — legitimate mail breaks silently.

## Verify

1. `python manage.py send_test_email you@example.com`
2. Received message → "Show original" → SPF, DKIM, DMARC must all read
   `PASS`, with the `From:` domain aligned to the DKIM `d=` domain.

## Bounces / suppressions

Transactional mail only (sign-up confirmation, password reset). For
hard-bounce suppression: enable your provider's bounce webhook and
record bounced addresses (e.g. deactivate those accounts / blocklist);
`DailyMailCap` already stops the app mailing at volume. Provider-side
setup is account work — the in-app check is a small follow-up.
