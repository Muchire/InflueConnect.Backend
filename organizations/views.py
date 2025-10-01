# organizations/views.py
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Organization
from .serializers import OrganizationSerializer

class OrganizationViewSet(viewsets.ModelViewSet):
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Only allow users to see their own organization profile
        return Organization.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # Check if user already has an organization profile
        if hasattr(self.request.user, 'organization_profile'):
            raise serializers.ValidationError(
                {"error": "Organization profile already exists for this user."}
            )
        # Automatically link the organization to the logged-in user
        serializer.save(user=self.request.user)

    @action(detail=False, methods=['get'])
    def me(self, request):
        """
        Get the current user's organization profile
        Endpoint: GET /api/organizations/me/
        """
        try:
            organization = Organization.objects.get(user=request.user)
            serializer = self.get_serializer(organization)
            return Response(serializer.data)
        except Organization.DoesNotExist:
            return Response(
                {"detail": "Organization profile not found. Please complete your profile."},
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=False, methods=['get'])
    def check_profile(self, request):
        """
        Check if the current user has an organization profile
        Endpoint: GET /api/organizations/check_profile/
        Returns: {"has_profile": true/false, "profile_complete": true/false}
        """
        try:
            organization = Organization.objects.get(user=request.user)
            # Check if profile is complete (has required fields filled)
            profile_complete = bool(
                organization.name and 
                organization.country and 
                organization.sector
            )
            return Response({
                "has_profile": True,
                "profile_complete": profile_complete,
                "organization_id": organization.id
            })
        except Organization.DoesNotExist:
            return Response({
                "has_profile": False,
                "profile_complete": False
            })