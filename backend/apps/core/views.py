import json
from collections import Counter

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.forms import (
    AmbulanceForm,
    BeaconLoginForm,
    EmergencyRequestForm,
    RegistrationForm,
    RequestStatusForm,
    RoutePlannerForm,
)
from apps.core.models import ActivityLog, Ambulance, EmergencyRequest, Location, Mission
from apps.core.services.auth_service import (
    ADMINISTRATOR_GROUP_NAME,
    OPERATOR_GROUP_NAME,
    ensure_administrator_group,
    ensure_operator_group,
    get_user_role_label,
    register_operator_user,
)
from apps.core.services.dispatch_service import (
    AssignmentError,
    assign_ambulance_to_request,
    evaluate_available_ambulances,
    sync_mission_status,
)
from apps.core.services.history_service import filter_and_sort_missions
from apps.core.services.optimization_service import (
    SCENARIO_DEFINITIONS,
    apply_traffic_scenario,
    compute_alternative_routes,
)
from apps.core.services.priority_service import (
    get_next_priority_request,
    get_ordered_pending_requests,
)
from apps.core.services.routing_service import compute_route
from apps.core.services.tracking_service import (
    advance_mission_step,
    serialize_mission_tracking,
)


def landing_view(request):
    """Public landing page ('/', no login required)."""
    return render(request, "landing.html")


@login_required
def dashboard_view(request):
    """Main Emergency Dashboard populated strictly from database records."""
    all_requests = list(EmergencyRequest.objects.select_related("incident_location"))
    all_ambulances = list(Ambulance.objects.select_related("current_location"))
    active_missions = list(
        Mission.objects.filter(status__in=Mission.ACTIVE_STATUSES).select_related(
            "ambulance", "request", "incident_location"
        )
    )

    total_requests = len(all_requests)
    pending_count = sum(1 for r in all_requests if r.status == EmergencyRequest.Status.PENDING)
    completed_requests = sum(1 for r in all_requests if r.status == EmergencyRequest.Status.COMPLETED)
    available_ambulances = sum(1 for a in all_ambulances if a.status == Ambulance.Status.AVAILABLE)
    busy_ambulances = sum(1 for a in all_ambulances if a.status == Ambulance.Status.BUSY)

    status_counter = Counter(r.status for r in all_requests)
    status_breakdown = [
        {
            "label": label,
            "count": status_counter.get(key, 0),
            "pct": int(round((status_counter.get(key, 0) / total_requests) * 100))
            if total_requests > 0
            else 0,
            "slug": key.lower().replace(" ", "-"),
        }
        for key, label in EmergencyRequest.Status.choices
    ]

    ordered_pending = get_ordered_pending_requests()[:5]
    top_priority = ordered_pending[0] if ordered_pending else None
    recent_activities = list(ActivityLog.objects.select_related("actor")[:8])

    context = {
        "page_title": "Emergency Dashboard",
        "nav_active": "dashboard",
        "total_requests": total_requests,
        "pending_count": pending_count,
        "completed_requests": completed_requests,
        "available_ambulances": available_ambulances,
        "busy_ambulances": busy_ambulances,
        "total_ambulances": len(all_ambulances),
        "active_missions_count": len(active_missions),
        "active_missions": active_missions[:5],
        "status_breakdown": status_breakdown,
        "ordered_pending": ordered_pending,
        "top_priority": top_priority,
        "recent_activities": recent_activities,
        "completed_missions_count": Mission.objects.filter(
            status=Mission.Status.COMPLETED
        ).count(),
    }
    return render(request, "beacon/dashboard.html", context)


@login_required
def request_list_view(request):
    status_filter = request.GET.get("status", "").strip()
    priority_filter = request.GET.get("priority", "").strip()
    query = request.GET.get("q", "").strip()

    items = list(
        EmergencyRequest.objects.select_related("incident_location", "destination_hospital")
        .order_by("-reported_at", "-id")
    )

    if status_filter:
        items = [r for r in items if r.status == status_filter]
    if priority_filter:
        items = [r for r in items if r.priority == priority_filter]
    if query:
        needle = query.lower()
        items = [
            r
            for r in items
            if needle in r.case_code.lower()
            or needle in r.summary.lower()
            or needle in r.reporter_name.lower()
            or needle in r.incident_location.name.lower()
        ]

    context = {
        "page_title": "Emergency Requests",
        "nav_active": "requests",
        "requests_list": items,
        "status_choices": EmergencyRequest.Status.choices,
        "priority_choices": EmergencyRequest.Priority.choices,
        "selected_status": status_filter,
        "selected_priority": priority_filter,
        "search_query": query,
    }
    return render(request, "beacon/request_list.html", context)


