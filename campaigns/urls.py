from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CampaignViewSet, CampaignApplicationViewSet, CampaignInvitationViewSet

router = DefaultRouter()
router.register(r'campaigns', CampaignViewSet, basename='campaign')
router.register(r'applications', CampaignApplicationViewSet, basename='application')
router.register(r'invitations', CampaignInvitationViewSet, basename='invitation')

urlpatterns = [
    path('', include(router.urls)),
    path('campaigns/my_campaigns/', CampaignViewSet.as_view({'get': 'my_campaigns'}), name='my-campaigns'),
    path('campaigns/browse/', CampaignViewSet.as_view({'get': 'browse'}), name='browse-campaigns'),
    path('campaigns/<int:pk>/invite_creator/', CampaignViewSet.as_view({'post': 'invite_creator'}), name='invite-creator'),
    path('campaigns/<int:pk>/apply/', CampaignViewSet.as_view({'post': 'apply'}), name='apply-campaign'),
    
    # Campaign invitations endpoints
    path('campaign-invitations/', CampaignInvitationViewSet.as_view({'get': 'list'}), name='campaign-invitations'),
    path('campaign-invitations/<int:pk>/accept/', CampaignInvitationViewSet.as_view({'post': 'accept'}), name='accept-invitation'),
    path('campaign-invitations/<int:pk>/decline/', CampaignInvitationViewSet.as_view({'post': 'decline'}), name='decline-invitation'),
    path('campaign-invitations/pending/', CampaignInvitationViewSet.as_view({'get': 'pending'}), name='pending-invitations'),
]