# restaurant/views.py

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.utils import timezone
from django.http import HttpResponseForbidden
from django.db import transaction
from django.db.models import F
from django.contrib.auth.views import LoginView
from django.urls import reverse
from .forms import CustomerRegistrationForm, ReservationForm, OrderCreateForm, FeedbackForm, InventoryItemForm

from .models import (
    User,
    Table,
    WaitingListEntry,
    Reservation,
    Order,
    OrderItem,
    MenuItem,
    MenuCategory,
    InventoryItem,
    InventoryTransaction,
    Feedback,
)


def custom_logout(request):
    logout(request)
    return redirect("restaurant:login")


# ======================
# ROLE CHECK HELPERS
# ======================

def is_staff_user(user):
    return user.is_authenticated and user.is_staff_member()


def is_inventory_manager_user(user):
    return user.is_authenticated and user.is_inventory_manager()


def is_admin_user(user):
    return user.is_authenticated and user.is_admin()


# ======================
# MAIN LANDING PAGE (Simple Login)
# ======================

def role_select(request):
    # If user is already logged in, send directly to dashboard
    if request.user.is_authenticated:
        return redirect("restaurant:dashboard")
    # Show simple login page immediately
    return redirect("restaurant:login")

# ======================
# UNIFIED LOGIN VIEW
# ======================

class UnifiedLoginView(LoginView):
    template_name = "restaurant/login.html"

    def get_success_url(self):
        """Redirect based on user role"""
        user = self.request.user
        # All users including superusers go to main dashboard first
        # Admin panel accessible via link in dashboard
        return reverse('restaurant:dashboard')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['show_register'] = self.request.GET.get('register') == '1'
        return context
    
    def form_valid(self, form):
        """Check if account is active before logging in"""
        user = form.get_user()
        
        # Check if account is active
        if not user.is_active:
            form.add_error(None, 
                "This account is inactive. Please contact support."
            )
            return self.form_invalid(form)
        
        # Everything OK - proceed with login
        return super().form_valid(form)
    
    def form_invalid(self, form):
        """Provide helpful error messages"""
        if not form.errors.get('__all__') and not form.non_field_errors():
            username = self.request.POST.get('username', '').strip()
            if username:
                try:
                    user = User.objects.get(username=username)
                    if not user.is_active:
                        form.add_error(None, 
                            "This account is inactive. Check 'Active' in Admin Panel → Users."
                        )
                    else:
                        form.add_error(None, 
                            "Password is incorrect. Use 'Change password' in Admin Panel to reset."
                        )
                except User.DoesNotExist:
                    form.add_error(None, 
                        f"User '{username}' does not exist. Create it in Admin Panel → Users."
                    )
                except Exception:
                    pass
        
        return super().form_invalid(form)



# ======================
# DASHBOARD
# ======================

@login_required
def dashboard(request):
    user = request.user
    context = {"user": user}

    if user.is_admin():
        context["total_orders"] = Order.objects.count()
        context["total_customers"] = User.objects.filter(role=User.Role.CUSTOMER).count()
        context["total_menu_items"] = MenuItem.objects.count()
        return render(request, "restaurant/admin_dashboard.html", context)

    elif user.is_inventory_manager():
        items = InventoryItem.objects.all().order_by("name")
        low_stock_items = InventoryItem.objects.filter(quantity__lte=F("reorder_level"))
        context["items"] = items
        context["low_stock_items"] = low_stock_items
        context["low_stock_count"] = low_stock_items.count()
        context["total_items"] = items.count()
        return render(request, "restaurant/inventory_dashboard.html", context)

    elif user.is_staff_member():
        context["active_orders"] = Order.objects.filter(
            served_by=user,
            status__in=[Order.Status.PENDING, Order.Status.IN_PROGRESS]
        )
        context["pending_reservations"] = Reservation.objects.filter(
            status=Reservation.Status.PENDING
        ).order_by("date", "time")
        context["waiting_list"] = WaitingListEntry.objects.filter(is_served=False).order_by("created_at")
        context["occupied_tables"] = Table.objects.filter(is_occupied=True)
        return render(request, "restaurant/staff_dashboard.html", context)

    else:
        # Customer
        context["recent_orders"] = user.orders.order_by("-created_at")[:10]
        context["reservations"] = user.reservations.order_by("-date", "-time")[:10]
        context["feedbacks"] = user.feedbacks.order_by("-created_at")[:10]
        # Check if customer is on waiting list
        waiting_entry = WaitingListEntry.objects.filter(customer=user, is_served=False).order_by("created_at").first()
        context["waiting_entry"] = waiting_entry
        if waiting_entry:
            # Calculate position
            position = WaitingListEntry.objects.filter(
                is_served=False, created_at__lt=waiting_entry.created_at
            ).count() + 1
            context["waiting_position"] = position
        # Check if customer has an active table
        active_table = Table.objects.filter(
            is_occupied=True,
            order__customer=user,
            order__status__in=[Order.Status.PENDING, Order.Status.IN_PROGRESS],
            order__order_type=Order.OrderType.DINE_IN
        ).first()
        context["active_table"] = active_table
        return render(request, "restaurant/customer_dashboard.html", context)


