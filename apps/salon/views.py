from apps.payments.access import WriteRequiresAccess, FullAccessRequired, tenant_for_user
from rest_framework import viewsets, permissions, views, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from django.http import HttpResponse
from apps.salon.models import Appointment, Client, Service, Transaction, HMRCCategory
from apps.salon.serializers import AppointmentSerializer, ClientSerializer, ServiceSerializer, TransactionSerializer, HMRCCategorySerializer
from apps.salon.services import calculate_totals, calculate_tax_setaside
from apps.salon.exports import export_csv


# The salon is always taken from the logged-in user's profile. The client
# never chooses it, so the X-Tenant-ID header is ignored on purpose.


class TenantScopedMixin:
    """Limit queries to the user's salon and stamp new rows with it."""

    def get_tenant(self):
        tenant = tenant_for_user(self.request.user)
        if tenant is None:
            raise PermissionDenied('Your account is not linked to a salon.')
        return tenant

    def get_queryset(self):
        tenant = tenant_for_user(self.request.user)
        if tenant is None:
            return self.queryset.model.objects.none()
        return self.queryset.model.objects.filter(tenant=tenant)

    def create(self, request, *args, **kwargs):
        # Check the salon before validating the payload.
        self.get_tenant()
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(tenant=self.get_tenant())


class AppointmentViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    serializer_class = AppointmentSerializer
    queryset = Appointment.objects.all()
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]


class ClientViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    serializer_class = ClientSerializer
    queryset = Client.objects.all()
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]


class ServiceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    serializer_class = ServiceSerializer
    queryset = Service.objects.all()
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]


class HMRCCategoryViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    serializer_class = HMRCCategorySerializer
    queryset = HMRCCategory.objects.all()
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]


class TransactionViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    serializer_class = TransactionSerializer
    queryset = Transaction.objects.all()
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]


def _beautician_in_tenant(tenant, beautician_id):
    """Return the team member only if they belong to this salon, else None."""
    from django.contrib.auth.models import User
    return User.objects.filter(id=beautician_id, profile__tenant=tenant).first()


class TotalsView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        beautician_id = request.query_params.get('beautician_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        if not beautician_id or not start_date or not end_date:
            return Response(
                {'error': 'beautician_id, start_date, and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        tenant = tenant_for_user(request.user)
        beautician = _beautician_in_tenant(tenant, beautician_id) if tenant else None
        if beautician is None:
            return Response(
                {'error': 'Beautician not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        totals = calculate_totals(tenant, beautician, start_date, end_date)
        return Response(totals)


class ExportView(views.APIView):
    permission_classes = [permissions.IsAuthenticated, FullAccessRequired]

    def get(self, request):
        beautician_id = request.query_params.get('beautician_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        if not beautician_id or not start_date or not end_date:
            return Response(
                {'error': 'beautician_id, start_date, and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        tenant = tenant_for_user(request.user)
        beautician = _beautician_in_tenant(tenant, beautician_id) if tenant else None
        if beautician is None:
            return Response(
                {'error': 'Beautician not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        csv_bytes = export_csv(tenant, beautician, start_date, end_date)
        response = HttpResponse(csv_bytes, content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="transactions_{start_date}_{end_date}.csv"'
        return response


class TaxSetAsideView(views.APIView):
    permission_classes = [permissions.IsAuthenticated, FullAccessRequired]

    def get(self, request):
        beautician_id = request.query_params.get('beautician_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        tax_rate = float(request.query_params.get('tax_rate', 0.20))

        if not beautician_id or not start_date or not end_date:
            return Response(
                {'error': 'beautician_id, start_date, and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        tenant = tenant_for_user(request.user)
        beautician = _beautician_in_tenant(tenant, beautician_id) if tenant else None
        if beautician is None:
            return Response(
                {'error': 'Beautician not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        setaside = calculate_tax_setaside(tenant, beautician, start_date, end_date, tax_rate)
        return Response(setaside)
