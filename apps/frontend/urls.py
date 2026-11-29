from django.urls import path
from apps.frontend.views import DashboardView

app_name = 'frontend'

urlpatterns = [
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
]