@login_required
def request_create_view(request):
    if request.method == "POST":
        form = EmergencyRequestForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.status = EmergencyRequest.Status.PENDING
            obj.reported_at = timezone.now()
            obj.is_simulation = True
            obj.save()
            ActivityLog.objects.create(
                category=ActivityLog.Category.REQUEST,
                title=f"Permintaan baru {obj.case_code} ({obj.priority})",
                detail=f"{obj.summary} — {obj.incident_location.name}",
                actor=request.user,
            )
            messages.success(
                request,
                f"Permintaan {obj.case_code} berhasil dibuat dengan prioritas {obj.priority}.",
            )
            return redirect("request_detail", pk=obj.pk)
    else:
        form = EmergencyRequestForm()

    return render(
        request,
        "beacon/request_form.html",
        {
            "page_title": "Buat Permintaan Darurat",
            "nav_active": "requests",
            "form": form,
            "is_edit": False,
        },
    )


@login_required
def request_detail_view(request, pk: int):
    req_obj = get_object_or_404(
        EmergencyRequest.objects.select_related("incident_location", "destination_hospital"),
        pk=pk,
    )
    active_mission = req_obj.active_mission
    all_missions = list(
        req_obj.missions.select_related("ambulance", "origin_location", "destination_hospital")
    )
    status_form = RequestStatusForm(initial={"status": req_obj.status})

    if request.method == "POST":
        status_form = RequestStatusForm(request.POST)
        if status_form.is_valid():
            new_status = status_form.cleaned_data["status"]
            if active_mission and new_status in (
                Mission.Status.ASSIGNED,
                Mission.Status.EN_ROUTE,
                Mission.Status.ARRIVED,
                Mission.Status.COMPLETED,
                Mission.Status.CANCELLED,
            ):
                sync_mission_status(active_mission, new_status, actor=request.user)
            else:
                req_obj.status = new_status
                req_obj.save(update_fields=["status", "updated_at"])
                ActivityLog.objects.create(
                    category=ActivityLog.Category.REQUEST,
                    title=f"Status {req_obj.case_code} diubah ke {new_status}",
                    detail=req_obj.summary,
                    actor=request.user,
                )
            messages.success(
                request,
                f"Status permintaan {req_obj.case_code} diperbarui menjadi {new_status}.",
            )
            return redirect("request_detail", pk=req_obj.pk)

    return render(
        request,
        "beacon/request_detail.html",
        {
            "page_title": f"Detail {req_obj.case_code}",
            "nav_active": "requests",
            "req_obj": req_obj,
            "active_mission": active_mission,
            "all_missions": all_missions,
            "status_form": status_form,
        },
    )


@login_required
def ambulance_list_view(request):
    status_filter = request.GET.get("status", "").strip()
    ambulances = list(Ambulance.objects.select_related("current_location").order_by("unit_code"))
    if status_filter:
        ambulances = [a for a in ambulances if a.status == status_filter]

    active_missions_by_amb = {
        m.ambulance_id: m
        for m in Mission.objects.filter(status__in=Mission.ACTIVE_STATUSES).select_related("request")
    }
    rows = [
        {"ambulance": a, "active_mission": active_missions_by_amb.get(a.id)}
        for a in ambulances
    ]

    return render(
        request,
        "beacon/ambulance_list.html",
        {
            "page_title": "Ambulance Management",
            "nav_active": "ambulances",
            "rows": rows,
            "selected_status": status_filter,
            "available_count": Ambulance.objects.filter(status=Ambulance.Status.AVAILABLE).count(),
            "busy_count": Ambulance.objects.filter(status=Ambulance.Status.BUSY).count(),
        },
    )


@login_required
def ambulance_create_view(request):
    if request.method == "POST":
        form = AmbulanceForm(request.POST)
        if form.is_valid():
            amb = form.save(commit=False)
            if amb.current_location:
                amb.current_lat = amb.current_location.latitude
                amb.current_lng = amb.current_location.longitude
            amb.is_simulation = True
            amb.save()
            ActivityLog.objects.create(
                category=ActivityLog.Category.AMBULANCE,
                title=f"Unit {amb.unit_code} ditambahkan",
                detail=f"{amb.crew_name} — {amb.status}",
                actor=request.user,
            )
            messages.success(request, f"Unit ambulans {amb.unit_code} berhasil ditambahkan.")
            return redirect("ambulance_list")
    else:
        form = AmbulanceForm()

    return render(
        request,
        "beacon/ambulance_form.html",
        {
            "page_title": "Tambah Unit Ambulans",
            "nav_active": "ambulances",
            "form": form,
            "is_edit": False,
        },
    )