# ======================
# AUTH
# ======================

def customer_register(request):
    if request.method == "POST":
        form = CustomerRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("restaurant:dashboard")
    else:
        form = CustomerRegistrationForm()
    # Use login template with register mode
    return render(request, "restaurant/login.html", {"form": form, "show_register": True})


# ======================
# MENU
# ======================

def menu_list(request):
    """Display menu items with categories, prices, and stock status"""
    categories = MenuCategory.objects.all().prefetch_related('menuitem_set')
    menu_items = MenuItem.objects.filter(is_available=True).select_related('category').order_by('category', 'name')
    
    # Group items by category
    items_by_category = {}
    for item in menu_items:
        cat_name = item.category.name if item.category else "Uncategorized"
        if cat_name not in items_by_category:
            items_by_category[cat_name] = []
        items_by_category[cat_name].append(item)
    
    # Get customer's active table if exists
    active_table = None
    if request.user.is_authenticated and request.user.is_customer():
        active_table = Table.objects.filter(
            is_occupied=True,
            order__customer=request.user,
            order__status__in=[Order.Status.PENDING, Order.Status.IN_PROGRESS],
            order__order_type=Order.OrderType.DINE_IN
        ).first()
    
    context = {
        "menu_items": menu_items,
        "items_by_category": items_by_category,
        "categories": categories,
        "active_table": active_table,
    }
    return render(request, "restaurant/menu_list.html", context)


# ======================
# RESERVATIONS
# ======================

@login_required
def make_reservation(request):
    if not request.user.is_customer():
        return HttpResponseForbidden("Only customers can make reservations.")

    if request.method == "POST":
        form = ReservationForm(request.POST)
        if form.is_valid():
            reservation = form.save(commit=False)
            reservation.customer = request.user
            reservation.full_clean()
            reservation.save()
            return redirect("restaurant:dashboard")

    else:
        form = ReservationForm()

    return render(request, "restaurant/make_reservation.html", {"form": form})


@login_required
def reservation_success(request):
    return render(request, "restaurant/reservation_success.html")


# ======================
# WALK-IN FLOW
# ======================

@login_required
@user_passes_test(is_staff_user)
def handle_walk_in(request):
    if request.method == "POST":
        try:
            party_size = int(request.POST.get("party_size", "0"))
        except ValueError:
            available_tables = Table.objects.filter(is_occupied=False).order_by("capacity")
            customers = User.objects.filter(role=User.Role.CUSTOMER) if request.POST.get("customer_id") else None
            return render(request, "restaurant/handle_walk_in.html", {
                "error": "Invalid party size.",
                "available_tables": available_tables,
                "customers": customers,
            })

        if party_size <= 0:
            available_tables = Table.objects.filter(is_occupied=False).order_by("capacity")
            customers = User.objects.filter(role=User.Role.CUSTOMER) if request.POST.get("customer_id") else None
            return render(request, "restaurant/handle_walk_in.html", {
                "error": "Party size must be positive.",
                "available_tables": available_tables,
                "customers": customers,
            })

        customer_id = request.POST.get("customer_id")
        customer = get_object_or_404(User, pk=customer_id) if customer_id else None
        
        table_id = request.POST.get("table_id")
        if table_id:
            # Staff selected a specific table
            table = get_object_or_404(Table, pk=table_id, is_occupied=False)
            if table.capacity < party_size:
                available_tables = Table.objects.filter(is_occupied=False).order_by("capacity")
                customers = User.objects.filter(role=User.Role.CUSTOMER)
                return render(request, "restaurant/handle_walk_in.html", {
                    "error": f"Table {table.name} capacity ({table.capacity}) is less than party size ({party_size}).",
                    "available_tables": available_tables,
                    "customers": customers,
                })
            table.is_occupied = True
            table.save()
            message = f"Customer seated at {table.name}."
        else:
            # Auto-assign table
            table = (
                Table.objects.filter(is_occupied=False, capacity__gte=party_size)
                .order_by("capacity")
                .first()
            )

            if table:
                table.is_occupied = True
                table.save()
                message = f"Customer seated at {table.name}."
            else:
                if not customer:
                    available_tables = Table.objects.filter(is_occupied=False).order_by("capacity")
                    customers = User.objects.filter(role=User.Role.CUSTOMER)
                    return render(
                        request,
                        "restaurant/handle_walk_in.html",
                        {
                            "error": "No tables available. Add customer to waiting list by selecting them.",
                            "available_tables": available_tables,
                            "customers": customers,
                        },
                    )
                WaitingListEntry.objects.create(customer=customer, party_size=party_size)
                message = "Customer added to waiting list."

        return render(request, "restaurant/walk_in_result.html", {"message": message})

    available_tables = Table.objects.filter(is_occupied=False).order_by("capacity")
    customers = User.objects.filter(role=User.Role.CUSTOMER)
    return render(request, "restaurant/handle_walk_in.html", {
        "available_tables": available_tables,
        "customers": customers,
    })


