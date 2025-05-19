from django.urls import path
from .views import RegionsView, ZonesView, WoredasView

urlpatterns = [
    path('regions/', RegionsView.as_view(), name='regions'),
    path('zones/', ZonesView.as_view(), name='zones'),
    path('woredas/', WoredasView.as_view(), name='woredas'),
]