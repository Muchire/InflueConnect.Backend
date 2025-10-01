# influencers/views.py - UPDATE YOUR VIEWSET
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from .models import Influencer
from .serializers import InfluencerSerializer, InfluencerOneSerializer


class InfluencerCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        # Ensure a user can only have one influencer profile
        if hasattr(request.user, 'influencer_profile'):
            return Response(
                {"error": "Influencer profile already exists."}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = InfluencerSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class InfluencerViewSet(viewsets.ModelViewSet):
    serializer_class = InfluencerOneSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # For list/retrieve, show all influencers (public profiles)
        # For update/delete, only allow own profile
        if self.action in ['update', 'partial_update', 'destroy']:
            return Influencer.objects.filter(user=self.request.user)
        # For browsing/search by organizations
        return Influencer.objects.all()

    def create(self, request):
        """Create influencer profile"""
        if hasattr(request.user, 'influencer_profile'):
            return Response(
                {"error": "Influencer profile already exists."}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = InfluencerSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'], url_path='me')
    def me(self, request):
        """Get current user's influencer profile"""
        try:
            influencer = Influencer.objects.get(user=request.user)
            serializer = self.get_serializer(influencer)
            return Response(serializer.data)
        except Influencer.DoesNotExist:
            return Response(
                {"detail": "Influencer profile not found. Please create your profile first."},
                status=status.HTTP_404_NOT_FOUND
            )


    @action(detail=False, methods=['get'])
    def check_profile(self, request):
        """
        Check if the current user has an influencer profile
        Endpoint: GET /api/influencers/check_profile/
        Returns: {"has_profile": true/false, "profile_complete": true/false}
        """
        try:
            influencer = Influencer.objects.get(user=request.user)
            # Check if profile is complete (has required fields filled)
            profile_complete = bool(
                influencer.first_name and 
                influencer.last_name and 
                influencer.description and
                influencer.interests
            )
            return Response({
                "has_profile": True,
                "profile_complete": profile_complete,
                "influencer_id": str(influencer.influencer_id)  # Return UUID, not integer id
            })
        except Influencer.DoesNotExist:
            return Response({
                "has_profile": False,
                "profile_complete": False
            })

    @action(detail=False, methods=['get'])
    def search(self, request):
        """
        Search influencers by name, interests, or country
        Endpoint: GET /api/influencers/search/?q=fashion&country=Kenya
        """
        queryset = self.get_queryset()
        
        # Search query
        query = request.query_params.get('q', None)
        if query:
            queryset = queryset.filter(
                Q(first_name__icontains=query) |
                Q(last_name__icontains=query) |
                Q(interests__icontains=query) |
                Q(description__icontains=query)
            )
        
        # Filter by country
        country = request.query_params.get('country', None)
        if country:
            queryset = queryset.filter(country__iexact=country)
        
        # Filter by interests
        interests = request.query_params.get('interests', None)
        if interests:
            interest_list = interests.split(',')
            for interest in interest_list:
                queryset = queryset.filter(interests__icontains=interest.strip())
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)