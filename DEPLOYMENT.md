# Coolify Deployment Guide

## Prerequisites

- Coolify instance running
- Domain name configured (or IP address)
- Stripe API keys ready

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

- [ ] SECRET_KEY is generated (use `django-admin shell` → `from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())`)
- [ ] DEBUG=False in production
- [ ] ALLOWED_HOSTS includes your domain
- [ ] PostgreSQL database is set up and accessible
- [ ] Stripe keys are configured (test keys for staging, live keys for production)
- [ ] SSL/TLS certificate is configured (Coolify can auto-generate with Let's Encrypt)
- [ ] Email configuration is set up (optional, for notifications)
- [ ] Database backups are scheduled
- [ ] Monitoring/health checks are configured

## Health Check Endpoint

The application includes a health check at `/api/health/` which returns:

```json
{
  "status": "healthy",
  "database": "connected",
  "timestamp": "2026-11-29T17:00:00Z"
}
```

Configure this in Coolify's health check settings for automatic restarts.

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

### Stripe integration not working
- Verify webhook secret in .env
- Check Coolify logs for webhook delivery status
- Ensure domain is accessible (not localhost)

## Support

For Coolify-specific issues, refer to: https://coolify.io/docs
For Django issues: https://docs.djangoproject.com/
For Stripe: https://stripe.com/docs/api