@login_required
@user_passes_test(is_staff_user)
def waiting_list_view(request):
    entries = WaitingListEntry.objects.filter(is_served=False).order_by("created_at")
    return render(request, "restaurant/waiting_list.html", {"entries": entries})


# ======================
# STAFF RESERVATION MANAGEMENT
# ======================

@login_required
@user_passes_test(is_staff_user)
def staff_reservations(request):
    """Staff view of pending reservations that need table assignment"""
    pending_reservations = Reservation.objects.filter(
        status=Reservation.Status.PENDING
    ).order_by("date", "time")
    return render(request, "restaurant/reservation_list.html", {
        "reservations": pending_reservations,
        "is_staff_view": True,
    })


@login_required
@user_passes_test(is_staff_user)
def assign_table_to_reservation(request, reservation_id):
    """Staff assigns a table to a pending reservation"""
    reservation = get_object_or_404(Reservation, pk=reservation_id, status=Reservation.Status.PENDING)
    
    if request.method == "POST":
        table_id = request.POST.get("table_id")
        if table_id:
            table = get_object_or_404(Table, pk=table_id)
            
            # Check if table is available (not occupied and not reserved for that time slot)
            if table.is_occupied:
                available_tables = Table.objects.filter(
                    is_occupied=False,
                    capacity__gte=reservation.party_size
                ).order_by("capacity")
                return render(request, "restaurant/table_assignment.html", {
                    "reservation": reservation,
                    "available_tables": available_tables,
                    "error": f"Table {table.name} is currently occupied.",
                })
            
            # Check for time slot conflicts
            conflicting = Reservation.objects.filter(
                table=table,
                date=reservation.date,
                time=reservation.time,
                status=Reservation.Status.CONFIRMED
            ).exclude(pk=reservation_id)
            
            if conflicting.exists():
                available_tables = Table.objects.filter(
                    is_occupied=False,
                    capacity__gte=reservation.party_size
                ).order_by("capacity")
                return render(request, "restaurant/table_assignment.html", {
                    "reservation": reservation,
                    "available_tables": available_tables,
                    "error": f"Table {table.name} is already reserved for this time slot.",
                })
            
            # Assign table and mark as occupied
            reservation.table = table
            reservation.status = Reservation.Status.CONFIRMED
            reservation.save()
            # Mark table as occupied when reservation is confirmed
            table.is_occupied = True
            table.save()
            
            return redirect("restaurant:staff_reservations")
    
    # GET request - show available tables
    available_tables = Table.objects.filter(
        is_occupied=False,
        capacity__gte=reservation.party_size
    ).order_by("capacity")
    
    return render(request, "restaurant/table_assignment.html", {
        "reservation": reservation,
        "available_tables": available_tables,
    })


# ======================
# CUSTOMER DINE-IN NOW
# ======================

