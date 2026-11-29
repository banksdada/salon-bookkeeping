from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.salon.views import AppointmentViewSet, ClientViewSet, ServiceViewSet, TransactionViewSet, TotalsView, ExportView, HMRCCategoryViewSet, TaxSetAsideView

app_name = "salon"

router = DefaultRouter()
router.register(r"appointments", AppointmentViewSet, basename="appointment")
router.register(r"clients", ClientViewSet, basename="client")
router.register(r"services", ServiceViewSet, basename="service")
router.register(r"transactions", TransactionViewSet, basename="transaction")
router.register(r"hmrc-categories", HMRCCategoryViewSet, basename="hmrc-category")

urlpatterns = [
    path("", include(router.urls)),
    path("api/totals/", TotalsView.as_view(), name="totals"),
    path("api/export/", ExportView.as_view(), name="export"),
    path("api/tax-setaside/", TaxSetAsideView.as_view(), name="tax-setaside"),
]
