# restaurant/forms.py

from django import forms
from django.utils import timezone

from .models import User, Reservation, Feedback, MenuItem, Order, InventoryItem


# ======================
# CUSTOMER REGISTRATION
# ======================

class CustomerRegistrationForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput
    )
    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput
    )

    class Meta:
        model = User
        fields = ["username", "email"]

    def clean_password2(self):
        pw1 = self.cleaned_data.get("password1")
        pw2 = self.cleaned_data.get("password2")

        if pw1 and pw2 and pw1 != pw2:
            raise forms.ValidationError("Passwords do not match.")
        return pw2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.CUSTOMER
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


# ======================
# RESERVATION FORM
# ======================

class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ["date", "time", "party_size"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }

    def clean_date(self):
        date = self.cleaned_data["date"]
        today = timezone.localdate()
        min_date = today + timezone.timedelta(days=3)

        if date < min_date:
            raise forms.ValidationError(
                "Reservations must be made at least 3 days in advance."
            )

        return date


# ======================
# ORDER CREATION FORM
# ======================

class OrderCreateForm(forms.Form):
    """
    Used for both dine-in and online food orders.
    Contains:
        menu_items: Multiple menu items
        quantities: comma-separated quantities (validated here)
    """
    menu_items = forms.ModelMultipleChoiceField(
        queryset=MenuItem.objects.filter(is_available=True, stock__gt=0),
        widget=forms.CheckboxSelectMultiple,
        required=True,
        label="Items"
    )

    quantities = forms.CharField(
        required=True,
        help_text="Enter quantities matching selected items (e.g. 1,2,1)."
    )

    # ----------------------
    # VALIDATION
    # ----------------------

    def clean_quantities(self):
        quantities_str = self.cleaned_data.get("quantities", "").strip()

        if not quantities_str:
            raise forms.ValidationError("Quantities are required.")

        # Parse integers
        try:
            quantities = [int(q.strip()) for q in quantities_str.split(",") if q.strip()]
        except ValueError:
            raise forms.ValidationError("All quantities must be integers.")

        # Validate positive
        for q in quantities:
            if q <= 0:
                raise forms.ValidationError("Quantities must be positive numbers.")

        return quantities  # temporarily return list

    def clean(self):
        cleaned = super().clean()

        items = cleaned.get("menu_items")
        quantities = cleaned.get("quantities")  # list returned by clean_quantities()

        if items and quantities:
            if len(items) != len(quantities):
                raise forms.ValidationError(
                    "The number of quantities must match the number of selected items."
                )

        return cleaned


# ======================
# PAYMENT FORM (OPTIONAL USE)
# ======================

class PaymentMethodForm(forms.Form):
    payment_method = forms.ChoiceField(
        choices=[
            (Order.PaymentMethod.CASH, "Cash"),
            (Order.PaymentMethod.CARD, "Card"),
            (Order.PaymentMethod.ONLINE, "Online"),
        ],
        widget=forms.RadioSelect
    )

    def clean_payment_method(self):
        method = self.cleaned_data["payment_method"]
        if method not in [
            Order.PaymentMethod.CASH,
            Order.PaymentMethod.CARD,
            Order.PaymentMethod.ONLINE,
        ]:
            raise forms.ValidationError("Invalid payment method.")
        return method


# ======================
# FEEDBACK FORM
# ======================

class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["menu_item", "rating", "comment"]
        widgets = {
            "rating": forms.NumberInput(attrs={"min": 1, "max": 5, "required": True, "step": 1, "class": "form-control"}),
            "comment": forms.Textarea(attrs={"rows": 3, "placeholder": "Optional: Share your experience", "class": "form-control"}),
        }

    def __init__(self, *args, order=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Restrict menu items to those in the order
        if order:
            item_ids = order.items.values_list('item_id', flat=True)
            self.fields['menu_item'].queryset = MenuItem.objects.filter(id__in=item_ids)

    def clean_rating(self):
        rating = self.cleaned_data.get("rating")
        if rating is None:
            raise forms.ValidationError("Rating is required.")
        if rating < 1 or rating > 5:
            raise forms.ValidationError("Rating must be between 1 and 5.")
        return rating

# ======================
# INVENTORY ITEM FORM
# ======================

class InventoryItemForm(forms.ModelForm):
    class Meta:
        model = InventoryItem
        fields = ["name", "quantity", "reorder_level"]
        widgets = {
            "quantity": forms.NumberInput(attrs={"min": 0}),
            "reorder_level": forms.NumberInput(attrs={"min": 0}),
        }

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if quantity < 0:
            raise forms.ValidationError("Quantity cannot be negative.")
        return quantity

    def clean_reorder_level(self):
        reorder_level = self.cleaned_data["reorder_level"]
        if reorder_level < 0:
            raise forms.ValidationError("Reorder level cannot be negative.")
        return reorder_level