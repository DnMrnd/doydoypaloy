from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase

from accounts.models import StaffProfile, StudentProfile, User
from documents.models import DocumentRequirement, DocumentType, ReleaseMethod
from .models import DocumentRequest, Notification, ReleaseTransaction, Status

PASSWORD = "example-!Tango-4592"


def png():
    data = BytesIO()
    Image.new("RGB", (12, 10), "white").save(data, "PNG")
    return SimpleUploadedFile("proof.png", data.getvalue(), "image/png")


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class RecordsTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user("student_one", password=PASSWORD)
        cls.profile = StudentProfile.objects.create(
            user=cls.student, student_id="T001", program="BSIT", year_level=1, department="Computing",
        )
        cls.other = User.objects.create_user("student_two", password=PASSWORD)
        StudentProfile.objects.create(
            user=cls.other, student_id="T002", program="BSIT", year_level=1, department="Computing",
        )
        cls.staff = User.objects.create_user("records_one", password=PASSWORD, role=User.Role.RECORDS)
        StaffProfile.objects.create(user=cls.staff, can_review_queue=True, can_assign=True)
        cls.outsider = User.objects.create_user("records_two", password=PASSWORD, role=User.Role.RECORDS)
        StaffProfile.objects.create(user=cls.outsider)
        cls.admin = User.objects.create_superuser("records_admin", password=PASSWORD)
        cls.document = DocumentType.objects.create(name="Certificate of Enrollment", description="Enrollment")
        cls.requirement = DocumentRequirement.objects.create(document=cls.document, name="Proof")
        cls.method = ReleaseMethod.objects.create(name="Counter")
        cls.representative = ReleaseMethod.objects.create(name="Representative", identification_required=True)
        for user in (cls.student, cls.other, cls.staff, cls.outsider, cls.admin):
            Token.objects.create(user=user)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        media = override_settings(MEDIA_ROOT=temp.name)
        media.enable()
        self.addCleanup(media.disable)

    def as_user(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.get(user=user).key}")
        return client

    def submit(self, *, client=None, key=None, filename=None, purpose="Scholarship", extra=None):
        data = {
            "document": self.document.pk,
            "copies": 1,
            "purpose": purpose,
            "idempotency_key": str(key or uuid4()),
            "requirement_ids": f"[{self.requirement.pk}]",
            "files": [filename or png()],
        }
        data.update(extra or {})
        return (client or self.as_user(self.student)).post("/api/requests/", data, format="multipart")

    def test_registration_profile_password_and_login(self):
        data = {
            "username": "new_student", "password": PASSWORD, "student_id": "T003",
            "first_name": "Maria", "last_name": "Cruz", "email": "maria@example.test",
            "program": "BSIT", "year_level": 2, "department": "Computing", "role": "admin",
        }
        registered = self.client.post("/api/auth/register/", data, format="json")
        self.assertEqual(registered.status_code, 201, registered.data)
        self.assertEqual(registered.data["role"], "student")
        self.assertEqual(self.client.post("/api/auth/register/", data, format="json").status_code, 400)
        sign_in = self.client.post("/api/auth/login/", {"username": data["username"], "password": PASSWORD})
        self.assertEqual(sign_in.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {sign_in.data['token']}")
        edited = self.client.patch("/api/students/profile/", {"student_id": "T001", "contact_number": "5550100"})
        self.assertEqual(edited.data["student_id"], "T003")
        self.assertEqual(edited.data["contact_number"], "5550100")
        self.assertEqual(self.client.post("/api/auth/change-password/", {
            "current_password": PASSWORD, "password": "different-!Zebra-9867",
        }).status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_catalog_and_pagination(self):
        DocumentType.objects.create(name="Inactive", active=False)
        student = self.as_user(self.student)
        catalog = student.get("/api/documents/")
        self.assertEqual(catalog.data["count"], 1)
        self.assertEqual(catalog.data["results"][0]["requirements"][0]["name"], "Proof")
        self.assertEqual(student.get(f"/api/documents/{self.document.pk}/requirements/").status_code, 200)
        for _ in range(21):
            self.assertEqual(self.submit(client=student).status_code, 201)
        results = student.get("/api/requests/?q=Enrollment")
        self.assertEqual(results.data["count"], 21)
        self.assertEqual(len(results.data["results"]), 20)
        self.assertIsNotNone(results.data["next"])
        self.assertEqual(student.get("/api/requests/?status=released").data["count"], 0)

    def test_submission_idempotency_and_required_files(self):
        key = uuid4()
        first = self.submit(key=key)
        self.assertEqual(first.status_code, 201, first.data)
        self.assertRegex(first.data["request_number"], r"^SDR-\d{4}-\d{6,}$")
        self.assertEqual(self.submit(key=key).status_code, 200)
        self.assertEqual(self.submit(key=key, purpose="Other").status_code, 409)
        next_request = self.submit()
        self.assertNotEqual(next_request.data["request_number"], first.data["request_number"])
        self.assertEqual(DocumentRequest.objects.count(), 2)
        self.assertEqual(self.submit(extra={"files": [], "requirement_ids": "[]"}).status_code, 400)
        self.assertEqual(self.submit(extra={"copies": 9}).status_code, 400)
        invalid = SimpleUploadedFile("invalid.png", b"ordinary text", "image/png")
        self.assertEqual(self.submit(filename=invalid).status_code, 400)
        invalid = SimpleUploadedFile("plain.txt", b"abc", "text/plain")
        self.assertEqual(self.submit(filename=invalid).status_code, 400)

    def test_object_access_and_attachment_download(self):
        item = self.submit().data
        request_path = f"/api/requests/{item['id']}/"
        attachment_path = f"/api/attachments/{item['attachments'][0]['id']}/"
        self.assertEqual(self.client.get(attachment_path).status_code, 401)
        for unauthorized in (self.other, self.outsider):
            client = self.as_user(unauthorized)
            self.assertEqual(client.get(request_path).status_code, 404)
            self.assertEqual(client.get(attachment_path).status_code, 404)
        owner = self.as_user(self.student)
        download = owner.get(attachment_path)
        self.assertEqual(download.status_code, 200)
        self.assertIn("attachment", download["Content-Disposition"])
        self.assertTrue(b"".join(download.streaming_content).startswith(b"\x89PNG"))
        self.assertEqual(owner.delete(attachment_path).status_code, 400)
        self.assertEqual(owner.post(request_path + "verify/").status_code, 403)
        self.assertEqual(owner.get("/api/dashboard/admin/").status_code, 403)
        self.assertEqual(owner.patch(request_path, {"status": "released"}).data["status"], Status.SUBMITTED)
        notice = Notification.objects.get(request_id=item["id"])
        self.assertEqual(self.as_user(self.other).patch(f"/api/notifications/{notice.pk}/read/").status_code, 404)

    def test_rejection_correction_and_expiration(self):
        first = self.submit().data
        prefix = f"/api/requests/{first['id']}/"
        staff = self.as_user(self.staff)
        self.assertEqual(staff.post(prefix + "verify/").status_code, 200)
        self.assertEqual(staff.post(prefix + "reject/").status_code, 400)
        self.assertEqual(staff.post(prefix + "reject/", {"remarks": "Image is unreadable."}).status_code, 200)
        correction = self.submit(extra={"corrected_from": first["id"]})
        self.assertEqual(correction.status_code, 201, correction.data)
        self.assertEqual(correction.data["corrected_from"], first["id"])
        student = self.as_user(self.student)
        self.assertEqual(student.get("/api/notifications/unread-count/").data["count"], 4)
        self.assertEqual(student.post("/api/notifications/read-all/").status_code, 204)
        self.assertEqual(student.get("/api/notifications/unread-count/").data["count"], 0)
        Token.objects.filter(user=self.student).update(created=timezone.now() - timedelta(days=2))
        self.assertEqual(student.get("/api/auth/me/").status_code, 401)

    def test_api_submission_to_web_release_and_mobile_history(self):
        created = self.submit()
        self.assertEqual(created.status_code, 201, created.data)
        pk = created.data["id"]
        web = Client(enforce_csrf_checks=True)
        self.assertEqual(web.get("/").status_code, 302)
        login = web.get("/login/")
        self.assertContains(login, "University Records")
        self.assertEqual(login["Referrer-Policy"], "same-origin")
        self.assertNotContains(login, '<meta name="referrer" content="no-referrer">')
        credentials = {
            "username": self.staff.username, "password": PASSWORD,
            "csrfmiddlewaretoken": web.cookies["csrftoken"].value,
        }
        self.assertEqual(web.post("/login/", credentials, HTTP_ORIGIN="null").status_code, 403)
        self.assertEqual(web.post("/login/", credentials, HTTP_ORIGIN="http://testserver").status_code, 302)
        self.assertContains(web.get("/requests/"), created.data["request_number"])
        self.assertContains(web.get(f"/requests/{pk}/"), "proof.png")

        def perform(action, **fields):
            fields["csrfmiddlewaretoken"] = web.cookies["csrftoken"].value
            return web.post(f"/requests/{pk}/{action}/", fields, follow=True)

        self.assertEqual(web.post(f"/requests/{pk}/verify/").status_code, 403)
        staff = self.as_user(self.staff)
        base = f"/api/requests/{pk}/"
        self.assertEqual(staff.post(base + "process/", {"complete": True}).status_code, 409)
        self.assertContains(perform("verify"), "Verification started")
        self.assertEqual(staff.post(base + "process/", {"complete": False}).status_code, 400)
        self.assertContains(perform("assign", assignee=self.staff.pk), "Assignment saved")
        self.assertContains(perform("process", complete="on"), "Verification accepted")
        self.assertContains(perform("note", text="Private note."), "Internal note added")
        self.assertContains(perform("ready-for-release", release_instructions="Collect at window 3."), "window 3")
        self.assertEqual(ReleaseTransaction.objects.count(), 0)
        self.assertContains(perform("release", recipient="Representative", method=self.representative.pk,
                                    confirmed="on"), "Identification is required")
        self.assertContains(perform("release", recipient="Maria Cruz", method=self.method.pk, confirmed="on"),
                            "Release recorded")
        self.assertEqual(staff.post(base + "release/", {
            "recipient": "Maria Cruz", "method": self.method.pk, "confirmed": True,
        }).status_code, 409)
        self.assertEqual(ReleaseTransaction.objects.count(), 1)
        mobile = self.as_user(self.student)
        detail = mobile.get(base).data
        self.assertEqual(detail["status"], Status.RELEASED)
        self.assertEqual([entry["current"] for entry in detail["history"]], [
            Status.SUBMITTED, Status.VERIFICATION, Status.PROCESSING, Status.READY, Status.RELEASED,
        ])
        self.assertEqual(detail["release_instructions"], "Collect at window 3.")
        self.assertNotContains(mobile.get(base), "Private note")
        self.assertEqual(mobile.get("/api/notifications/unread-count/").data["count"], 5)
        admin = self.as_user(self.admin)
        self.assertEqual(admin.get("/api/dashboard/admin/").data["statuses"][Status.RELEASED], 1)
        self.assertEqual(staff.get("/api/reports/processing-time/").data["released_count"], 1)
        report = web.get("/reports/?export=csv")
        self.assertEqual(report["Content-Type"], "text/csv; charset=utf-8")
        self.assertContains(report, created.data["request_number"])
        self.assertContains(web.get("/reports/"), "Reports and analytics")
        self.assertEqual(web.get("/management/").status_code, 302)
        web.force_login(self.admin)
        self.assertContains(web.get("/management/"), "Audit logs")

    def test_openapi_schema_and_office_routes(self):
        schema = self.client.get("/api/schema/", HTTP_ACCEPT="application/json")
        self.assertEqual(schema.status_code, 200)
        self.assertIn("/api/requests/{id}/release/", schema.json()["paths"])
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)
        web = Client()
        web.force_login(self.student)
        self.assertEqual(web.get("/").status_code, 403)

    def test_admin_can_create_and_deactivate_a_records_account(self):
        web = Client()
        office_admin = User.objects.create_user("office_admin", password=PASSWORD, role=User.Role.ADMIN)
        web.force_login(office_admin)
        add = "/management/accounts/user/add/"
        self.assertContains(web.get(add), "Records personnel")
        response = web.post(add, {
            "username": "new_records", "role": User.Role.RECORDS, "is_active": "on",
            "usable_password": "true", "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertEqual(response.status_code, 302, response.content.decode()[:1000])
        created = User.objects.get(username="new_records")
        self.assertTrue(created.check_password(PASSWORD))
        self.assertFalse(created.staff_profile.can_review_queue)
        token = Token.objects.create(user=created)
        response = web.post(f"/management/accounts/user/{created.pk}/change/", {
            "username": created.username, "role": User.Role.RECORDS,
            "staff_profile-TOTAL_FORMS": "1", "staff_profile-INITIAL_FORMS": "1",
            "staff_profile-MIN_NUM_FORMS": "0", "staff_profile-MAX_NUM_FORMS": "1",
            "staff_profile-0-id": created.staff_profile.pk,
            "staff_profile-0-user": created.pk,
            "staff_profile-0-can_assign": "on",
        })
        if response.status_code != 302:
            context = response.context
            self.fail(str((
                context["adminform"].form.errors,
                [(inline.formset.prefix, inline.formset.non_form_errors(), inline.formset.errors)
                 for inline in context["inline_admin_formsets"]],
            )))
        created.refresh_from_db()
        self.assertFalse(created.is_active)
        self.assertTrue(created.staff_profile.can_assign)
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())
