FROM python:3.11-slim

# Cache buster - 2026-11-29 19:35:00Z
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    postgresql-client \
    libpq-dev \
    gcc \
    build-essential \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Force fresh install of setuptools (required by gunicorn)
RUN pip install --no-cache-dir --upgrade pip wheel
RUN pip uninstall setuptools -y || true
RUN pip install --no-cache-dir --force-reinstall setuptools==69.0.0

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project
COPY . .

# Collect static files as root
RUN mkdir -p staticfiles && python manage.py collectstatic --noinput --clear || true

# Create non-root user and set permissions
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Expose port
EXPOSE 8000

# Run app
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "4", "--timeout", "120"]
