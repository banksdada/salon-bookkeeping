from rest_framework import viewsets, permissions
from apps.salon.models import Appointment, Client, Service
from apps.salon.serializers import AppointmentSerializer, ClientSerializer, ServiceSerializer


class AppointmentViewSet(viewsets.ModelViewSet):
    serializer_class = AppointmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Appointment.objects.filter(tenant__id=self.request.META.get('HTTP_X_TENANT_ID'))

    def perform_create(self, serializer):
        serializer.save(tenant_id=self.request.META.get('HTTP_X_TENANT_ID'))


class ClientViewSet(viewsets.ModelViewSet):
    serializer_class = ClientSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Client.objects.filter(tenant__id=self.request.META.get('HTTP_X_TENANT_ID'))

    def perform_create(self, serializer):
        serializer.save(tenant_id=self.request.META.get('HTTP_X_TENANT_ID'))


class ServiceViewSet(viewsets.ModelViewSet):
    serializer_class = ServiceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Service.objects.filter(tenant__id=self.request.META.get('HTTP_X_TENANT_ID'))

    def perform_create(self, serializer):
        serializer.save(tenant_id=self.request.META.get('HTTP_X_TENANT_ID'))
