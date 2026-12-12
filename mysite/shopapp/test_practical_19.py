import json

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.cache.utils import make_template_fragment_key
from django.test import TestCase, RequestFactory
from django.urls import reverse

from .models import Order, Product
from .views import UserOrdersExportView


class UserOrdersCacheTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.owner1 = User.objects.create_user(
            username="customer1",
            first_name="Alice",
        )
        cls.owner2 = User.objects.create_user(
            username="customer2",
            first_name="Bob",
        )
        cls.empty_owner = User.objects.create_user(
            username="customer3",
            first_name="Charlie",
        )

        cls.product1 = Product.objects.create(
            name="Laptop",
            price=1000,
        )
        cls.product2 = Product.objects.create(
            name="Smartphone",
            price=500,
        )

        cls.order1 = Order.objects.create(
            user=cls.owner1,
            delivery_address="First address",
            promocode="FIRST10",
        )
        cls.order1.products.add(cls.product1)

        cls.order2 = Order.objects.create(
            user=cls.owner1,
            delivery_address="Second address",
            promocode="SECOND10",
        )
        cls.order2.products.add(cls.product2)

        cls.order3 = Order.objects.create(
            user=cls.owner2,
            delivery_address="Other address",
            promocode="OTHER20",
        )
        cls.order3.products.add(cls.product2)

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client.force_login(self.owner2)
        self.factory = RequestFactory()

    def orders_url(self, user_id):
        return reverse(
            "shopapp:user_orders",
            kwargs={"user_id": user_id},
        )

    def export_url(self, user_id):
        return reverse(
            "shopapp:user_orders_export",
            kwargs={"user_id": user_id},
        )

    def export_request(self, user_id):
        request = self.factory.get(self.export_url(user_id))
        request.user = self.owner2
        return UserOrdersExportView.as_view()(
            request,
            user_id=user_id,
        )

    def test_orders_list(self):
        response = self.client.get(
            self.orders_url(self.owner1.pk)
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["owner"], self.owner1)
        self.assertContains(response, "Alice")
        self.assertContains(response, "FIRST10")
        self.assertContains(response, "SECOND10")
        self.assertContains(response, "Laptop")
        self.assertNotContains(response, "OTHER20")

    def test_anonymous_list_access(self):
        self.client.logout()
        response = self.client.get(
            self.orders_url(self.owner1.pk)
        )
        self.assertEqual(response.status_code, 302)

    def test_unknown_user_list(self):
        response = self.client.get(
            self.orders_url(999999)
        )
        self.assertEqual(response.status_code, 404)

    def test_empty_orders_list(self):
        response = self.client.get(
            self.orders_url(self.empty_owner.pk)
        )
        self.assertContains(
            response,
            "У пользователя Charlie ещё нет заказов",
        )

    def test_template_fragment_cached(self):
        self.client.get(self.orders_url(self.owner1.pk))

        key = make_template_fragment_key(
            "user_orders",
            [self.owner1.pk],
        )

        fragment = cache.get(key)

        self.assertIsNotNone(fragment)
        self.assertIn("FIRST10", fragment)

        Order.objects.filter(pk=self.order1.pk).update(
            promocode="UPDATED"
        )

        response = self.client.get(
            self.orders_url(self.owner1.pk)
        )

        self.assertContains(response, "FIRST10")
        self.assertNotContains(response, "UPDATED")

    def test_template_cache_isolation(self):
        first = self.client.get(
            self.orders_url(self.owner1.pk)
        )
        second = self.client.get(
            self.orders_url(self.owner2.pk)
        )

        self.assertContains(first, "FIRST10")
        self.assertNotContains(first, "OTHER20")

        self.assertContains(second, "OTHER20")
        self.assertNotContains(second, "FIRST10")

    def test_owner_name_not_cached(self):
        self.client.get(self.orders_url(self.owner1.pk))

        User.objects.filter(pk=self.owner1.pk).update(
            first_name="UpdatedAlice"
        )

        response = self.client.get(
            self.orders_url(self.owner1.pk)
        )

        self.assertContains(response, "UpdatedAlice")
        self.assertContains(response, "FIRST10")

    def test_json_export(self):
        response = self.client.get(
            self.export_url(self.owner1.pk)
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/json",
        )

        orders = response.json()["orders"]

        self.assertEqual(
            [order["pk"] for order in orders],
            [self.order1.pk, self.order2.pk],
        )

        self.assertEqual(
            orders[0]["user"],
            self.owner1.pk,
        )

        self.assertEqual(
            orders[0]["products"],
            [self.product1.pk],
        )

    def test_anonymous_export_access(self):
        self.client.logout()
        response = self.client.get(
            self.export_url(self.owner1.pk)
        )
        self.assertEqual(response.status_code, 302)

    def test_unknown_user_export(self):
        response = self.client.get(
            self.export_url(999999)
        )
        self.assertEqual(response.status_code, 404)

    def test_export_cache_isolation(self):
        first = self.client.get(
            self.export_url(self.owner1.pk)
        ).json()

        second = self.client.get(
            self.export_url(self.owner2.pk)
        ).json()

        self.assertEqual(
            [order["pk"] for order in first["orders"]],
            [self.order1.pk, self.order2.pk],
        )

        self.assertEqual(
            [order["pk"] for order in second["orders"]],
            [self.order3.pk],
        )

    def test_cached_export_without_queries(self):
        first = self.export_request(self.owner1.pk)

        with self.assertNumQueries(0):
            second = self.export_request(self.owner1.pk)

        self.assertEqual(first.content, second.content)

    def test_empty_export_cached_without_queries(self):
        first = self.export_request(self.empty_owner.pk)

        self.assertEqual(
            json.loads(first.content),
            {"orders": []},
        )

        with self.assertNumQueries(0):
            second = self.export_request(
                self.empty_owner.pk
            )

        self.assertEqual(first.content, second.content)

    def test_export_cache_refresh(self):
        first = self.export_request(self.owner1.pk)

        Order.objects.filter(pk=self.order1.pk).update(
            promocode="UPDATED"
        )

        second = self.export_request(self.owner1.pk)
        self.assertEqual(first.content, second.content)

        cache.delete(
            f"user_orders_export:{self.owner1.pk}"
        )

        third = self.export_request(self.owner1.pk)

        self.assertEqual(
            json.loads(third.content)["orders"][0]["promocode"],
            "UPDATED",
        )
