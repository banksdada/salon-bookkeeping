from django.http import JsonResponse
from django.db import connection
from datetime import datetime

def health_check(request):
    """Health check endpoint for Coolify monitoring."""
    try:
        # Test database connection
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        db_status = 'connected'
    except Exception:
        db_status = 'disconnected'

    return JsonResponse({
        'status': 'healthy' if db_status == 'connected' else 'unhealthy',
        'database': db_status,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    }, status=200 if db_status == 'connected' else 503)
