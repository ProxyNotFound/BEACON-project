from django.contrib import admin

from apps.core.models import ActivityLog, Ambulance, EmergencyRequest, Location, Mission, RoadSegment


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "node_code", "location_type", "latitude", "longitude", "is_active", "is_simulation")
    list_filter = ("location_type", "is_active", "is_simulation")
    search_fields = ("name", "node_code", "address")


@admin.register(Ambulance)
class AmbulanceAdmin(admin.ModelAdmin):
    list_display = ("unit_code", "plate_number", "crew_name", "equipment_level", "status", "current_location", "is_simulation")
    list_filter = ("status", "equipment_level", "is_simulation")
    search_fields = ("unit_code", "plate_number", "crew_name")


@admin.register(EmergencyRequest)
class EmergencyRequestAdmin(admin.ModelAdmin):
    list_display = ("case_code", "summary", "priority", "status", "incident_location", "reported_at", "is_simulation")
    list_filter = ("priority", "status", "is_simulation")
    search_fields = ("case_code", "summary", "reporter_name")


@admin.register(Mission)
class MissionAdmin(admin.ModelAdmin):
    list_display = ("mission_code", "request", "ambulance", "status", "eta_minutes", "distance_km", "route_source", "assigned_at")
    list_filter = ("status", "route_source", "is_simulation")
    search_fields = ("mission_code", "request__case_code", "ambulance__unit_code")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "category", "title", "actor", "is_simulation")
    list_filter = ("category", "is_simulation")
    search_fields = ("title", "detail")


@admin.register(RoadSegment)
class RoadSegmentAdmin(admin.ModelAdmin):
    list_display = (
        "segment_code",
        "road_name",
        "distance_km",
        "traffic_condition",
        "obstacle_type",
        "is_active",
        "is_simulation",
    )
    list_filter = ("traffic_condition", "obstacle_type", "is_active", "is_simulation")
    search_fields = ("segment_code", "road_name")
