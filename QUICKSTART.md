# Quick Start

## Run Locally (Easiest)

```bash
# 1. Go to the folder
cd salon-bookkeeping

# 2. Start everything
docker-compose up

# 3. In a new terminal, set up the database
docker-compose exec web python manage.py migrate

# 4. Visit http://localhost:8000/api/appointments/
```

Done. The app is running.

---

## For Coolify Deployment

1. **In Coolify:** Create app → select GitHub repo → set Dockerfile path to `./Dockerfile`

2. **Add these in Coolify settings:**
   ```
   SECRET_KEY=generate-one-or-use-the-one-from-.env
   DEBUG=False
   ALLOWED_HOSTS=yourdomain.com
   DB_HOST=your-postgres-host
   DB_USER=postgres
   DB_PASSWORD=your-password
   DB_NAME=salon_bookkeeping
   ```

3. **Deploy** — done.

---

## Test It Works

```bash
curl http://localhost:8000/api/health/
```

Should return:
```json
{"status": "healthy", "database": "connected"}
```
