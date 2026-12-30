from django.urls import re_path

from apps.core import consumers

websocket_urlpatterns = [
    re_path(r"^ws/tracking/$", consumers.TrackingConsumer.as_asgi()),
]
