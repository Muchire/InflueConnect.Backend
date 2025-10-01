from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.db.models import Q
from .models import Campaign, CampaignApplication, CampaignInvitation
from .serializers import CampaignSerializer, CampaignApplicationSerializer, CampaignInvitationSerializer
import logging
import uuid

logger = logging.getLogger(__name__)

class CampaignViewSet(viewsets.ModelViewSet):
    serializer_class = CampaignSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        # Filter campaigns based on user type
        if hasattr(user, 'influencer_profile'):
            if self.action == 'browse':
                # FIXED: Show ALL active campaigns for browsing
                return Campaign.objects.filter(
                    campaign_end_date__gte=timezone.now().date()
                ).order_by('-created_at')
            else:
                # For my campaigns, show campaigns they're part of
                try:
                    influencer_uuid_str = str(user.influencer_profile.influencer_id)
                    return Campaign.objects.filter(
                        creators__contains=[influencer_uuid_str]
                    ).order_by('-created_at')
                except Exception as e:
                    logger.error(f"Error filtering campaigns for influencer: {e}")
                    return Campaign.objects.none()
        
        elif hasattr(user, 'organization_profile'):
            # Organizations see their own campaigns
            org_id_str = str(user.organization_profile.organization_id)
            return Campaign.objects.filter(
                campaign_organization=org_id_str
            ).order_by('-created_at')
        
        return Campaign.objects.none()

    @action(detail=False, methods=['get'])
    def my_campaigns(self, request):
        """Get campaigns for the current user"""
        campaigns = self.get_queryset()
        serializer = self.get_serializer(campaigns, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def browse(self, request):
        """Browse all available campaigns (for influencers)"""
        campaigns = self.get_queryset()
        serializer = self.get_serializer(campaigns, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def invite_creator(self, request, pk=None):
        """Invite a creator to a campaign"""
        campaign = self.get_object()
        creator_id = request.data.get('creator_id')
        
        if not creator_id:
            return Response(
                {"error": "creator_id is required"}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Validate UUID format
            try:
                creator_uuid = uuid.UUID(str(creator_id))
            except (ValueError, AttributeError):
                return Response(
                    {"error": "Invalid UUID format for creator_id"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Look up influencer by UUID
            from influencers.models import Influencer
            influencer = Influencer.objects.get(influencer_id=creator_uuid)
        except Influencer.DoesNotExist:
            return Response(
                {"error": "Influencer not found"}, 
                status=status.HTTP_404_NOT_FOUND
            )

        # Check if already invited
        if CampaignInvitation.objects.filter(campaign=campaign, influencer=influencer).exists():
            return Response(
                {"error": "Influencer already invited to this campaign"}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        # Create invitation
        invitation = CampaignInvitation.objects.create(
            campaign=campaign,
            influencer=influencer
        )

        serializer = CampaignInvitationSerializer(invitation)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def apply(self, request, pk=None):
        """Apply to a campaign (for influencers)"""
        campaign = self.get_object()
        
        if not hasattr(request.user, 'influencer_profile'):
            return Response(
                {"error": "Only influencers can apply to campaigns"}, 
                status=status.HTTP_403_FORBIDDEN
            )

        influencer = request.user.influencer_profile
        
        # Check if already applied
        if CampaignApplication.objects.filter(campaign=campaign, influencer=influencer).exists():
            return Response(
                {"error": "You have already applied to this campaign"}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check if campaign is still active
        if campaign.campaign_end_date < timezone.now().date():
            return Response(
                {"error": "Cannot apply to an expired campaign"}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        application = CampaignApplication.objects.create(
            campaign=campaign,
            influencer=influencer,
            application_message=request.data.get('message', ''),
            status='pending'
        )

        serializer = CampaignApplicationSerializer(application)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    @action(detail=True, methods=['post'])
    def remove_creator(self, request, pk=None):
        """Remove a creator from a campaign"""
        campaign = self.get_object()
        creator_id = request.data.get('creator_id')
        
        if not creator_id:
            return Response(
                {"error": "creator_id is required"}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Validate UUID format
            try:
                creator_uuid = uuid.UUID(str(creator_id))
            except (ValueError, AttributeError):
                return Response(
                    {"error": "Invalid UUID format for creator_id"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Verify the creator is in the campaign
            creator_str = str(creator_uuid)
            if not campaign.has_creator(creator_str):
                return Response(
                    {"error": "Creator is not part of this campaign"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Remove creator from campaign
            campaign.remove_creator(creator_str)

            # Update any related CampaignApplication status
            # FIXED: Query by the influencer object, not the UUID
            from influencers.models import Influencer
            try:
                influencer = Influencer.objects.get(influencer_id=creator_uuid)
                # Use the influencer object (primary key), not the UUID
                CampaignApplication.objects.filter(
                    campaign=campaign,
                    influencer=influencer  # This is correct - uses the FK relationship
                ).update(status='withdrawn')
            except Influencer.DoesNotExist:
                logger.warning(f"Influencer with UUID {creator_uuid} not found")
                pass  # Creator might have been removed directly

            return Response({
                "success": True,
                "message": "Creator removed successfully",
                "campaign_id": campaign.id,
                "creator_id": creator_str
            }, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error removing creator: {e}")
            return Response(
                {"error": f"Failed to remove creator: {str(e)}"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
class CampaignInvitationViewSet(viewsets.ModelViewSet):
    serializer_class = CampaignInvitationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        # Influencers see invitations sent to them
        if hasattr(user, 'influencer_profile'):
            return CampaignInvitation.objects.filter(
                influencer=user.influencer_profile
            ).select_related('campaign')
        
        # Organizations see invitations they sent
        elif hasattr(user, 'organization_profile'):
            org_id_str = str(user.organization_profile.organization_id)
            return CampaignInvitation.objects.filter(
                campaign__campaign_organization=org_id_str
            ).select_related('campaign', 'influencer')
        
        return CampaignInvitation.objects.none()

    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        """Accept a campaign invitation"""
        invitation = self.get_object()
        
        # Verify the current user is the invited influencer
        if not hasattr(request.user, 'influencer_profile') or \
        invitation.influencer != request.user.influencer_profile:
            return Response(
                {"error": "Not authorized to accept this invitation"}, 
                status=status.HTTP_403_FORBIDDEN
            )

        if invitation.status != CampaignInvitation.PENDING:
            return Response(
                {"error": "Invitation has already been responded to"}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        invitation.status = CampaignInvitation.ACCEPTED
        invitation.responded_at = timezone.now()
        invitation.save()

        # Add influencer to campaign creators using string UUID
        campaign = invitation.campaign
        influencer_uuid_str = str(invitation.influencer.influencer_id)
        
        # Use the helper method from the model
        campaign.add_creator(influencer_uuid_str)

        # Create an application record for tracking - FIXED: Use influencer object, not ID
        CampaignApplication.objects.get_or_create(
            campaign=campaign,
            influencer=invitation.influencer,  # Pass the influencer object, not ID
            defaults={
                'status': 'accepted',
                'application_message': 'Accepted via invitation'
            }
        )

        serializer = self.get_serializer(invitation)
        return Response({
            "status": "accepted",
            "invitation": serializer.data
        })
    @action(detail=True, methods=['post'])
    def decline(self, request, pk=None):
        """Decline a campaign invitation"""
        invitation = self.get_object()
        
        # Verify the current user is the invited influencer
        if not hasattr(request.user, 'influencer_profile') or \
           invitation.influencer != request.user.influencer_profile:
            return Response(
                {"error": "Not authorized to decline this invitation"}, 
                status=status.HTTP_403_FORBIDDEN
            )

        if invitation.status != CampaignInvitation.PENDING:
            return Response(
                {"error": "Invitation has already been responded to"}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        invitation.status = CampaignInvitation.DECLINED
        invitation.responded_at = timezone.now()
        invitation.save()

        serializer = self.get_serializer(invitation)
        return Response({
            "status": "declined",
            "invitation": serializer.data
        })

    @action(detail=False, methods=['get'])
    def pending(self, request):
        """Get pending invitations for current user"""
        if hasattr(request.user, 'influencer_profile'):
            pending_invitations = CampaignInvitation.objects.filter(
                influencer=request.user.influencer_profile,
                status=CampaignInvitation.PENDING
            ).select_related('campaign')
            
            serializer = self.get_serializer(pending_invitations, many=True)
            return Response(serializer.data)
        
        return Response([])

class CampaignApplicationViewSet(viewsets.ModelViewSet):
    serializer_class = CampaignApplicationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if hasattr(user, 'influencer_profile'):
            # Influencers see their own applications
            return CampaignApplication.objects.filter(
                influencer=user.influencer_profile
            ).select_related('campaign')
        
        elif hasattr(user, 'organization_profile'):
            # Organizations see applications to their campaigns
            org_id_str = str(user.organization_profile.organization_id)
            return CampaignApplication.objects.filter(
                campaign__campaign_organization=org_id_str
            ).select_related('campaign', 'influencer')
        
        return CampaignApplication.objects.none()

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve a campaign application (for organizations)"""
        application = self.get_object()
        
        org_id_str = str(request.user.organization_profile.organization_id)
        if not hasattr(request.user, 'organization_profile') or \
           application.campaign.campaign_organization != org_id_str:
            return Response(
                {"error": "Not authorized to approve this application"}, 
                status=status.HTTP_403_FORBIDDEN
            )

        application.status = 'accepted'
        application.organization_response = request.data.get('response', '')
        application.save()

        # Add influencer to campaign creators using string UUID
        campaign = application.campaign
        influencer_uuid_str = str(application.influencer.influencer_id)
        
        # Use the helper method from the model
        campaign.add_creator(influencer_uuid_str)

        serializer = self.get_serializer(application)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Reject a campaign application (for organizations)"""
        application = self.get_object()
        
        org_id_str = str(request.user.organization_profile.organization_id)
        if not hasattr(request.user, 'organization_profile') or \
           application.campaign.campaign_organization != org_id_str:
            return Response(
                {"error": "Not authorized to reject this application"}, 
                status=status.HTTP_403_FORBIDDEN
            )

        application.status = 'rejected'
        application.organization_response = request.data.get('response', '')
        application.save()

        serializer = self.get_serializer(application)
        return Response(serializer.data)
    