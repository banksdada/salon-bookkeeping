from rest_framework import serializers
from apps.salon.models import Appointment, Client, Service, Transaction, HMRCCategory


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = ["id", "name", "phone", "email"]


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ["id", "name", "duration_minutes", "price"]


class AppointmentSerializer(serializers.ModelSerializer):
    client = ClientSerializer(read_only=True)
    client_id = serializers.IntegerField(write_only=True)
    service = ServiceSerializer(read_only=True)
    service_id = serializers.IntegerField(write_only=True)
    beautician_name = serializers.CharField(source="beautician.username", read_only=True)
    beautician_id = serializers.IntegerField(write_only=True)
    end_time = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = ["id", "client", "client_id", "service", "service_id", "beautician_id", "beautician_name", "start_time", "end_time", "status", "notes"]

    def get_end_time(self, obj):
        return obj.end_time


class TransactionSerializer(serializers.ModelSerializer):
    beautician_name = serializers.CharField(source='beautician.get_full_name', read_only=True)

    class Meta:
        model = Transaction
        fields = ['id', 'beautician', 'beautician_name', 'transaction_type', 'category',
                  'amount', 'description', 'date', 'payment_method', 'metadata', 'created_at']
        read_only_fields = ['id', 'created_at', 'beautician_name']


class HMRCCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = HMRCCategory
        fields = ['id', 'name', 'description']