@login_required
def customer_dine_in_now(request):
    """Customer requests immediate dine-in seating"""
    if not request.user.is_customer():
        return HttpResponseForbidden("Only customers can use this feature.")
    
    if request.method == "POST":
        party_size = request.POST.get("party_size", "1")
        try:
            party_size = int(party_size)
            if party_size <= 0:
                return render(request, "restaurant/customer_dine_in.html", {
                    "error": "Party size must be positive."
                })
        except ValueError:
            return render(request, "restaurant/customer_dine_in.html", {
                "error": "Invalid party size."
            })
        
        # Try to find available table
        table = Table.objects.filter(
            is_occupied=False,
            capacity__gte=party_size
        ).order_by("capacity").first()
        
        if table:
            # Assign table immediately
            table.is_occupied = True
            table.save()
            return render(request, "restaurant/customer_dine_in.html", {
                "success": True,
                "table": table,
                "message": f"You've been assigned Table {table.name}! You can now order from the menu."
            })
        else:
            # Add to waiting list
            waiting_entry = WaitingListEntry.objects.create(
                customer=request.user,
                party_size=party_size
            )
            # Calculate position
            position = WaitingListEntry.objects.filter(
                is_served=False, created_at__lt=waiting_entry.created_at
            ).count() + 1
            
            return render(request, "restaurant/customer_dine_in.html", {
                "success": False,
                "waiting": True,
                "position": position,
                "message": f"You've been added to the waiting list. Your position is #{position}."
            })
    
    return render(request, "restaurant/customer_dine_in.html")


@login_required
@user_passes_test(is_staff_user)
def seat_from_waiting_list(request, entry_id):
    entry = get_object_or_404(WaitingListEntry, pk=entry_id, is_served=False)
    earliest = WaitingListEntry.objects.filter(is_served=False).order_by("created_at").first()

    if earliest.id != entry.id:
        return render(
            request,
            "restaurant/waiting_list.html",
            {
                "entries": WaitingListEntry.objects.filter(is_served=False),
                "error": "Must seat in FIFO order.",
            },
        )

    table = (
        Table.objects.filter(is_occupied=False, capacity__gte=entry.party_size)
        .order_by("capacity")
        .first()
    )

    if not table:
        return render(
            request,
            "restaurant/waiting_list.html",
            {"entries": WaitingListEntry.objects.filter(is_served=False),
             "error": "No suitable free table right now."},
        )

    table.is_occupied = True
    table.save()
    entry.is_served = True
    entry.save()

    return redirect("restaurant:waiting_list")


# ======================
# DINE-IN ORDER CREATION (Staff)
# ======================

@login_required
@user_passes_test(is_staff_user)
@transaction.atomic
def create_dine_in_order(request, table_id):
    table = get_object_or_404(Table, pk=table_id)

    if request.method == "POST":
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            items = list(form.cleaned_data["menu_items"])
            quantities_data = form.cleaned_data["quantities"]

            # Handle quantities - form returns a list from clean_quantities()
            if isinstance(quantities_data, list):
                quantities = quantities_data
            elif isinstance(quantities_data, str):
                # Fallback: parse string if somehow it's still a string
                try:
                    quantities = [int(q.strip()) for q in quantities_data.split(",") if q.strip()]
                except (ValueError, AttributeError):
                    return render(
                        request,
                        "restaurant/create_order.html",
                        {"form": form, "table": table, "error": "Quantities must be valid integers."},
                    )
            else:
                return render(
                    request,
                    "restaurant/create_order.html",
                    {"form": form, "table": table, "error": "Invalid quantities format."},
                )

            if len(items) != len(quantities):
                return render(
                    request,
                    "restaurant/create_order.html",
                    {"form": form, "table": table, "error": "Quantity count mismatch."},
                )

            # Check stock availability before creating order
            unavailable_items = []
            for item, qty in zip(items, quantities):
                if item.out_of_stock() or item.stock < qty:
                    unavailable_items.append(f"{item.name} (available: {item.stock}, requested: {qty})")
            
            if unavailable_items:
                return render(
                    request,
                    "restaurant/create_order.html",
                    {"form": form, "table": table, "error": f"Some items are out of stock: {', '.join(unavailable_items)}"},
                )

            # Create order
            order = Order.objects.create(
                customer=None,
                table=table,
                order_type=Order.OrderType.DINE_IN,
                status=Order.Status.IN_PROGRESS,
                served_by=request.user,
            )

            total = 0
            for item, qty in zip(items, quantities):
                total += item.price * qty

                # IMPORTANT: Do NOT manually reduce stock → signal handles it
                OrderItem.objects.create(
                    order=order,
                    item=item,
                    quantity=qty,
                    price_at_order=item.price,
                )

            order.total_amount = total
            order.save()

            table.is_occupied = True
            table.save()

            return redirect("restaurant:staff_orders")

    else:
        form = OrderCreateForm()

    return render(request, "restaurant/create_order.html", {"form": form, "table": table})


