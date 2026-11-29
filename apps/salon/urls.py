from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.salon.views import AppointmentViewSet, ClientViewSet, ServiceViewSet

app_name = "salon"

router = DefaultRouter()
router.register(r"appointments", AppointmentViewSet, basename="appointment")
router.register(r"clients", ClientViewSet, basename="client")
router.register(r"services", ServiceViewSet, basename="service")

urlpatterns = [
    path("", include(router.urls)),
]
