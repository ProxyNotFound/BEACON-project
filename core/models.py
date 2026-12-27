from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Location(models.Model):
    """Represents a base station, incident site, hospital, or landmark."""

    class LocationType(models.TextChoices):
        BASE = "base", "Pos Ambulans"
        INCIDENT = "incident", "Lokasi Kejadian"
        HOSPITAL = "hospital", "Rumah Sakit Tujuan"
        LANDMARK = "landmark", "Titik Persimpangan / Landmark"

    name = models.CharField(max_length=140)
    node_code = models.CharField(
        max_length=40,
        unique=True,
        help_text="Kode simpul pada peta jalan simulasi (contoh: POS-01, RS-HARAPAN).",
    )
    location_type = models.CharField(
        max_length=20,
        choices=LocationType.choices,
        default=LocationType.INCIDENT,
    )
    address = models.CharField(max_length=240, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    is_active = models.BooleanField(default=True)
    is_simulation = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(latitude__gte=-90.0) & models.Q(latitude__lte=90.0),
                name="location_latitude_range",
            ),
            models.CheckConstraint(
                condition=models.Q(longitude__gte=-180.0) & models.Q(longitude__lte=180.0),
                name="location_longitude_range",
            ),
            models.CheckConstraint(
                condition=models.Q(location_type__in=["base", "incident", "hospital", "landmark"]),
                name="location_valid_type",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_location_type_display()})"


class Ambulance(models.Model):
    """Emergency ambulance unit tracked by operators."""

    class Status(models.TextChoices):
        AVAILABLE = "Available", "Available"
        BUSY = "Busy", "Busy"

    class EquipmentLevel(models.TextChoices):
        BLS = "BLS", "Basic Life Support (BLS)"
        ALS = "ALS", "Advanced Life Support (ALS)"

    unit_code = models.CharField(max_length=32, unique=True)
    plate_number = models.CharField(max_length=32)
    crew_name = models.CharField(max_length=120)
    equipment_level = models.CharField(
        max_length=10,
        choices=EquipmentLevel.choices,
        default=EquipmentLevel.ALS,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AVAILABLE,
    )
    current_location = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stationed_ambulances",
    )
    current_lat = models.FloatField(null=True, blank=True)
    current_lng = models.FloatField(null=True, blank=True)
    notes = models.CharField(max_length=200, blank=True)
    is_simulation = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["unit_code"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["Available", "Busy"]),
                name="ambulance_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(equipment_level__in=["BLS", "ALS"]),
                name="ambulance_valid_equipment",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.current_location and (self.current_lat is None or self.current_lng is None):
            self.current_lat = self.current_location.latitude
            self.current_lng = self.current_location.longitude
        super().save(*args, **kwargs)

    @property
    def has_active_mission(self) -> bool:
        return self.missions.filter(
            status__in=[
                Mission.Status.ASSIGNED,
                Mission.Status.EN_ROUTE,
                Mission.Status.ARRIVED,
            ]
        ).exists()

    def __str__(self) -> str:
        return f"{self.unit_code} - {self.get_status_display()}"