# ======================
# ONLINE ORDERS (Customer)
# ======================

@login_required
@transaction.atomic
def create_online_order(request):
    if not request.user.is_customer():
        return HttpResponseForbidden("Only customers can place orders.")

    if request.method == "POST":
        form = OrderCreateForm(request.POST)
        order_type = request.POST.get("order_type")
        address = request.POST.get("delivery_address", "").strip()
        table_id = request.POST.get("table_id")

        # Validate order type
        if order_type not in ["PICKUP", "DELIVERY", "DINE_IN"]:
            return render(
                request,
                "restaurant/create_online_order.html",
                {"form": form, "error": "Choose Pickup, Delivery, or Dine-in."},
            )

        # Delivery must include address
        if order_type == "DELIVERY" and not address:
            return render(
                request,
                "restaurant/create_online_order.html",
                {"form": form, "error": "Delivery address required."},
            )

        if form.is_valid():
            items = list(form.cleaned_data["menu_items"])
            raw_quantities = form.cleaned_data["quantities"]

            # ---- FIXED QUANTITY PARSING ----
            try:
                if isinstance(raw_quantities, str):
                    if "," in raw_quantities:
                        # Example input: "1, 2, 3"
                        quantities = [int(q.strip()) for q in raw_quantities.split(",") if q.strip()]
                    else:
                        # Example input: "2" (single quantity)
                        quantities = [int(raw_quantities.strip())] if raw_quantities.strip() else []
                else:
                    # If already a list or iterable
                    quantities = [int(q) for q in raw_quantities]
            except (ValueError, TypeError):
                return render(
                    request,
                    "restaurant/create_online_order.html",
                    {"form": form, "error": "Quantities must be valid integers."},
                )
            # ---- END FIX ----

            # Check counts
            if len(items) != len(quantities):
                return render(
                    request,
                    "restaurant/create_online_order.html",
                    {"form": form, "error": "Quantity count mismatch."},
                )

            # Check stock availability before creating order
            unavailable_items = []
            for item, qty in zip(items, quantities):
                if item.out_of_stock() or item.stock < qty:
                    unavailable_items.append(f"{item.name} (available: {item.stock}, requested: {qty})")
            
            if unavailable_items:
                return render(
                    request,
                    "restaurant/create_online_order.html",
                    {"form": form, "error": f"Some items are out of stock: {', '.join(unavailable_items)}", "active_table": active_table if request.user.is_authenticated and request.user.is_customer() else None},
                )

            # Handle DINE_IN orders
            table = None
            if order_type == "DINE_IN":
                if table_id:
                    table = get_object_or_404(Table, pk=table_id)
                    # If table is not occupied, mark it as occupied
                    if not table.is_occupied:
                        table.is_occupied = True
                        table.save()
                else:
                    # Auto-assign available table
                    table = Table.objects.filter(is_occupied=False).order_by("capacity").first()
                    if not table:
                        active_table = Table.objects.filter(
                            is_occupied=True,
                            order__customer=request.user,
                            order__status__in=[Order.Status.PENDING, Order.Status.IN_PROGRESS],
                            order__order_type=Order.OrderType.DINE_IN
                        ).first() if request.user.is_authenticated and request.user.is_customer() else None
                        return render(
                            request,
                            "restaurant/create_online_order.html",
                            {"form": form, "error": "No tables available. Please wait or try again later.", "active_table": active_table},
                        )
                    table.is_occupied = True
                    table.save()

            # Create order
            if order_type == "DINE_IN":
                order = Order.objects.create(
                    customer=request.user,
                    table=table,
                    order_type=Order.OrderType.DINE_IN,
                    status=Order.Status.PENDING,
                )
            else:
                order = Order.objects.create(
                    customer=request.user,
                    order_type=Order.OrderType.PICKUP if order_type == "PICKUP" else Order.OrderType.DELIVERY,
                    status=Order.Status.PENDING,
                    pickup_or_delivery=order_type,
                    delivery_address=address if order_type == "DELIVERY" else "",
                )

            # Build order items
            total = 0
            for item, qty in zip(items, quantities):
                total += item.price * qty

                OrderItem.objects.create(
                    order=order,
                    item=item,
                    quantity=qty,
                    price_at_order=item.price,
                )

            order.total_amount = total
            order.save()

            # For dine-in, redirect to payment page
            if order_type == "DINE_IN":
                return redirect("restaurant:order_processing", order_id=order.id)
            else:
                return redirect("restaurant:order_processing", order_id=order.id)

    else:
        form = OrderCreateForm()
        # Get customer's active table if exists
        active_table = Table.objects.filter(
            is_occupied=True,
            order__customer=request.user,
            order__status__in=[Order.Status.PENDING, Order.Status.IN_PROGRESS],
            order__order_type=Order.OrderType.DINE_IN
        ).first()

    return render(request, "restaurant/create_online_order.html", {
        "form": form,
        "active_table": active_table if request.user.is_authenticated and request.user.is_customer() else None,
    })


