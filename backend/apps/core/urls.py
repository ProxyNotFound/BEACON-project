from django.urls import path

from apps.core import views

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    # Emergency Requests
    path("requests/", views.request_list_view, name="request_list"),
    path("requests/new/", views.request_create_view, name="request_create"),
    path("requests/<int:pk>/", views.request_detail_view, name="request_detail"),
    # Ambulance Management
    path("ambulances/", views.ambulance_list_view, name="ambulance_list"),
    path("ambulances/new/", views.ambulance_create_view, name="ambulance_create"),
    path("ambulances/<int:pk>/edit/", views.ambulance_edit_view, name="ambulance_edit"),
    path("ambulances/<int:pk>/delete/", views.ambulance_delete_view, name="ambulance_delete"),
    # Priority Management
    path("priority/", views.priority_board_view, name="priority_board"),
    # Ambulance Assignment
    path("assign/", views.assign_ambulance_view, name="assign_ambulance"),
    path("assign/<int:pk>/", views.assign_ambulance_view, name="assign_ambulance_for"),
    # Route Optimization
    path("routes/", views.route_planner_view, name="route_planner"),
    # Live Tracking (GPS Simulation + Django Channels)
    path("tracking/", views.live_tracking_view, name="live_tracking"),
    path("api/tracking/<int:mission_id>/step/", views.tracking_step_api, name="tracking_step_api"),
    # Mission status & history
    path("missions/<int:mission_id>/status/", views.mission_status_action_view, name="mission_status_action"),
    path("history/", views.mission_history_view, name="mission_history"),
    path("history/<int:pk>/", views.mission_detail_view, name="mission_detail"),
    # Administrator-only User Account Management
    path("users/", views.user_management_view, name="user_management"),
]
