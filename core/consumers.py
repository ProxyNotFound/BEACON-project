"""
Django Channels WebSocket consumer for BEACON GPS Simulation updates.
"""
import json

from channels.generic.websocket import AsyncWebsocketConsumer

TRACKING_GROUP_NAME = "beacon_live_tracking"


class TrackingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        await self.channel_layer.group_add(TRACKING_GROUP_NAME, self.channel_name)
        await self.accept()
        await self.send(
            text_data=json.dumps(
                {
                    "type": "connection_ready",
                    "message": "Terhubung ke pembaruan posisi GPS Simulation.",
                }
            )
        )

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(TRACKING_GROUP_NAME, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return
        if payload.get("action") == "ping":
            await self.send(text_data=json.dumps({"type": "pong"}))

    async def mission_position_update(self, event):
        await self.send(text_data=json.dumps(event["payload"]))
