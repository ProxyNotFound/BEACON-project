from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.db import connection
from django.test import Client, TestCase
from django.urls import reverse

from apps.core.services.auth_service import OPERATOR_GROUP_NAME
from apps.core.tests.test_views_and_flows import FORBIDDEN_UI_PATTERN, strip_html_tags_and_scripts


class SelfRegistrationAndRoleTests(TestCase):
    def setUp(self):
        self.register_url = reverse("register")
        self.login_url = reverse("login")
        self.logout_url = reverse("logout")
        self.dashboard_url = reverse("dashboard")
        self.users_url = reverse("user_management")

        self.admin_user = User.objects.create_superuser(
            username="admin_beacon",
            email="admin@beacon.local",
            password="StrongAdminPassword!99",
        )

    def _valid_payload(self, **overrides):
        data = {
            "full_name": "Budi Operator",
            "username": "budi_operator",
            "email": "budi.operator@example.com",
            "password1": "BeaconStrongPass!2026",
            "password2": "BeaconStrongPass!2026",
        }
        data.update(overrides)
        return data

    def test_postgresql_database_and_persistent_session_settings(self):
        self.assertEqual(connection.vendor, "postgresql")
        self.assertEqual(settings.SESSION_ENGINE, "django.contrib.sessions.backends.db")
        self.assertFalse(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        # Must NOT be limited to 14 days (1,209,600 seconds)
        self.assertGreater(settings.SESSION_COOKIE_AGE, 1209600)

    def test_register_and_login_pages_render_cleanly(self):
        for url in (self.register_url, self.login_url):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            visible = strip_html_tags_and_scripts(resp.content.decode("utf-8"))
            self.assertIsNone(FORBIDDEN_UI_PATTERN.search(visible))

    def test_1_to_4_register_persists_to_postgres_and_login_works(self):
        resp = self.client.post(self.register_url, self._valid_payload())
        self.assertRedirects(resp, self.login_url)

        user = User.objects.get(username="budi_operator")
        self.assertEqual(user.first_name, "Budi")
        self.assertEqual(user.last_name, "Operator")
        self.assertEqual(user.email, "budi.operator@example.com")
        # Password must be hashed, never plaintext
        self.assertNotEqual(user.password, "BeaconStrongPass!2026")
        self.assertTrue(user.check_password("BeaconStrongPass!2026"))
        # Must NEVER be granted staff or superuser
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.is_active)
        self.assertTrue(user.groups.filter(name=OPERATOR_GROUP_NAME).exists())

        # User can immediately log in using username and password (Remember Me checked)
        login_resp = self.client.post(
            self.login_url,
            {
                "username": "budi_operator",
                "password": "BeaconStrongPass!2026",
                "remember_me": "on",
            },
        )
        self.assertRedirects(login_resp, self.dashboard_url)

        # Session is stored in PostgreSQL django_session and expires > 14 days
        session_key = self.client.session.session_key
        self.assertIsNotNone(session_key)
        self.assertTrue(Session.objects.filter(session_key=session_key).exists())
        self.assertFalse(self.client.session.get_expire_at_browser_close())
        self.assertGreater(self.client.session.get_expiry_age(), 1209600)

        # Simulate browser reopen / server restart using a fresh Client with the same session cookie
        fresh_client = Client()
        fresh_client.cookies[settings.SESSION_COOKIE_NAME] = session_key
        dash_resp = fresh_client.get(self.dashboard_url)
        self.assertEqual(dash_resp.status_code, 200)

        # User can also log in using case-insensitive email
        email_client = Client()
        email_login = email_client.post(
            self.login_url,
            {
                "username": "BUDI.OPERATOR@EXAMPLE.COM",
                "password": "BeaconStrongPass!2026",
                "remember_me": "on",
            },
        )
        self.assertRedirects(email_login, self.dashboard_url)
        self.assertEqual(email_client.get(self.dashboard_url).status_code, 200)

    def test_username_with_at_symbol_rejected(self):
        resp = self.client.post(
            self.register_url,
            self._valid_payload(username="budi@operator"),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="budi@operator").exists())
        self.assertContains(resp, "Username tidak boleh mengandung karakter")

    def test_remember_me_unchecked_expires_at_browser_close(self):
        self.client.post(self.register_url, self._valid_payload())
        resp = self.client.post(
            self.login_url,
            {
                "username": "budi_operator",
                "password": "BeaconStrongPass!2026",
            },
        )
        self.assertRedirects(resp, self.dashboard_url)
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_export_database_sql_command_sanitizes_passwords_and_sessions(self):
        import tempfile
        from pathlib import Path
        from django.core.management import call_command

        self.client.post(self.register_url, self._valid_payload())
        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / "database.sql"
            call_command("export_database_sql", output=str(out_file))
            sql_text = out_file.read_text(encoding="utf-8")
            self.assertIn("BUKAN UNTUK BACKUP", sql_text)
            self.assertIn('CREATE TABLE "core_location"', sql_text)
            self.assertIn('CREATE TABLE "auth_user"', sql_text)
            self.assertIn("[DISEMBUNYIKAN]", sql_text)
            self.assertNotIn("pbkdf2_sha256$", sql_text)
            self.assertIn("django_session sengaja tidak disertakan", sql_text)

    def test_5_duplicate_username_rejected(self):
        self.client.post(self.register_url, self._valid_payload())
        resp = self.client.post(
            self.register_url,
            self._valid_payload(
                username="BUDI_OPERATOR",
                email="other@example.com",
            ),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(User.objects.filter(username__iexact="budi_operator").count(), 1)
        self.assertContains(resp, "Username ini sudah digunakan")

    def test_6_duplicate_email_rejected(self):
        self.client.post(self.register_url, self._valid_payload())
        resp = self.client.post(
            self.register_url,
            self._valid_payload(
                username="another_user",
                email="BUDI.OPERATOR@EXAMPLE.COM",
            ),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="another_user").exists())
        self.assertContains(resp, "Email ini sudah terdaftar")

    def test_7_mismatched_passwords_rejected(self):
        resp = self.client.post(
            self.register_url,
            self._valid_payload(password2="DifferentPass!2026"),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="budi_operator").exists())
        self.assertContains(resp, "Konfirmasi password tidak cocok")

    def test_8_weak_passwords_rejected_by_django_validators(self):
        for weak in ("12345", "12345678", "password"):
            resp = self.client.post(
                self.register_url,
                self._valid_payload(password1=weak, password2=weak),
            )
            self.assertEqual(resp.status_code, 200)
            self.assertFalse(User.objects.filter(username="budi_operator").exists())

    def test_9_and_10_logout_and_relogin_work(self):
        self.client.post(self.register_url, self._valid_payload())
        self.client.login(username="budi_operator", password="BeaconStrongPass!2026")
        self.assertEqual(self.client.get(self.dashboard_url).status_code, 200)

        old_key = self.client.session.session_key
        logout_resp = self.client.post(self.logout_url)
        self.assertRedirects(logout_resp, reverse("landing"))
        self.assertFalse(Session.objects.filter(session_key=old_key).exists())
        self.assertEqual(self.client.get(self.dashboard_url).status_code, 302)

        # User can log back in after logout
        relogin_resp = self.client.post(
            self.login_url,
            {"username": "budi_operator", "password": "BeaconStrongPass!2026"},
        )
        self.assertRedirects(relogin_resp, self.dashboard_url)
        self.assertEqual(self.client.get(self.dashboard_url).status_code, 200)

    def test_operator_cannot_access_admin_or_escalate_role(self):
        self.client.post(self.register_url, self._valid_payload())
        self.client.login(username="budi_operator", password="BeaconStrongPass!2026")

        admin_resp = self.client.get("/admin/")
        self.assertEqual(admin_resp.status_code, 302)
        self.assertIn("/admin/login/", admin_resp.url)

        users_get = self.client.get(self.users_url)
        self.assertEqual(users_get.status_code, 403)

        user = User.objects.get(username="budi_operator")
        users_post = self.client.post(
            self.users_url,
            {"user_id": user.pk, "action": "set_role", "role": "Administrator"},
        )
        self.assertEqual(users_post.status_code, 403)
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_superuser_intact_and_can_manage_other_user_but_not_self(self):
        self.client.post(self.register_url, self._valid_payload())
        operator = User.objects.get(username="budi_operator")

        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get(self.users_url).status_code, 200)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

        self.client.post(
            self.users_url,
            {"user_id": operator.pk, "action": "set_role", "role": "Administrator"},
        )
        operator.refresh_from_db()
        self.assertTrue(operator.is_staff)

        self.client.post(
            self.users_url,
            {"user_id": self.admin_user.pk, "action": "set_role", "role": "Operator"},
        )
        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.is_superuser)