# ======================
# ORDER PROCESSING (customer view)
# ======================

@login_required
def order_processing(request, order_id):
    order = get_object_or_404(Order, pk=order_id)

    if request.user.is_customer() and order.customer != request.user:
        return HttpResponseForbidden()

    success = None
    error = None

    if request.method == "POST" and request.user.is_customer():
        payment_method = request.POST.get("payment_method")
        if payment_method not in [Order.PaymentMethod.CASH, Order.PaymentMethod.CARD, Order.PaymentMethod.ONLINE]:
            error = "Choose a valid payment method."
        else:
            order.payment_method = payment_method
            if order.order_type == Order.OrderType.DINE_IN:
                order.status = Order.Status.IN_PROGRESS
            order.save()
            # Redirect to feedback after payment for all order types
            return redirect("restaurant:leave_feedback", order_id=order.id)

    return render(
        request,
        "restaurant/order_processing.html",
        {"order": order, "success": success, "error": error},
    )


# ======================
# STAFF ORDERS
# ======================

@login_required
@user_passes_test(is_staff_user)
def staff_orders(request):
    my_orders = Order.objects.filter(
        served_by=request.user,
        status__in=[Order.Status.PENDING, Order.Status.IN_PROGRESS],
    )

    unassigned = Order.objects.filter(
        served_by__isnull=True,
        order_type__in=[Order.OrderType.PICKUP, Order.OrderType.DELIVERY],
        status=Order.Status.PENDING,
    )

    return render(
        request,
        "restaurant/staff_orders.html",
        {"my_orders": my_orders, "unassigned": unassigned},
    )


@login_required
@user_passes_test(is_staff_user)
def staff_claim_order(request, order_id):
    order = get_object_or_404(
        Order,
        pk=order_id,
        served_by__isnull=True,
        order_type__in=[Order.OrderType.PICKUP, Order.OrderType.DELIVERY],
    )

    order.served_by = request.user
    order.status = Order.Status.IN_PROGRESS
    order.save()

    return redirect("restaurant:staff_orders")


# ======================
# PAYMENT (staff)
# ======================

@login_required
@user_passes_test(is_staff_user)
def take_payment(request, order_id):
    order = get_object_or_404(Order, pk=order_id)

    if request.method == "POST":
        payment_method = request.POST.get("payment_method")

        if payment_method not in [
            Order.PaymentMethod.CASH,
            Order.PaymentMethod.CARD,
            Order.PaymentMethod.ONLINE,
        ]:
            return render(
                request,
                "restaurant/take_payment.html",
                {"order": order, "error": "Invalid payment method."},
            )

        order.payment_method = payment_method
        order.status = Order.Status.COMPLETED
        order.paid_at = timezone.now()
        order.save()

        # free table (signal will auto-seat waiting list)
        if order.table:
            order.table.is_occupied = False
            order.table.save()

        # Redirect customer to feedback page after order completion
        if order.customer:
            return redirect("restaurant:leave_feedback", order_id=order.id)

        return redirect("restaurant:order_detail", order_id=order.id)

    return render(request, "restaurant/take_payment.html", {"order": order})


# ======================
# ORDER DETAIL
# ======================

@login_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, pk=order_id)

    if request.user.is_customer() and order.customer != request.user:
        return HttpResponseForbidden()

    return render(request, "restaurant/order_detail.html", {"order": order})


