# restaurant/models.py

from datetime import timedelta
from decimal import Decimal

from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db.models import Avg, Count


# ========= USER / ROLES ========= #

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        INVENTORY_MANAGER = "INVENTORY", "Inventory Manager"
        STAFF = "STAFF", "Staff"
        CUSTOMER = "CUSTOMER", "Customer"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
    )

    def is_admin(self):
        return self.is_superuser or self.role == self.Role.ADMIN

    def is_inventory_manager(self):
        return self.role == self.Role.INVENTORY_MANAGER

    def is_staff_member(self):
        return self.role == self.Role.STAFF

    def is_customer(self):
        return self.role == self.Role.CUSTOMER


class StaffProfile(models.Model):
    class StaffRole(models.TextChoices):
        WAITER = "WAITER", "Waiter"
        CHEF = "CHEF", "Chef"
        FRONT_DESK = "FRONT_DESK", "Front Desk"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="staff_profile")
    staff_role = models.CharField(max_length=20, choices=StaffRole.choices)
    bonus_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return f"{self.user.username} ({self.get_staff_role_display()})"


# ========= MENU / ITEMS ========= #

class MenuCategory(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    name = models.CharField(max_length=150)
    category = models.ForeignKey(MenuCategory, on_delete=models.SET_NULL, null=True, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)  # simple stock count
    is_available = models.BooleanField(default=True)
    rating = models.FloatField(default=0.0)
    order_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.name

    def out_of_stock(self):
        return self.stock <= 0 or not self.is_available


# ========= TABLES / RESERVATIONS / WAITING LIST ========= #

class Table(models.Model):
    name = models.CharField(max_length=50)
    capacity = models.PositiveIntegerField()
    is_occupied = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} (cap {self.capacity})"


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"

    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reservations")
    table = models.ForeignKey(Table, on_delete=models.SET_NULL, null=True, blank=True)
    date = models.DateField()
    time = models.TimeField()
    party_size = models.PositiveIntegerField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        # Ensure date is provided
        if self.date is None:
            raise ValidationError("Please select a reservation date.")
        # Ensure time is provided
        if self.time is None:
            raise ValidationError("Please select a reservation time.")

        # 3-day rule
        today = timezone.localdate()
        min_date = today + timedelta(days=3)

        if self.date < min_date:
            raise ValidationError("Reservations must be made at least 3 days in advance.")

    def __str__(self):
        return f"Reservation #{self.pk} by {self.customer.username}"


class WaitingListEntry(models.Model):
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="waiting_entries")
    party_size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_served = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Waiting: {self.customer.username} ({self.party_size})"


# ========= ORDERS / BILLING ========= #

class Order(models.Model):
    class OrderType(models.TextChoices):
        DINE_IN = "DINE_IN", "Dine-in"
        PICKUP = "PICKUP", "Pickup"
        DELIVERY = "DELIVERY", "Delivery"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class PaymentMethod(models.TextChoices):
        CASH = "CASH", "Cash"
        CARD = "CARD", "Card"
        ONLINE = "ONLINE", "Online"

    customer = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders"
    )  # null for walk-in
    table = models.ForeignKey(Table, on_delete=models.SET_NULL, null=True, blank=True)
    order_type = models.CharField(max_length=15, choices=OrderType.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    payment_method = models.CharField(
        max_length=10, choices=PaymentMethod.choices, null=True, blank=True
    )
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    served_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="served_orders"
    )  # staff
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    # For pickup/delivery info
    pickup_or_delivery = models.CharField(
        max_length=10,
        choices=[("PICKUP", "Pickup"), ("DELIVERY", "Delivery")],
        null=True,
        blank=True,
    )
    delivery_address = models.CharField(max_length=255, blank=True)

    # To avoid giving bonus multiple times for same order
    bonus_counted = models.BooleanField(default=False)

    def __str__(self):
        return f"Order #{self.pk}"

    def recalc_total(self):
        total = sum(item.subtotal for item in self.items.all())
        self.total_amount = total
        self.save(update_fields=["total_amount"])


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    price_at_order = models.DecimalField(max_digits=8, decimal_places=2)

    # flag so stock is only auto-updated once
    stock_updated = models.BooleanField(default=False)

    @property
    def subtotal(self):
        return self.price_at_order * self.quantity

    def __str__(self):
        return f"{self.item.name} x {self.quantity}"


# ========= INVENTORY ========= #

