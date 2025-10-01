# influencers/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import InfluencerCreateView, InfluencerViewSet

router = DefaultRouter()
router.register(r'', InfluencerViewSet, basename='influencer')  

urlpatterns = [
  
    path('me/', InfluencerViewSet.as_view({'get': 'me'}), name='current-influencer'),
    path('check_profile/', InfluencerViewSet.as_view({'get': 'check_profile'}), name='check-influencer-profile'),
    path('create/', InfluencerViewSet.as_view({'post': 'create'}), name='create-influencer'),
    path('', InfluencerViewSet.as_view({'get': 'list'}), name='influencer-list'),
    path('<int:pk>/', InfluencerViewSet.as_view({'get': 'retrieve', 'put': 'update', 'delete': 'destroy'}), name='influencer-detail'),
    path('', include(router.urls)),
]