from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .views import UnifiedLoginView

app_name = "restaurant"

urlpatterns = [
    # ======================
    # MAIN LANDING
    # ======================
    path("", views.role_select, name="role_select"),
    path("dashboard/", views.dashboard, name="dashboard"),

    # ======================
    # AUTH FLOWS
    # ======================
    path("login/", UnifiedLoginView.as_view(), name="login"),
    # Keep old URLs for backward compatibility, redirect to unified login
    path("customer/login/", UnifiedLoginView.as_view(), name="customer_login"),
    path("staff-admin/login/", UnifiedLoginView.as_view(), name="staff_admin_login"),

    # LOGOUT (Django 5+ needs GET enabled explicitly)
    path("logout/", views.custom_logout, name="logout"),

    path("register/", views.customer_register, name="customer_register"),
    
    # ======================
    # MENU
    # ======================
    path("menu/", views.menu_list, name="menu_list"),
    
    # ======================
    # CUSTOMER DINE-IN
    # ======================
    path("customer/dine-in-now/", views.customer_dine_in_now, name="customer_dine_in_now"),

    # ======================
    # RESERVATIONS
    # ======================
    path("reservation/new/", views.make_reservation, name="make_reservation"),
    path("reservation/success/", views.reservation_success, name="reservation_success"),
    path("staff/reservations/", views.staff_reservations, name="staff_reservations"),
    path("reservation/<int:reservation_id>/assign-table/", views.assign_table_to_reservation, name="assign_table_to_reservation"),

    # ======================
    # WALK-IN / WAITING LIST
    # ======================
    path("walk-in/", views.handle_walk_in, name="handle_walk_in"),
    path("waiting-list/", views.waiting_list_view, name="waiting_list"),
    path("waiting-list/seat/<int:entry_id>/", views.seat_from_waiting_list, name="seat_from_waiting_list"),

    # ======================
    # ORDERS
    # ======================
    path("table/<int:table_id>/order/dine-in/", views.create_dine_in_order, name="create_dine_in_order"),
    path("order/online/new/", views.create_online_order, name="create_online_order"),
    path("order/<int:order_id>/processing/", views.order_processing, name="order_processing"),
    path("staff/orders/", views.staff_orders, name="staff_orders"),
    path("staff/orders/claim/<int:order_id>/", views.staff_claim_order, name="staff_claim_order"),
    path("order/<int:order_id>/pay/", views.take_payment, name="take_payment"),
    path("order/<int:order_id>/", views.order_detail, name="order_detail"),

    # ======================
    # FEEDBACK
    # ======================
    path("order/<int:order_id>/feedback/", views.leave_feedback, name="leave_feedback"),
    path("feedback/thanks/", views.feedback_thanks, name="feedback_thanks"),

    # ======================
    # INVENTORY
    # ======================
    path("inventory/", views.inventory_dashboard, name="inventory_dashboard"),
    path("inventory/<int:item_id>/restock/", views.restock_item, name="restock_item"),
    path("inventory/add/", views.add_inventory_item, name="add_inventory_item"),
    path("inventory/<int:item_id>/edit/", views.edit_inventory_item, name="edit_inventory_item"),
]