@login_required
def ambulance_edit_view(request, pk: int):
    amb = get_object_or_404(Ambulance, pk=pk)
    if request.method == "POST":
        form = AmbulanceForm(request.POST, instance=amb)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.current_location:
                updated.current_lat = updated.current_location.latitude
                updated.current_lng = updated.current_location.longitude
            updated.save()
            ActivityLog.objects.create(
                category=ActivityLog.Category.AMBULANCE,
                title=f"Unit {updated.unit_code} diperbarui",
                detail=f"Status: {updated.status}",
                actor=request.user,
            )
            messages.success(request, f"Unit {updated.unit_code} berhasil diperbarui.")
            return redirect("ambulance_list")
    else:
        form = AmbulanceForm(instance=amb)

    return render(
        request,
        "beacon/ambulance_form.html",
        {
            "page_title": f"Ubah {amb.unit_code}",
            "nav_active": "ambulances",
            "form": form,
            "ambulance": amb,
            "is_edit": True,
        },
    )


@login_required
@require_POST
def ambulance_delete_view(request, pk: int):
    amb = get_object_or_404(Ambulance, pk=pk)
    if amb.has_active_mission:
        messages.error(
            request,
            f"Unit {amb.unit_code} tidak dapat dihapus karena sedang bertugas pada misi aktif.",
        )
        return redirect("ambulance_list")
    if amb.missions.exists():
        messages.error(
            request,
            f"Unit {amb.unit_code} memiliki riwayat misi dan tidak dapat dihapus agar jejak tugas tetap utuh.",
        )
        return redirect("ambulance_list")

    code = amb.unit_code
    amb.delete()
    ActivityLog.objects.create(
        category=ActivityLog.Category.AMBULANCE,
        title=f"Unit {code} dihapus",
        detail="Dihapus oleh operator dari daftar armada.",
        actor=request.user,
    )
    messages.success(request, f"Unit {code} berhasil dihapus.")
    return redirect("ambulance_list")


@login_required
def priority_board_view(request):
    """Priority management view driven dynamically by the backend priority ordering."""
    ordered_pending = get_ordered_pending_requests()
    top_request = ordered_pending[0] if ordered_pending else None

    if request.method == "POST":
        req_id = request.POST.get("request_id")
        new_priority = request.POST.get("priority")
        valid_priorities = dict(EmergencyRequest.Priority.choices)
        if req_id and new_priority in valid_priorities:
            target = get_object_or_404(EmergencyRequest, pk=req_id)
            old_priority = target.priority
            if old_priority != new_priority:
                target.priority = new_priority
                target.save(update_fields=["priority", "updated_at"])
                ActivityLog.objects.create(
                    category=ActivityLog.Category.REQUEST,
                    title=f"Prioritas {target.case_code} diubah",
                    detail=f"{old_priority} → {new_priority}",
                    actor=request.user,
                )
                messages.success(
                    request,
                    f"Prioritas {target.case_code} diperbarui ke {new_priority}. Urutan respon otomatis diperbarui.",
                )
            return redirect("priority_board")

    counts = Counter(r.priority for r in ordered_pending)
    return render(
        request,
        "beacon/priority_board.html",
        {
            "page_title": "Priority Management",
            "nav_active": "priority",
            "ordered_requests": ordered_pending,
            "top_request": top_request,
            "critical_count": counts.get(EmergencyRequest.Priority.CRITICAL, 0),
            "high_count": counts.get(EmergencyRequest.Priority.HIGH, 0),
            "normal_count": counts.get(EmergencyRequest.Priority.NORMAL, 0),
            "priority_choices": EmergencyRequest.Priority.choices,
        },
    )


