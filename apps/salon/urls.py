from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.salon.views import AppointmentViewSet, ClientViewSet, ServiceViewSet, TransactionViewSet, TotalsView

app_name = "salon"

router = DefaultRouter()
router.register(r"appointments", AppointmentViewSet, basename="appointment")
router.register(r"clients", ClientViewSet, basename="client")
router.register(r"services", ServiceViewSet, basename="service")
router.register(r"transactions", TransactionViewSet, basename="transaction")

urlpatterns = [
    path("", include(router.urls)),
    path("api/totals/", TotalsView.as_view(), name="totals"),
]