class EmergencyRequest(models.Model):
    """Incoming emergency assistance request."""

    class Priority(models.TextChoices):
        CRITICAL = "Critical", "Critical"
        HIGH = "High", "High"
        NORMAL = "Normal", "Normal"

    class Status(models.TextChoices):
        PENDING = "Pending", "Pending"
        ASSIGNED = "Assigned", "Assigned"
        EN_ROUTE = "En Route", "En Route"
        ARRIVED = "Arrived", "Arrived"
        COMPLETED = "Completed", "Completed"
        CANCELLED = "Cancelled", "Cancelled"

    PRIORITY_RANK_MAP = {
        "Critical": 1,
        "High": 2,
        "Normal": 3,
    }

    case_code = models.CharField(max_length=32, unique=True, blank=True)
    reporter_name = models.CharField(max_length=120)
    reporter_phone = models.CharField(max_length=40, blank=True)
    summary = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    incident_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="incident_requests",
    )
    destination_hospital = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hospital_requests",
        limit_choices_to={"location_type": Location.LocationType.HOSPITAL},
    )
    priority = models.CharField(
        max_length=16,
        choices=Priority.choices,
        default=Priority.NORMAL,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    reported_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    is_simulation = models.BooleanField(default=True)

    class Meta:
        ordering = ["-reported_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(priority__in=["Critical", "High", "Normal"]),
                name="request_valid_priority",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["Pending", "Assigned", "En Route", "Arrived", "Completed", "Cancelled"]
                ),
                name="request_valid_status",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.case_code:
            stamp = timezone.now().strftime("%Y%m%d")
            count = EmergencyRequest.objects.count() + 1
            candidate = f"REQ-{stamp}-{count:03d}"
            while EmergencyRequest.objects.filter(case_code=candidate).exists():
                count += 1
                candidate = f"REQ-{stamp}-{count:03d}"
            self.case_code = candidate
        super().save(*args, **kwargs)

    @property
    def priority_rank(self) -> int:
        return self.PRIORITY_RANK_MAP.get(self.priority, 3)

    @property
    def priority_key(self) -> tuple[int, float, int]:
        return (self.priority_rank, self.reported_at.timestamp(), self.id or 0)

    @property
    def active_mission(self):
        return (
            self.missions.filter(
                status__in=[
                    Mission.Status.ASSIGNED,
                    Mission.Status.EN_ROUTE,
                    Mission.Status.ARRIVED,
                ]
            )
            .select_related("ambulance", "origin_location", "incident_location", "destination_hospital")
            .first()
        )

    def __str__(self) -> str:
        return f"{self.case_code} [{self.priority}] - {self.summary}"


class Mission(models.Model):
    """Dispatch mission linking one EmergencyRequest and one Ambulance."""

    class Status(models.TextChoices):
        ASSIGNED = "Assigned", "Assigned"
        EN_ROUTE = "En Route", "En Route"
        ARRIVED = "Arrived", "Arrived"
        COMPLETED = "Completed", "Completed"
        CANCELLED = "Cancelled", "Cancelled"

    class RouteSource(models.TextChoices):
        OSRM = "osrm", "Rute Aktual (OSRM)"
        GOOGLE_ROUTES = "google_routes", "Google Routes API"
        DEMO_SIMULATION = "demo_simulation", "Rute Simulasi"

    ACTIVE_STATUSES = (Status.ASSIGNED, Status.EN_ROUTE, Status.ARRIVED)

    mission_code = models.CharField(max_length=32, unique=True, blank=True)
    request = models.ForeignKey(
        EmergencyRequest,
        on_delete=models.CASCADE,
        related_name="missions",
    )
    ambulance = models.ForeignKey(
        Ambulance,
        on_delete=models.PROTECT,
        related_name="missions",
    )
    origin_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="missions_origin",
    )
    incident_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="missions_incident",
    )
    destination_hospital = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="missions_hospital",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ASSIGNED,
    )
    eta_minutes = models.FloatField(null=True, blank=True)
    distance_km = models.FloatField(null=True, blank=True)
    route_source = models.CharField(
        max_length=24,
        choices=RouteSource.choices,
        default=RouteSource.DEMO_SIMULATION,
    )
    selected_route_label = models.CharField(max_length=120, blank=True)
    traffic_summary = models.CharField(max_length=120, blank=True)
    obstacle_summary = models.CharField(max_length=120, blank=True)
    optimization_score = models.FloatField(null=True, blank=True)
    route_alternatives_json = models.TextField(
        blank=True,
        help_text="JSON summary of compared route alternatives at assignment time.",
    )
    route_path_labels = models.TextField(
        blank=True,
        help_text="JSON array of ordered stop names for display.",
    )
    route_coordinates_json = models.TextField(
        blank=True,
        help_text="JSON array of [lat, lng] coordinates along the computed route.",
    )
    assignment_reason = models.TextField(blank=True)
    simulation_step = models.PositiveIntegerField(default=0)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_missions",
    )
    assigned_at = models.DateTimeField(default=timezone.now)
    departed_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    is_simulation = models.BooleanField(default=True)

    class Meta:
        ordering = ["-assigned_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["Assigned", "En Route", "Arrived", "Completed", "Cancelled"]
                ),
                name="mission_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(eta_minutes__isnull=True) | models.Q(eta_minutes__gte=0),
                name="mission_non_negative_eta",
            ),
            models.CheckConstraint(
                condition=models.Q(distance_km__isnull=True) | models.Q(distance_km__gte=0),
                name="mission_non_negative_distance",
            ),
            models.UniqueConstraint(
                fields=["ambulance"],
                condition=models.Q(status__in=["Assigned", "En Route", "Arrived"]),
                name="unique_active_mission_per_ambulance",
            ),
            models.UniqueConstraint(
                fields=["request"],
                condition=models.Q(status__in=["Assigned", "En Route", "Arrived"]),
                name="unique_active_mission_per_request",
            ),
        ]

    def clean(self):
        if self.status in self.ACTIVE_STATUSES and self.ambulance_id:
            conflict = Mission.objects.filter(
                ambulance_id=self.ambulance_id,
                status__in=self.ACTIVE_STATUSES,
            ).exclude(pk=self.pk)
            if conflict.exists():
                raise ValidationError(
                    f"Unit {self.ambulance.unit_code} masih bertugas pada misi aktif lain."
                )

    def save(self, *args, **kwargs):
        if not self.mission_code:
            stamp = timezone.now().strftime("%Y%m%d")
            count = Mission.objects.count() + 1
            candidate = f"MSN-{stamp}-{count:03d}"
            while Mission.objects.filter(mission_code=candidate).exists():
                count += 1
                candidate = f"MSN-{stamp}-{count:03d}"
            self.mission_code = candidate
        super().save(*args, **kwargs)

    @property
    def is_active(self) -> bool:
        return self.status in self.ACTIVE_STATUSES

    @property
    def duration_minutes(self) -> int | None:
        if self.assigned_at and self.completed_at:
            delta = self.completed_at - self.assigned_at
            return max(1, int(round(delta.total_seconds() / 60)))
        return None

    def __str__(self) -> str:
        return f"{self.mission_code} ({self.ambulance.unit_code} -> {self.request.case_code})"


