# organizations/serializers.py
from rest_framework import serializers
from .models import Organization

class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = '__all__'
        read_only_fields = ['organization_id', 'user', 'created_at', 'updated_at']

    def validate(self, data):
        # Add any custom validation here
        if 'name' in data and len(data['name'].strip()) < 2:
            raise serializers.ValidationError({
                "name": "Organization name must be at least 2 characters long."
            })
        return data