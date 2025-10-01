# campaigns/models.py
from django.db import models
from django.contrib.postgres.fields import ArrayField
import uuid

class Campaign(models.Model):
    CAMPAIGN_STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    campaign_name = models.CharField(max_length=255)
    campaign_brand = models.CharField(max_length=255)
    campaign_organization = models.CharField(max_length=255)
    campaign_start_date = models.DateField()
    campaign_end_date = models.DateField()
    campaign_description = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=CAMPAIGN_STATUS_CHOICES,
        default='active'
    )
    
    # Fixed: Explicitly specify the database type for PostgreSQL
    creators = ArrayField(
        base_field=models.CharField(max_length=36),  # UUID as string
        blank=True,
        null=True,
        default=list,
        help_text="List of creator UUIDs as strings"
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Campaign"
        verbose_name_plural = "Campaigns"

    def __str__(self):
        return f"{self.campaign_name} ({self.campaign_brand})"

    def add_creator(self, creator_uuid):
        """Helper method to add a creator UUID to the campaign"""
        creator_str = str(creator_uuid)
        if self.creators is None:
            self.creators = []
        if creator_str not in self.creators:
            self.creators.append(creator_str)
            self.save()

    def remove_creator(self, creator_uuid):
        """Helper method to remove a creator UUID from the campaign"""
        creator_str = str(creator_uuid)
        if self.creators and creator_str in self.creators:
            self.creators.remove(creator_str)
            self.save()

    def has_creator(self, creator_uuid):
        """Check if a creator is part of this campaign"""
        creator_str = str(creator_uuid)
        return self.creators is not None and creator_str in self.creators


class CampaignApplication(models.Model):
    APPLICATION_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('withdrawn', 'Withdrawn'),
    ]
    
    campaign = models.ForeignKey(
        Campaign,
        on_delete=models.CASCADE,
        related_name='applications'
    )
    
    influencer = models.ForeignKey(
        'influencers.Influencer',
        on_delete=models.CASCADE,
        related_name='campaign_applications'
    )
    
    application_message = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=APPLICATION_STATUS_CHOICES,
        default='pending'
    )
    proposed_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True
    )
    organization_response = models.TextField(blank=True, null=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-applied_at']
        unique_together = ['campaign', 'influencer']
        verbose_name = "Campaign Application"
        verbose_name_plural = "Campaign Applications"
    
    def __str__(self):
        return f"{self.influencer} -> {self.campaign.campaign_name} ({self.status})"


class CampaignInvitation(models.Model):
    PENDING = 'pending'
    ACCEPTED = 'accepted'
    DECLINED = 'declined'
    
    STATUS_CHOICES = [
        (PENDING, 'Pending'),
        (ACCEPTED, 'Accepted'),
        (DECLINED, 'Declined'),
    ]
    
    campaign = models.ForeignKey('Campaign', on_delete=models.CASCADE)
    influencer = models.ForeignKey('influencers.Influencer', on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    invited_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        unique_together = ['campaign', 'influencer']
        verbose_name = "Campaign Invitation"
        verbose_name_plural = "Campaign Invitations"
    
    def __str__(self):
        return f"{self.influencer} - {self.campaign} ({self.status})"