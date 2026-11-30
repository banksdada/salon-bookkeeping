from apps.payments.access import WriteRequiresAccess, FullAccessRequired
from rest_framework import viewsets, permissions, views, status
from rest_framework.response import Response
from django.http import HttpResponse
from apps.salon.models import Appointment, Client, Service, Transaction, HMRCCategory
from apps.salon.serializers import AppointmentSerializer, ClientSerializer, ServiceSerializer, TransactionSerializer, HMRCCategorySerializer
from apps.salon.services import calculate_totals, calculate_tax_setaside
from apps.salon.exports import export_csv


class AppointmentViewSet(viewsets.ModelViewSet):
    serializer_class = AppointmentSerializer
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]

    def get_queryset(self):
        return Appointment.objects.filter(tenant__id=self.request.META.get('HTTP_X_TENANT_ID'))

    def perform_create(self, serializer):
        serializer.save(tenant_id=self.request.META.get('HTTP_X_TENANT_ID'))


class ClientViewSet(viewsets.ModelViewSet):
    serializer_class = ClientSerializer
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]

    def get_queryset(self):
        return Client.objects.filter(tenant__id=self.request.META.get('HTTP_X_TENANT_ID'))

    def perform_create(self, serializer):
        serializer.save(tenant_id=self.request.META.get('HTTP_X_TENANT_ID'))


class ServiceViewSet(viewsets.ModelViewSet):
    serializer_class = ServiceSerializer
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]

    def get_queryset(self):
        return Service.objects.filter(tenant__id=self.request.META.get('HTTP_X_TENANT_ID'))

    def perform_create(self, serializer):
        serializer.save(tenant_id=self.request.META.get('HTTP_X_TENANT_ID'))


class HMRCCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = HMRCCategorySerializer
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]

    def get_queryset(self):
        tenant_id = self.request.META.get('HTTP_X_TENANT_ID')
        return HMRCCategory.objects.filter(tenant__id=tenant_id)

    def perform_create(self, serializer):
        tenant_id = self.request.META.get('HTTP_X_TENANT_ID')
        serializer.save(tenant_id=tenant_id)


class TransactionViewSet(viewsets.ModelViewSet):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated, WriteRequiresAccess]

    def get_queryset(self):
        tenant_id = self.request.META.get('HTTP_X_TENANT_ID')
        return Transaction.objects.filter(tenant__id=tenant_id)

    def perform_create(self, serializer):
        tenant_id = self.request.META.get('HTTP_X_TENANT_ID')
        serializer.save(tenant_id=tenant_id)


class TotalsView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from apps.tenants.models import Tenant
        from django.contrib.auth.models import User

        tenant_id = request.META.get('HTTP_X_TENANT_ID')
        beautician_id = request.query_params.get('beautician_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        if not tenant_id or not beautician_id or not start_date or not end_date:
            return Response(
                {'error': 'tenant_id, beautician_id, start_date, and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            tenant = Tenant.objects.get(id=tenant_id)
            beautician = User.objects.get(id=beautician_id)
            totals = calculate_totals(tenant, beautician, start_date, end_date)
            return Response(totals)
        except (Tenant.DoesNotExist, User.DoesNotExist):
            return Response(
                {'error': 'Tenant or Beautician not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class ExportView(views.APIView):
    permission_classes = [permissions.IsAuthenticated, FullAccessRequired]

    def get(self, request):
        from apps.tenants.models import Tenant
        from django.contrib.auth.models import User

        tenant_id = request.META.get('HTTP_X_TENANT_ID')
        beautician_id = request.query_params.get('beautician_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        if not tenant_id or not beautician_id or not start_date or not end_date:
            return Response(
                {'error': 'beautician_id, start_date, and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            tenant = Tenant.objects.get(id=tenant_id)
            beautician = User.objects.get(id=beautician_id)
            csv_bytes = export_csv(tenant, beautician, start_date, end_date)
            response = HttpResponse(csv_bytes, content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="transactions_{start_date}_{end_date}.csv"'
            return response
        except (Tenant.DoesNotExist, User.DoesNotExist):
            return Response(
                {'error': 'Tenant or Beautician not found'},
                status=status.HTTP_404_NOT_FOUND
            )

class TaxSetAsideView(views.APIView):
    permission_classes = [permissions.IsAuthenticated, FullAccessRequired]
    
    def get(self, request):
        from apps.tenants.models import Tenant
        from django.contrib.auth.models import User
        
        tenant_id = request.META.get('HTTP_X_TENANT_ID')
        beautician_id = request.query_params.get('beautician_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        tax_rate = float(request.query_params.get('tax_rate', 0.20))
        
        if not tenant_id or not beautician_id or not start_date or not end_date:
            return Response(
                {'error': 'beautician_id, start_date, and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            tenant = Tenant.objects.get(id=tenant_id)
            beautician = User.objects.get(id=beautician_id)
            setaside = calculate_tax_setaside(tenant, beautician, start_date, end_date, tax_rate)
            return Response(setaside)
        except (Tenant.DoesNotExist, User.DoesNotExist):
            return Response(
                {'error': 'Tenant or Beautician not found'},
                status=status.HTTP_404_NOT_FOUND
            )
