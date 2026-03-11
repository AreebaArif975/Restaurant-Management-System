from django.test import TestCase, Client
from django.urls import reverse
from django.core.exceptions import ValidationError  # ADD THIS LINE
from restaurant.models import User, InventoryItem, Order, MenuItem, Feedback, MenuCategory
from decimal import Decimal


class InventoryTests(TestCase):
    def setUp(self):
        self.inv_manager = User.objects.create_user(
            username='invmanager',
            password='test123',
            role=User.Role.INVENTORY_MANAGER,
            is_active=True
        )
        self.client = Client()
        self.client.login(username='invmanager', password='test123')

    def test_add_inventory_item(self):
        response = self.client.post(reverse('restaurant:add_inventory_item'), {
            'name': 'Tomatoes',
            'quantity': 100,
            'reorder_level': 20
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(InventoryItem.objects.filter(name='Tomatoes').exists())

    def test_edit_inventory_item(self):
        item = InventoryItem.objects.create(name='Onions', quantity=50, reorder_level=10)
        response = self.client.post(
            reverse('restaurant:edit_inventory_item', args=[item.id]),
            {'name': 'Onions', 'quantity': 75, 'reorder_level': 15}
        )
        item.refresh_from_db()
        self.assertEqual(item.quantity, 75)


class FeedbackTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='customer1',
            password='test123',
            role=User.Role.CUSTOMER,
            is_active=True
        )
        self.category = MenuCategory.objects.create(name='Main')
        self.item = MenuItem.objects.create(
            name='Burger', 
            category=self.category,
            price=Decimal('10.00'),
            stock=10
        )
        self.order = Order.objects.create(
            customer=self.customer,
            order_type=Order.OrderType.PICKUP,
            status=Order.Status.COMPLETED,
            total_amount=Decimal('10.00')
        )
        self.client = Client()
        self.client.login(username='customer1', password='test123')

    def test_feedback_rating_validation(self):
        feedback = Feedback(
            customer=self.customer,
            order=self.order,
            menu_item=self.item,
            rating=6
        )
        with self.assertRaises(ValidationError):
            feedback.full_clean()

    def test_feedback_form_restricts_items(self):
        response = self.client.get(
            reverse('restaurant:leave_feedback', args=[self.order.id])
        )
        self.assertEqual(response.status_code, 200)