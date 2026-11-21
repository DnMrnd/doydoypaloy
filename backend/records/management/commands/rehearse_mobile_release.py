import getpass
import os
import time
from http.cookiejar import CookieJar
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from documents.models import ReleaseMethod
from records.models import DocumentRequest, Status


class OfficeBrowser:
    base_url = "http://127.0.0.1:8000/"

    def __init__(self):
        self.cookies = CookieJar()
        self.client = build_opener(HTTPCookieProcessor(self.cookies))

    def get(self, route):
        with self.client.open(self.base_url + route, timeout=15) as response:
            return response.read().decode()

    def post(self, route, **fields):
        token = next(cookie.value for cookie in self.cookies if cookie.name == "csrftoken")
        data = urlencode(fields | {"csrfmiddlewaretoken": token}).encode()
        with self.client.open(Request(self.base_url + route, data=data), timeout=15) as response:
            return response.read().decode()


class Command(BaseCommand):
    help = "Complete the Android integration test's request using the live staff portal."

    def add_arguments(self, parser):
        parser.add_argument("run_id", type=UUID)

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("The rehearsal requires local development mode.")
        password = os.getenv("RECORDS_DEMO_PASSWORD") or getpass.getpass("Local demo staff password: ")
        purpose = f"Integration verification {options['run_id']}"
        browser = OfficeBrowser()
        browser.get("login/")
        home = browser.post("login/", username="demo_records", password=password)
        if "Records Office dashboard" not in home:
            raise CommandError("The demo staff account could not sign in.")
        self.stdout.write("Signed in to the live portal. Waiting for the Android submission.")
        self.stdout.flush()

        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            item = DocumentRequest.objects.filter(
                purpose=purpose, student__user__username__startswith="android_", status=Status.SUBMITTED,
            ).first()
            if item:
                break
            time.sleep(1)
        else:
            raise CommandError("No matching Android submission arrived.")

        route = f"requests/{item.pk}/"
        html = browser.get(route)
        if item.request_number not in html or "proof.png" not in html:
            raise CommandError("The Android submission and attachment were missing from the portal.")
        attachment = item.attachments.get(filename="proof.png")
        with browser.client.open(browser.base_url + f"files/{attachment.pk}/", timeout=15) as response:
            if response.read(8) != b"\x89PNG\r\n\x1a\n":
                raise CommandError("The portal attachment did not match the uploaded PNG.")
        person = User.objects.get(username="demo_records")
        method = ReleaseMethod.objects.get(name="In-person collection", active=True)
        actions = (
            ("verify", {}, "Verification started"),
            ("assign", {"assignee": person.pk}, "Assignment saved"),
            ("process", {"complete": "on"}, "Verification accepted"),
            ("ready-for-release", {"release_instructions": "Collect at window 3."}, "Release instructions sent"),
            ("release", {"recipient": "Mobile Integration", "method": method.pk,
                         "confirmed": "on"}, "Release recorded"),
        )
        for action, fields, confirmation in actions:
            page = browser.post(route + action + "/", **fields)
            if confirmation not in page:
                raise CommandError(f"The portal did not confirm {action}.")
        item.refresh_from_db()
        if item.status != Status.RELEASED or item.release.recipient != "Mobile Integration":
            raise CommandError("The request did not persist with its release record.")
        self.stdout.write(self.style.SUCCESS(f"{item.request_number} completed in the live portal."))