@login_required
def assign_ambulance_view(request, pk: int | None = None):
    """
    Ambulance Assignment view:
    If pk is omitted, automatically highlights the highest-urgency pending request
    from the backend priority order. Assignment happens ONLY after operator confirms.
    """
    ordered_pending = get_ordered_pending_requests()
    req_obj = None

    if pk is not None:
        req_obj = get_object_or_404(
            EmergencyRequest.objects.select_related("incident_location", "destination_hospital"),
            pk=pk,
        )
    elif ordered_pending:
        req_obj = ordered_pending[0]

    if request.method == "POST":
        target_req_id = request.POST.get("request_id")
        target_amb_id = request.POST.get("ambulance_id")
        confirmed = request.POST.get("confirmed") == "yes"

        if not confirmed:
            messages.error(request, "Konfirmasi operator diperlukan sebelum menugaskan unit ambulans.")
            return redirect("assign_ambulance_for", pk=target_req_id)

        try:
            mission = assign_ambulance_to_request(
                request_id=int(target_req_id),
                ambulance_id=int(target_amb_id),
                operator=request.user,
            )
            messages.success(
                request,
                f"Misi {mission.mission_code} berhasil dibuat: {mission.ambulance.unit_code} ditugaskan ke {mission.request.case_code}.",
            )
            return redirect("live_tracking")
        except (AssignmentError, ValueError, TypeError) as exc:
            messages.error(request, str(exc))
            if target_req_id:
                return redirect("assign_ambulance_for", pk=target_req_id)
            return redirect("assign_ambulance")

    evaluation = None
    if req_obj and req_obj.status == EmergencyRequest.Status.PENDING:
        evaluation = evaluate_available_ambulances(req_obj)

    return render(
        request,
        "beacon/assign_ambulance.html",
        {
            "page_title": "Ambulance Assignment",
            "nav_active": "assign",
            "ordered_pending": ordered_pending,
            "selected_request": req_obj,
            "evaluation": evaluation,
        },
    )


@login_required
def route_planner_view(request):
    locations = list(Location.objects.filter(is_active=True).order_by("name"))
    default_origin = next((l for l in locations if l.node_code == "POS-BANJARSARI"), locations[0] if locations else None)
    default_dest = next((l for l in locations if l.node_code == "RS-MOEWARDI"), locations[-1] if locations else None)

    if request.method == "POST":
        action = request.POST.get("action", "").strip()
        if action == "apply_scenario":
            scenario_key = request.POST.get("scenario", "normal").strip()
            origin_id = request.POST.get("origin") or (default_origin.pk if default_origin else "")
            dest_id = request.POST.get("destination") or (default_dest.pk if default_dest else "")
            scenario_info = apply_traffic_scenario(scenario_key)
            ActivityLog.objects.create(
                category=ActivityLog.Category.ROUTE,
                title=f"Simulasi kondisi lalu lintas: {scenario_info['title']}",
                detail=scenario_info["description"],
                actor=request.user,
            )
            messages.info(request, f"{scenario_info['title']} diterapkan. Rekomendasi rute diperbarui.")
            return redirect(
                f"{reverse('route_planner')}?origin={origin_id}&destination={dest_id}&scenario={scenario_info['key']}"
            )

        if action == "confirm_route_assignment":
            req_id = request.POST.get("request_id")
            amb_id = request.POST.get("ambulance_id")
            route_json_raw = request.POST.get("selected_route_json", "")
            snapshot_raw = request.POST.get("alternatives_snapshot_json", "[]")
            try:
                selected_route = json.loads(route_json_raw) if route_json_raw else None
                if selected_route is not None:
                    selected_route["alternatives_snapshot"] = json.loads(snapshot_raw or "[]")
                mission = assign_ambulance_to_request(
                    request_id=int(req_id),
                    ambulance_id=int(amb_id),
                    operator=request.user,
                    selected_route=selected_route,
                )
                messages.success(
                    request,
                    f"Misi {mission.mission_code} dikonfirmasi dengan rute {mission.selected_route_label or mission.get_route_source_display()} ({mission.eta_minutes} menit, {mission.distance_km} km).",
                )
                return redirect("live_tracking")
            except (AssignmentError, ValueError, TypeError, json.JSONDecodeError) as exc:
                messages.error(request, f"Gagal mengonfirmasi penugasan rute: {exc}")
                origin_id = request.POST.get("origin", "")
                dest_id = request.POST.get("destination", "")
                return redirect(f"{reverse('route_planner')}?origin={origin_id}&destination={dest_id}")

    active_scenario = request.GET.get("scenario", "").strip()
    initial = {}
    if default_origin:
        initial["origin"] = default_origin.pk
    if default_dest:
        initial["destination"] = default_dest.pk

    form = RoutePlannerForm(request.GET or None, initial=initial if not request.GET else None)
    optimization = None
    origin_obj = None
    dest_obj = None

    if request.GET and form.is_valid():
        origin_obj = form.cleaned_data["origin"]
        dest_obj = form.cleaned_data["destination"]
        optimization = compute_alternative_routes(origin_obj, dest_obj, k=3, enrich_osrm=True)
        rec = optimization.get("recommended")
        ActivityLog.objects.create(
            category=ActivityLog.Category.ROUTE,
            title=f"Optimasi rute: {origin_obj.node_code} → {dest_obj.node_code}",
            detail=(
                f"{len(optimization['alternatives'])} alternatif • Rekomendasi: {rec['name']} ({rec['eta_minutes']} mnt, {rec['distance_km']} km)"
                if optimization["found"] and rec
                else f"Tidak ditemukan: {optimization.get('reason', '')}"
            ),
            actor=request.user,
        )
    elif default_origin and default_dest:
        origin_obj = default_origin
        dest_obj = default_dest
        optimization = compute_alternative_routes(origin_obj, dest_obj, k=3, enrich_osrm=True)

    available_ambulances = list(
        Ambulance.objects.filter(status=Ambulance.Status.AVAILABLE)
        .select_related("current_location")
        .order_by("unit_code")
    )
    pending_requests = get_ordered_pending_requests()

    return render(
        request,
        "beacon/route_planner.html",
        {
            "page_title": "Route Optimization",
            "nav_active": "routes",
            "form": form,
            "origin_obj": origin_obj,
            "dest_obj": dest_obj,
            "optimization": optimization,
            "optimization_json": json.dumps(optimization) if optimization else "null",
            "scenarios": SCENARIO_DEFINITIONS,
            "active_scenario": active_scenario,
            "available_ambulances": available_ambulances,
            "pending_requests": pending_requests,
            "locations_json": json.dumps(
                [
                    {
                        "code": l.node_code,
                        "name": l.name,
                        "type": l.location_type,
                        "lat": l.latitude,
                        "lng": l.longitude,
                    }
                    for l in locations
                ]
            ),
        },
    )


