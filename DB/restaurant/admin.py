# restaurant/admin.py
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.contrib import admin
from django.template.response import TemplateResponse
from django.urls import path
from django.conf import settings
from django.templatetags.static import static
from .models import (
    User,
    StaffProfile,
    MenuCategory,
    MenuItem,
    Table,
    Reservation,
    WaitingListEntry,
    Order,
    OrderItem,
    InventoryItem,
    InventoryTransaction,
    Feedback,
)


# ======================
# USER & STAFF
# ======================

@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    model = User

    # fields shown in the list
    list_display = ("username", "email", "role", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff")

    search_fields = ("username", "email")
    ordering = ("username",)

    # use Django's built-in fieldsets so password section appears
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Role Information", {"fields": ("role",)}),
    )

    # include role in the "Add user" screen
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("Role Information", {"fields": ("role",)}),
    )


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "staff_role", "bonus_amount")
    list_filter = ("staff_role",)
    search_fields = ("user__username",)


# ======================
# MENU ITEMS
# ======================

@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "stock", "order_count", "rating", "is_available")
    list_filter = ("category", "is_available")
    search_fields = ("name", "category__name")
    list_editable = ("price", "stock", "is_available")


# ======================
# TABLES / WAITING LIST / RESERVATIONS
# ======================

@admin.register(Table)
class TableAdmin(admin.ModelAdmin):
    list_display = ("name", "capacity", "is_occupied")
    list_filter = ("is_occupied", "capacity")
    search_fields = ("name",)


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("customer", "date", "time", "party_size", "status", "table")
    list_filter = ("status", "date")
    search_fields = ("customer__username",)


@admin.register(WaitingListEntry)
class WaitingListEntryAdmin(admin.ModelAdmin):
    list_display = ("customer", "party_size", "created_at", "is_served")
    list_filter = ("is_served",)
    search_fields = ("customer__username",)


# ======================
# ORDER + ORDER ITEMS
# ======================

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 1
    fields = ("item", "quantity", "price_at_order")
    autocomplete_fields = ["item"]
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order_type",
        "customer",
        "served_by",
        "status",
        "total_amount",
        "payment_method",
        "created_at",
        "paid_at",
    )
    list_filter = ("order_type", "status", "payment_method", "created_at")
    search_fields = ("customer__username", "served_by__username", "id")
    readonly_fields = ("total_amount", "paid_at", "created_at")
    inlines = [OrderItemInline]


# ======================
# INVENTORY
# ======================

@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("name", "quantity", "reorder_level", "needs_restock")
    list_filter = ("quantity",)
    search_fields = ("name",)


@admin.register(InventoryTransaction)
class InventoryTransactionAdmin(admin.ModelAdmin):
    list_display = ("inventory_item", "change", "performed_by", "created_at", "note")
    list_filter = ("created_at",)
    search_fields = ("inventory_item__name", "performed_by__username")


# ======================
# FEEDBACK
# ======================

class FeedbackAdminForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = '__all__'
    
    def clean_rating(self):
        rating = self.cleaned_data.get('rating')
        if rating is None:
            raise forms.ValidationError("Rating is required.")
        if rating < 1 or rating > 5:
            raise forms.ValidationError("Rating must be between 1 and 5.")
        return rating


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    form = FeedbackAdminForm
    list_display = ("customer", "menu_item", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("customer__username", "menu_item__name")
    
    def save_model(self, request, obj, form, change):
        try:
            obj.full_clean()
            super().save_model(request, obj, form, change)
        except ValidationError as e:
            messages.error(request, f"Validation error: {e}")
            raise


# ======================
# ADMIN THEME
# ======================

# Override admin base_site to add custom CSS
admin.site.site_header = "Royal Dine Administration"
admin.site.site_title = "Royal Dine Admin"
admin.site.index_title = "Welcome to Royal Dine Administration"
