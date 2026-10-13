import shutil
import tempfile
from http import HTTPStatus

from django.test import TestCase, override_settings
from django.urls import reverse

from .models import User

TEMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class UsersTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def make_user(self, email="a@example.com", **kwargs):
        defaults = {"name": "Анна", "surname": "Смирнова"}
        defaults.update(kwargs)
        return User.objects.create_user(email=email, password="pass12345", **defaults)

    def test_avatar_is_generated_on_create(self):
        user = self.make_user()
        self.assertTrue(user.avatar.name.startswith("avatars/"))
        self.assertTrue(user.avatar.name.endswith(".png"))

    def test_register_creates_user_and_redirects_to_login(self):
        response = self.client.post(
            reverse("users:register"),
            {
                "name": "Иван",
                "surname": "Петров",
                "email": "ivan@example.com",
                "password": "secret123",
            },
        )
        self.assertRedirects(response, reverse("users:login"))
        user = User.objects.get(email="ivan@example.com")
        self.assertTrue(user.check_password("secret123"))
        self.assertTrue(user.avatar)

    def test_register_rejects_duplicate_email(self):
        self.make_user("dup@example.com")
        response = self.client.post(
            reverse("users:register"),
            {
                "name": "X",
                "surname": "Y",
                "email": "DUP@example.com",
                "password": "secret123",
            },
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(User.objects.count(), 1)

    def test_login_success_and_failure(self):
        self.make_user("login@example.com")
        bad = self.client.post(
            reverse("users:login"), {"email": "login@example.com", "password": "x"}
        )
        self.assertContains(bad, "Неверный email или пароль")
        ok = self.client.post(
            reverse("users:login"), {"email": "login@example.com", "password": "pass12345"}
        )
        self.assertRedirects(ok, reverse("projects:list"), fetch_redirect_response=False)

    def test_logout(self):
        user = self.make_user()
        self.client.force_login(user)
        response = self.client.get(reverse("users:logout"))
        self.assertRedirects(response, reverse("projects:list"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_edit_profile_requires_login(self):
        response = self.client.get(reverse("users:edit_profile"))
        self.assertEqual(response.status_code, HTTPStatus.FOUND)

    def test_edit_profile_normalizes_phone(self):
        user = self.make_user()
        self.client.force_login(user)
        response = self.client.post(
            reverse("users:edit_profile"),
            {
                "name": "Анна",
                "surname": "Смирнова",
                "about": "Привет",
                "phone": "89991234567",
                "github_url": "https://github.com/anna",
            },
        )
        self.assertRedirects(
            response, reverse("users:detail", args=[user.id]), fetch_redirect_response=False
        )
        user.refresh_from_db()
        self.assertEqual(user.phone, "+79991234567")

    def test_phone_must_be_unique_across_formats(self):
        self.make_user("one@example.com", phone="+79991234567")
        user = self.make_user("two@example.com")
        self.client.force_login(user)
        response = self.client.post(
            reverse("users:edit_profile"),
            {
                "name": "Анна",
                "surname": "Смирнова",
                "phone": "89991234567",
            },
        )
        self.assertContains(response, "уже используется")

    def test_phone_format_validation(self):
        user = self.make_user()
        self.client.force_login(user)
        for bad in ("12345", "+7999123456", "+89991234567", "8999abc4567"):
            response = self.client.post(
                reverse("users:edit_profile"),
                {
                    "name": "Анна",
                    "surname": "Смирнова",
                    "phone": bad,
                },
            )
            self.assertContains(response, "Номер телефона должен быть в формате", msg_prefix=bad)

    def test_github_url_must_point_to_github(self):
        user = self.make_user()
        self.client.force_login(user)
        for bad in ("https://example.com/anna", "not a url"):
            response = self.client.post(
                reverse("users:edit_profile"),
                {
                    "name": "Анна",
                    "surname": "Смирнова",
                    "github_url": bad,
                },
            )
            self.assertEqual(response.status_code, HTTPStatus.OK, bad)
            user.refresh_from_db()
            self.assertEqual(user.github_url, "")

    def test_change_password(self):
        user = self.make_user()
        self.client.force_login(user)
        response = self.client.post(
            reverse("users:change_password"),
            {
                "old_password": "pass12345",
                "new_password1": "newpass98765",
                "new_password2": "newpass98765",
            },
        )
        self.assertRedirects(
            response, reverse("users:detail", args=[user.id]), fetch_redirect_response=False
        )
        user.refresh_from_db()
        self.assertTrue(user.check_password("newpass98765"))

    def test_users_list_pagination_and_order(self):
        for i in range(13):
            self.make_user(f"u{i}@example.com")
        response = self.client.get(reverse("users:list"))
        self.assertEqual(len(response.context["page_obj"]), 12)
        self.assertEqual(response.context["page_obj"][0].email, "u12@example.com")
        self.assertEqual(
            len(self.client.get(reverse("users:list"), {"page": 2}).context["page_obj"]), 1
        )

    def test_user_detail_is_public(self):
        user = self.make_user()
        response = self.client.get(reverse("users:detail", args=[user.id]))
        self.assertContains(response, "Анна Смирнова")
        self.assertEqual(
            self.client.get(reverse("users:detail", args=[9999])).status_code, HTTPStatus.NOT_FOUND
        )