@login_required
def live_tracking_view(request):
    active_missions = list(
        Mission.objects.filter(status__in=Mission.ACTIVE_STATUSES)
        .select_related("ambulance", "request", "origin_location", "incident_location", "destination_hospital")
        .order_by("-assigned_at")
    )
    serialized = [serialize_mission_tracking(m) for m in active_missions]

    return render(
        request,
        "beacon/live_tracking.html",
        {
            "page_title": "Live Tracking",
            "nav_active": "tracking",
            "active_missions": active_missions,
            "missions_json": json.dumps(serialized),
        },
    )


@login_required
@require_POST
def tracking_step_api(request, mission_id: int):
    mission = get_object_or_404(Mission, pk=mission_id)
    if not mission.is_active:
        return JsonResponse(
            {"ok": False, "error": "Misi sudah tidak aktif."},
            status=400,
        )
    payload = advance_mission_step(mission.id, step_increment=1, actor=request.user)
    return JsonResponse({"ok": True, "mission": payload})


@login_required
@require_POST
def mission_status_action_view(request, mission_id: int):
    mission = get_object_or_404(Mission, pk=mission_id)
    new_status = request.POST.get("status", "").strip()
    valid = dict(Mission.Status.choices)
    if new_status not in valid:
        messages.error(request, "Status misi tidak valid.")
        return redirect("live_tracking")

    sync_mission_status(mission, new_status, actor=request.user)
    messages.success(
        request,
        f"Misi {mission.mission_code} diperbarui menjadi {new_status}.",
    )
    next_url = request.POST.get("next") or reverse("live_tracking")
    return redirect(next_url)


@login_required
def mission_history_view(request):
    query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()
    priority_filter = request.GET.get("priority", "").strip()
    route_source = request.GET.get("source", "").strip()
    sort_by = request.GET.get("sort", "assigned_desc").strip()

    missions = filter_and_sort_missions(
        query=query,
        status=status_filter,
        priority=priority_filter,
        route_source=route_source,
        sort_by=sort_by,
    )

    return render(
        request,
        "beacon/mission_history.html",
        {
            "page_title": "Mission History",
            "nav_active": "history",
            "missions": missions,
            "query": query,
            "selected_status": status_filter,
            "selected_priority": priority_filter,
            "selected_source": route_source,
            "selected_sort": sort_by,
            "status_choices": Mission.Status.choices,
            "priority_choices": EmergencyRequest.Priority.choices,
            "source_choices": Mission.RouteSource.choices,
        },
    )