class InventoryItem(models.Model):
    name = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=10)

    def __str__(self):
        return self.name

    def needs_restock(self):
        return self.quantity <= self.reorder_level


class InventoryTransaction(models.Model):
    inventory_item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name="transactions")
    change = models.IntegerField()  # positive for restock, negative for usage
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"{self.change} on {self.inventory_item.name}"


# ========= FEEDBACK ========= #

# ========= FEEDBACK ========= #

class Feedback(models.Model):
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feedbacks")
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="feedbacks")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name="feedbacks")
    rating = models.PositiveIntegerField()  # 1–5
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()
        if self.rating is None:
            raise ValidationError({"rating": "Rating is required."})
        if self.rating < 1:
            raise ValidationError({"rating": "Rating must be at least 1."})
        if self.rating > 5:
            raise ValidationError({"rating": "Rating cannot exceed 5."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Feedback by {self.customer.username} on {self.menu_item.name}"


# ========= SIGNAL CONSTANTS ========= #

BONUS_PER_COMPLETED_ORDER = Decimal("50.00")  # tweak if you want a different bonus


# ========= SIGNALS ========= #

@receiver(post_save, sender=Feedback)
def update_menuitem_rating_on_feedback(sender, instance, **kwargs):
    """
    Auto-update MenuItem.rating whenever feedback is saved.
    Uses average of all feedback ratings for that item.
    """
    menu_item = instance.menu_item
    agg = menu_item.feedbacks.aggregate(
        avg_rating=Avg("rating"),
        count_feedbacks=Count("id"),
    )
    avg_rating = agg["avg_rating"] or 0.0
    menu_item.rating = float(avg_rating)
    # order_count is NOT changed here; that's for orders
    menu_item.save(update_fields=["rating"])


@receiver(post_save, sender=OrderItem)
def update_stock_and_ordercount_on_orderitem(sender, instance, created, **kwargs):
    """
    When an OrderItem is created:
    - Deduct stock from MenuItem
    - Increment MenuItem.order_count
    - Mark this OrderItem as 'stock_updated' to avoid double-updating.
    NOTE:
      Remove manual stock/order_count updates from your views
      to prevent double deduction.
    """
    if not created:
        return
    if instance.stock_updated:
        return

    item = instance.item
    qty = instance.quantity

    # Simple safeguard: don't allow negative stock
    if item.stock >= qty:
        item.stock -= qty
    else:
        # If somehow oversold, stock becomes 0 (you can tweak this behavior)
        item.stock = 0

    item.order_count += qty
    item.save(update_fields=["stock", "order_count"])

    instance.stock_updated = True
    instance.save(update_fields=["stock_updated"])


@receiver(post_save, sender=Order)
def handle_order_completion(sender, instance, created, **kwargs):
    """
    On Order updates:
    - When an order becomes COMPLETED:
        * Update staff bonus (if served_by exists and not already counted)
        * If table exists and is freed in views, auto-seat next suitable waiting customer.
    """
    # We only care about existing orders changing status, not newly created ones
    if created:
        return

    # Only trigger when status is COMPLETED
    if instance.status != Order.Status.COMPLETED:
        return

    # ---- 1) Update staff bonus ----
    if instance.served_by and not instance.bonus_counted:
        try:
            staff_profile = instance.served_by.staff_profile
        except StaffProfile.DoesNotExist:
            staff_profile = None

        if staff_profile:
            staff_profile.bonus_amount += BONUS_PER_COMPLETED_ORDER
            staff_profile.save(update_fields=["bonus_amount"])

        # Mark as counted so bonus is not added again on future saves
        instance.bonus_counted = True
        instance.save(update_fields=["bonus_counted"])

    # ---- 2) Auto-seat waiting list when table is freed ----
    # The view that takes payment is already freeing the table (is_occupied = False),
    # so here we just look for a suitable waiting entry and re-occupy the table.
    table = instance.table
    if table is None:
        return

    # Find earliest waiting list entry that fits this table's capacity
    entry = (
        WaitingListEntry.objects
        .filter(is_served=False, party_size__lte=table.capacity)
        .order_by("created_at")
        .first()
    )

    if entry:
        # Seat this waiting customer at the freed table
        table.is_occupied = True
        table.save(update_fields=["is_occupied"])

        entry.is_served = True
        entry.save(update_fields=["is_served"])
        # Note: We're not auto-creating a new Order here.
        # Staff can now create a dine-in order for this seated customer.