class RoadSegment(models.Model):
    """Represents a road segment between two locations with simulated traffic & obstacle state."""

    class TrafficCondition(models.TextChoices):
        LANCAR = "Lancar", "Lancar"
        RAMAI = "Ramai", "Ramai"
        MACET = "Macet", "Macet"
        MACET_BERAT = "Macet Berat", "Macet Berat"

    class ObstacleType(models.TextChoices):
        NORMAL = "Jalan Normal", "Jalan Normal"
        KEPADATAN = "Kepadatan Kendaraan", "Kepadatan Kendaraan"
        PENYEMPITAN = "Penyempitan Jalan", "Penyempitan Jalan"
        SEMENTARA = "Hambatan Sementara", "Hambatan Sementara"
        DITUTUP = "Jalan Ditutup", "Jalan Ditutup"

    TRAFFIC_MULTIPLIER_PENALTY = {
        TrafficCondition.LANCAR: 0.0,
        TrafficCondition.RAMAI: 0.35,
        TrafficCondition.MACET: 0.95,
        TrafficCondition.MACET_BERAT: 1.80,
    }

    OBSTACLE_PENALTY_MINUTES = {
        ObstacleType.NORMAL: 0.0,
        ObstacleType.KEPADATAN: 1.2,
        ObstacleType.PENYEMPITAN: 2.5,
        ObstacleType.SEMENTARA: 3.8,
        ObstacleType.DITUTUP: float("inf"),
    }

    segment_code = models.CharField(max_length=80, unique=True)
    from_location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name="outgoing_segments",
    )
    to_location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name="incoming_segments",
    )
    road_name = models.CharField(max_length=140, blank=True)
    distance_km = models.FloatField()
    base_speed_kmh = models.FloatField(default=40.0)
    traffic_condition = models.CharField(
        max_length=24,
        choices=TrafficCondition.choices,
        default=TrafficCondition.LANCAR,
    )
    obstacle_type = models.CharField(
        max_length=32,
        choices=ObstacleType.choices,
        default=ObstacleType.NORMAL,
    )
    road_condition_factor = models.FloatField(
        default=1.0,
        help_text="Faktor kondisi permukaan jalan (>= 1.0, default 1.0 normal).",
    )
    is_active = models.BooleanField(default=True)
    is_simulation = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["segment_code"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(distance_km__gt=0.0),
                name="roadsegment_positive_distance",
            ),
            models.CheckConstraint(
                condition=models.Q(base_speed_kmh__gt=0.0),
                name="roadsegment_positive_speed",
            ),
            models.CheckConstraint(
                condition=models.Q(road_condition_factor__gte=1.0),
                name="roadsegment_valid_condition_factor",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    traffic_condition__in=["Lancar", "Ramai", "Macet", "Macet Berat"]
                ),
                name="roadsegment_valid_traffic",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    obstacle_type__in=[
                        "Jalan Normal",
                        "Kepadatan Kendaraan",
                        "Penyempitan Jalan",
                        "Hambatan Sementara",
                        "Jalan Ditutup",
                    ]
                ),
                name="roadsegment_valid_obstacle",
            ),
        ]

    @property
    def is_passable(self) -> bool:
        return self.is_active and self.obstacle_type != self.ObstacleType.DITUTUP

    @property
    def base_time_minutes(self) -> float:
        return (self.distance_km / max(self.base_speed_kmh, 1.0)) * 60.0

    def compute_travel_cost_minutes(self) -> float:
        """
        Edge weight in minutes:
        base_time * road_condition_factor + traffic_penalty + obstacle_penalty.
        """
        if not self.is_passable:
            return float("inf")
        base_min = self.base_time_minutes
        condition_extra = base_min * max(0.0, self.road_condition_factor - 1.0)
        traffic_extra = base_min * self.TRAFFIC_MULTIPLIER_PENALTY.get(self.traffic_condition, 0.0)
        obstacle_extra = self.OBSTACLE_PENALTY_MINUTES.get(self.obstacle_type, 0.0)
        return round(base_min + condition_extra + traffic_extra + obstacle_extra, 3)

    def __str__(self) -> str:
        return f"{self.segment_code} ({self.traffic_condition} / {self.obstacle_type})"


class ActivityLog(models.Model):
    """Database-backed operational activity feed displayed on the dashboard."""

    class Category(models.TextChoices):
        REQUEST = "request", "Permintaan"
        AMBULANCE = "ambulance", "Ambulans"
        MISSION = "mission", "Misi"
        ROUTE = "route", "Rute"
        SYSTEM = "system", "Sistem"

    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.SYSTEM,
    )
    title = models.CharField(max_length=160)
    detail = models.CharField(max_length=260, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    is_simulation = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"[{self.category}] {self.title}"