# ======================
# FEEDBACK
# ======================

@login_required
def leave_feedback(request, order_id):
    order = get_object_or_404(Order, pk=order_id)

    if not request.user.is_customer():
        return HttpResponseForbidden("Only customers can leave feedback.")

    if order.customer != request.user:
        return HttpResponseForbidden("You can only leave feedback for your own orders.")

    # Allow feedback for all order statuses - no restriction

    # Check if order has items
    if not order.items.exists():
        return render(
            request,
            "restaurant/leave_feedback.html",
            {
                "form": None,
                "order": order,
                "error": "This order has no items. Cannot leave feedback."
            }
        )

    # Check if feedback already exists for this order
    existing_feedback = Feedback.objects.filter(order=order, customer=request.user)
    
    if request.method == "POST":
        form = FeedbackForm(request.POST, order=order)
        if form.is_valid():
            # Check for duplicate feedback on same item
            menu_item = form.cleaned_data['menu_item']
            if existing_feedback.filter(menu_item=menu_item).exists():
                form.add_error('menu_item', 'You have already left feedback for this item.')
            else:
                fb = form.save(commit=False)
                fb.customer = request.user
                fb.order = order
                fb.save()
                return redirect("restaurant:feedback_thanks")
    else:
        form = FeedbackForm(order=order)

    return render(
        request, 
        "restaurant/leave_feedback.html", 
        {
            "form": form, 
            "order": order,
            "existing_feedback": existing_feedback
        }
    )


@login_required
def feedback_thanks(request):
    return render(request, "restaurant/feedback_thanks.html")

# ======================
# INVENTORY MANAGER
# ======================

@login_required
@user_passes_test(is_inventory_manager_user)
def add_inventory_item(request):
    if request.method == "POST":
        form = InventoryItemForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.save()
            
            # Log creation as transaction
            InventoryTransaction.objects.create(
                inventory_item=item,
                change=item.quantity,
                performed_by=request.user,
                note="Initial stock",
            )
            
            return redirect("restaurant:dashboard")
    else:
        form = InventoryItemForm()
    
    return render(request, "restaurant/add_inventory_item.html", {"form": form})


@login_required
@user_passes_test(is_inventory_manager_user)
def edit_inventory_item(request, item_id):
    item = get_object_or_404(InventoryItem, pk=item_id)
    old_quantity = item.quantity
    
    if request.method == "POST":
        form = InventoryItemForm(request.POST, instance=item)
        if form.is_valid():
            updated_item = form.save()
            
            # Log quantity change
            quantity_change = updated_item.quantity - old_quantity
            if quantity_change != 0:
                InventoryTransaction.objects.create(
                    inventory_item=updated_item,
                    change=quantity_change,
                    performed_by=request.user,
                    note="Manual adjustment",
                )
            
            return redirect("restaurant:dashboard")
    else:
        form = InventoryItemForm(instance=item)
    
    return render(request, "restaurant/edit_inventory_item.html", {"form": form, "item": item})

@login_required
@user_passes_test(is_inventory_manager_user)
def inventory_dashboard(request):
    """Inventory dashboard - same as overview but accessible via direct URL"""
    items = InventoryItem.objects.all().order_by("name")
    low_stock_items = InventoryItem.objects.filter(quantity__lte=F("reorder_level"))
    context = {
        "items": items,
        "low_stock_items": low_stock_items,
        "low_stock_count": low_stock_items.count(),
        "total_items": items.count(),
    }
    return render(request, "restaurant/inventory_dashboard.html", context)


@login_required
@user_passes_test(is_inventory_manager_user)
def restock_item(request, item_id):
    item = get_object_or_404(InventoryItem, pk=item_id)

    if request.method == "POST":
        try:
            qty = int(request.POST.get("quantity", "0"))
        except ValueError:
            return render(
                request,
                "restaurant/restock_item.html",
                {"item": item, "error": "Quantity must be a number."},
            )

        if qty <= 0:
            return render(
                request,
                "restaurant/restock_item.html",
                {"item": item, "error": "Quantity must be positive."},
            )

        item.quantity += qty
        item.save()

        InventoryTransaction.objects.create(
            inventory_item=item,
            change=qty,
            performed_by=request.user,
            note="Restock",
        )

        return redirect("restaurant:dashboard")

    return render(request, "restaurant/restock_item.html", {"item": item})
