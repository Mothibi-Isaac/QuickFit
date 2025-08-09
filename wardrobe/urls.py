# wardrobe/urls.py

from django.urls import path
from . import views

urlpatterns = [
    path('', views.wardrobe_view, name='wardrobe_view'),  # Set as default view for app
    path('add-item/', views.add_item, name='add_item'),
    path('edit-item/<int:item_id>/', views.edit_item, name='edit_item'),
    path('delete-item/<int:item_id>/', views.delete_item, name='delete_item'),

    path('generate/', views.generate_outfit_view, name='generate_outfit_detail'),
    path('outfit-result/', views.outfit_result, name='outfit_result'),
    path('outfit-preview/', views.outfit_preview, name='outfit_preview'),
    path('outfit-history/', views.outfit_history, name='outfit_history'),
    path('add/', views.add_clothing, name='add_clothing'),
    # API
    path('api/weather/', views.get_weather_api, name='weather_api'),
]
