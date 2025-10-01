# campaigns/serializers.py
from rest_framework import serializers
from .models import Campaign, CampaignApplication, CampaignInvitation
from django.utils import timezone
import logging
import uuid

logger = logging.getLogger(__name__)

class CampaignSerializer(serializers.ModelSerializer):
    # Handle creators as string UUIDs
    creators = serializers.ListField(
        child=serializers.CharField(max_length=36),  # UUID as string
        required=False,
        allow_empty=True,
        default=list
    )
    
    class Meta:
        model = Campaign
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_creators(self, value):
        """Validate that all creator IDs are valid UUIDs"""
        if not value:
            return []
        
        validated_creators = []
        for creator_id in value:
            try:
                # Validate UUID format
                uuid_obj = uuid.UUID(str(creator_id))
                validated_creators.append(str(uuid_obj))
            except (ValueError, AttributeError):
                raise serializers.ValidationError(f"Invalid UUID format: {creator_id}")
        
        return validated_creators
    
    def validate(self, data):
        logger.info(f"Validating campaign data: {data}")
        
        # Ensure start date is before end date
        start_date = data.get('campaign_start_date')
        end_date = data.get('campaign_end_date')
        
        if start_date and end_date:
            if start_date > end_date:
                raise serializers.ValidationError({
                    "campaign_end_date": "End date must be after start date."
                })
            
            # Check if start date is not in the past (optional validation)
            today = timezone.now().date()
            if start_date < today:
                raise serializers.ValidationError({
                    "campaign_start_date": "Start date cannot be in the past."
                })
        
        # Validate required fields
        required_fields = ['campaign_name', 'campaign_brand', 'campaign_start_date', 'campaign_end_date']
        for field in required_fields:
            if not data.get(field):
                raise serializers.ValidationError({
                    field: f"{field.replace('_', ' ').title()} is required."
                })
        
        # Handle creators - make it optional and default to empty list
        if 'creators' not in data or data.get('creators') is None:
            data['creators'] = []
        
        # Clean up empty creator IDs
        if isinstance(data.get('creators'), list):
            data['creators'] = [creator_id for creator_id in data['creators'] if creator_id]
        
        logger.info(f"Validated campaign data: {data}")
        return data

    def to_representation(self, instance):
        """
        Customize the serialized output
        """
        data = super().to_representation(instance)
        
        # Ensure creators is always a list
        if data.get('creators') is None:
            data['creators'] = []
            
        # Add calculated fields
        data['is_active'] = instance.campaign_end_date >= timezone.now().date()
        data['days_remaining'] = max(0, (instance.campaign_end_date - timezone.now().date()).days)
        data['creator_count'] = len(instance.creators) if instance.creators else 0
        
        return data

class CampaignApplicationSerializer(serializers.ModelSerializer):
    campaign_name = serializers.CharField(source='campaign.campaign_name', read_only=True)
    campaign_brand = serializers.CharField(source='campaign.campaign_brand', read_only=True)
    influencer_name = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = CampaignApplication
        fields = [
            'id', 'campaign', 'campaign_name', 'campaign_brand', 
            'influencer', 'influencer_name', 'application_message', 'status', 
            'proposed_rate', 'organization_response', 
            'applied_at', 'updated_at'
        ]
        read_only_fields = ['applied_at', 'updated_at', 'campaign_name', 'campaign_brand', 'influencer_name']
    
    def get_influencer_name(self, obj):
        return f"{obj.influencer.first_name} {obj.influencer.last_name}"
    
    def validate(self, data):
        # Ensure the campaign is still active when applying
        if data.get('campaign') and hasattr(data['campaign'], 'campaign_end_date'):
            if data['campaign'].campaign_end_date < timezone.now().date():
                raise serializers.ValidationError({
                    "campaign": "Cannot apply to an expired campaign."
                })
        return data

class CampaignInvitationSerializer(serializers.ModelSerializer):
    campaign = serializers.SerializerMethodField(read_only=True)
    influencer_name = serializers.SerializerMethodField(read_only=True)
    influencer_id = serializers.CharField(source='influencer.influencer_id', read_only=True)

    class Meta:
        model = CampaignInvitation
        fields = [
            'id', 'campaign', 'influencer', 'influencer_id',
            'influencer_name', 'status', 'invited_at', 'responded_at'
        ]
        read_only_fields = ['invited_at', 'responded_at']

    def get_campaign(self, obj):
        """Return campaign details as nested object"""
        return {
            'id': obj.campaign.id,
            'campaign_name': obj.campaign.campaign_name,
            'campaign_brand': obj.campaign.campaign_brand,
            'campaign_organization': obj.campaign.campaign_organization,
            'campaign_start_date': obj.campaign.campaign_start_date,
            'campaign_end_date': obj.campaign.campaign_end_date,
        }

    def get_influencer_name(self, obj):
        return f"{obj.influencer.first_name} {obj.influencer.last_name}"

    def validate(self, data):
        # Check if invitation already exists
        if self.instance is None:  # Only on create
            campaign = data.get('campaign')
            influencer = data.get('influencer')
            
            if CampaignInvitation.objects.filter(
                campaign=campaign, 
                influencer=influencer
            ).exists():
                raise serializers.ValidationError({
                    "influencer": "This influencer has already been invited to this campaign."
                })

        return data