@login_required
def mission_detail_view(request, pk: int):
    mission = get_object_or_404(
        Mission.objects.select_related(
            "ambulance",
            "request",
            "origin_location",
            "incident_location",
            "destination_hospital",
            "assigned_by",
        ),
        pk=pk,
    )
    path_labels = []
    if mission.route_path_labels:
        try:
            path_labels = json.loads(mission.route_path_labels)
        except ValueError:
            path_labels = []

    return render(
        request,
        "beacon/mission_detail.html",
        {
            "page_title": f"Misi {mission.mission_code}",
            "nav_active": "history",
            "mission": mission,
            "path_labels": path_labels,
            "tracking_json": json.dumps(serialize_mission_tracking(mission)),
        },
    )


class BeaconLoginView(auth_views.LoginView):
    """Django built-in LoginView using persistent database-backed sessions."""

    template_name = "registration/login.html"
    authentication_form = BeaconLoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        if form.cleaned_data.get("remember_me"):
            # Persistent session using configured SESSION_COOKIE_AGE
            self.request.session.set_expiry(None)
        else:
            # Expire when browser closes
            self.request.session.set_expiry(0)
        return response


def register_view(request):
    """
    Self-registration view at /accounts/register/.
    Always creates a non-staff, non-superuser Operator account using Django password hashing.
    """
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            register_operator_user(
                full_name=form.cleaned_data["full_name"],
                username=form.cleaned_data["username"],
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password1"],
            )
            messages.success(
                request,
                "Akun Operator berhasil dibuat. Silakan login menggunakan username dan password Anda.",
            )
            return redirect("login")
    else:
        form = RegistrationForm()

    return render(request, "registration/register.html", {"form": form})


@login_required
def user_management_view(request):
    """
    Administrator-only User & Role Management page.
    Operators receive 403 Forbidden; users cannot alter their own role/privileges.
    """
    if not (request.user.is_staff or request.user.is_superuser):
        return HttpResponseForbidden(
            "Akses ditolak: hanya Administrator yang dapat mengelola akun pengguna."
        )

    if request.method == "POST":
        target_id = request.POST.get("user_id")
        action = request.POST.get("action", "").strip()
        target_user = get_object_or_404(User, pk=target_id)

        if target_user.pk == request.user.pk:
            messages.error(request, "Anda tidak dapat mengubah peran atau status akun Anda sendiri.")
            return redirect("user_management")

        if action == "set_role":
            new_role = request.POST.get("role", "").strip()
            op_group = ensure_operator_group()
            admin_group = ensure_administrator_group()

            if new_role == OPERATOR_GROUP_NAME:
                target_user.groups.remove(admin_group)
                target_user.groups.add(op_group)
                target_user.is_staff = False
                target_user.save(update_fields=["is_staff"])
                ActivityLog.objects.create(
                    category=ActivityLog.Category.SYSTEM,
                    title=f"Peran {target_user.username} diubah menjadi Operator",
                    actor=request.user,
                    is_simulation=False,
                )
                messages.success(request, f"Peran {target_user.username} diperbarui menjadi Operator.")
            elif new_role == ADMINISTRATOR_GROUP_NAME:
                target_user.groups.add(admin_group)
                target_user.is_staff = True
                target_user.save(update_fields=["is_staff"])
                ActivityLog.objects.create(
                    category=ActivityLog.Category.SYSTEM,
                    title=f"Peran {target_user.username} diubah menjadi Administrator",
                    actor=request.user,
                    is_simulation=False,
                )
                messages.success(request, f"Peran {target_user.username} diperbarui menjadi Administrator.")
            else:
                messages.error(request, "Pilihan peran tidak valid.")
        elif action == "toggle_active":
            target_user.is_active = not target_user.is_active
            target_user.save(update_fields=["is_active"])
            state_label = "diaktifkan" if target_user.is_active else "dinonaktifkan"
            messages.success(request, f"Akun {target_user.username} berhasil {state_label}.")

        return redirect("user_management")

    users_list = []
    for u in User.objects.prefetch_related("groups").order_by("-is_superuser", "-is_staff", "username"):
        users_list.append(
            {
                "user": u,
                "role_label": get_user_role_label(u),
            }
        )

    return render(
        request,
        "beacon/user_management.html",
        {
            "page_title": "User Management",
            "nav_active": "users",
            "users_list": users_list,
        },
    )
