from django.test import TestCase
from django.urls import reverse

from .models import Department, Designation, Employee


class EmployeeLoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        department = Department.objects.create(name="Engineering")
        designation = Designation.objects.create(name="Developer", department=department)
        Employee.objects.create(
            first_name="Test", email="employee@example.com",
            phone="5550100", date_of_birth="1990-01-01",
            joining_date="2026-01-01", salary="10000",
            department=department, designation=designation,
        )

    def test_saved_email_and_phone_allow_login(self):
        response = self.client.post(reverse("Login"), {
            "employee_id": "employee@example.com", "passkey": "5550100",
        })
        self.assertRedirects(response, reverse("home"))

    def test_email_case_and_outer_spaces_do_not_prevent_login(self):
        response = self.client.post(reverse("Login"), {
            "employee_id": " EMPLOYEE@EXAMPLE.COM ", "passkey": " 5550100 ",
        })
        self.assertRedirects(response, reverse("home"))

    def test_wrong_phone_shows_error(self):
        response = self.client.post(reverse("Login"), {
            "employee_id": "employee@example.com", "passkey": "wrong",
        })
        self.assertContains(response, "Invalid email or password")

    def test_unknown_email_does_not_allow_login(self):
        response = self.client.post(reverse("Login"), {
            "employee_id": "unknown@example.com", "passkey": "5550100",
        })
        self.assertContains(response, "Invalid email or password")
