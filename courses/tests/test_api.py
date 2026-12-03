
from datetime import timedelta
import tempfile
from unittest.mock import patch

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import override_settings
from django.utils import timezone

from rest_framework.test import APIClient
from rest_framework import status

from courses.models import (
    Course,
    Enrollment,
    CourseMaterial,
    CourseAssignment,
    Submission,
)

User = get_user_model()


class CourseAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        # Create users
        self.teacher = User.objects.create_user(
            username="teacher1",
            email="teacher1@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )

        self.other_teacher = User.objects.create_user(
            username="teacher2",
            email="teacher2@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )

        self.student = User.objects.create_user(
            username="student1",
            email="student1@example.com",
            password="TestPass123!",
        )

        self.other_student = User.objects.create_user(
            username="student2",
            email="student2@example.com",
            password="TestPass123!",
        )

        # Create courses
        self.course = Course.objects.create(
            title="Django Backend",
            teacher=self.teacher,
        )

        self.other_course = Course.objects.create(
            title="React Development",
            teacher=self.other_teacher,
        )

        self.inactive_course = Course.objects.create(
            title="Inactive Course",
            teacher=self.teacher,
            is_active=False,
        )

        self.url = reverse("courses-list")
        self.available_url = reverse("available-courses-list")
        self.enrollment_url = reverse("enrollments-list")

    def test_teacher_can_create_course(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.post(
            self.url,
            {
                "title": "Python Programming",
                "description": "Learn Python",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        course = Course.objects.get(title="Python Programming")
        self.assertEqual(course.teacher, self.teacher)

    def test_student_cannot_create_course(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.post(
            self.url,
            {"title": "Unauthorized Course"},
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_teacher_cannot_access_another_teachers_course(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.get(
            reverse("courses-detail", args=[self.other_course.id])
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_student_can_view_active_courses(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(self.available_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [item["id"] for item in response.data["results"]] if isinstance(response.data, dict) else [item["id"] for item in response.data]

        self.assertIn(self.course.id, returned_ids)
        self.assertNotIn(self.inactive_course.id, returned_ids)

    def test_teacher_cannot_access_student_course_catalogue(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.get(self.available_url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class EnrollmentAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.student = User.objects.create_user(
            username="student1",
            email="student1@example.com",
            password="TestPass123!",
        )

        self.other_student = User.objects.create_user(
            username="student2",
            email="student2@example.com",
            password="TestPass123!",
        )

        self.teacher = User.objects.create_user(
            username="teacher1",
            email="teacher1@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )

        self.course = Course.objects.create(
            title="Django Backend",
            teacher=self.teacher,
        )

        self.other_enrollment = Enrollment.objects.create(
            student=self.other_student,
            course=self.course,
        )

        self.url = reverse("enrollments-list")

    def test_student_can_enroll(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.post(
            self.url,
            {"course": self.course.id},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        enrollment = Enrollment.objects.get(student=self.student)
        self.assertEqual(enrollment.course, self.course)

    def test_student_cannot_enroll_twice(self):
        self.client.force_authenticate(user=self.student)

        Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )

        response = self.client.post(
            self.url,
            {"course": self.course.id},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_student_cannot_enroll_in_inactive_course(self):
        inactive = Course.objects.create(
            title="Inactive Course",
            teacher=self.teacher,
            is_active=False,
        )

        self.client.force_authenticate(user=self.student)

        response = self.client.post(
            self.url,
            {"course": inactive.id},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_teacher_cannot_enroll(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.post(
            self.url,
            {"course": self.course.id},
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_student_cannot_access_another_students_enrollment(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(
            reverse("enrollments-detail", args=[self.other_enrollment.id])
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CourseMaterialAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.media_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=self.media_dir.name))

        # Create users
        self.teacher = User.objects.create_user(
            username="teacher1",
            email="teacher1@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )

        self.other_teacher = User.objects.create_user(
            username="teacher2",
            email="teacher2@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )

        self.student = User.objects.create_user(
            username="student1",
            email="student1@example.com",
            password="TestPass123!",
        )

        self.unenrolled_student = User.objects.create_user(
            username="student2",
            email="student2@example.com",
            password="TestPass123!",
        )

        # Create courses
        self.course = Course.objects.create(
            title="Django Backend",
            teacher=self.teacher,
        )

        self.other_course = Course.objects.create(
            title="React Development",
            teacher=self.other_teacher,
        )

        # Enroll the student in the teacher's course
        Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )

        # Create materials
        self.published_material = CourseMaterial.objects.create(
            course=self.course,
            title="Introduction to Django",
            description="Django fundamentals",
            is_published=True,
        )

        self.unpublished_material = CourseMaterial.objects.create(
            course=self.course,
            title="Advanced Django Notes",
            description="Coming soon",
            is_published=False,
        )

        self.other_material = CourseMaterial.objects.create(
            course=self.other_course,
            title="React Fundamentals",
        )

        # URLs
        self.list_url = reverse(
            "course-material-list",
            kwargs={"course_pk": self.course.id},
        )

        self.detail_url = reverse(
            "course-material-detail",
            kwargs={
                "course_pk": self.course.id,
                "pk": self.published_material.id,
            },
        )

    # -------------------------
    # Teacher permissions
    # -------------------------

    def test_teacher_can_list_own_course_materials(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [item["id"] for item in response.data]

        self.assertIn(self.published_material.id, returned_ids)
        self.assertIn(self.unpublished_material.id, returned_ids)

    def test_teacher_can_create_course_material(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.post(
            self.list_url,
            {
                "title": "Django REST Framework",
                "description": "Building APIs with DRF",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        material = CourseMaterial.objects.get(
            title="Django REST Framework"
        )

        self.assertEqual(material.course, self.course)

    def test_teacher_can_update_own_course_material(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.patch(
            self.detail_url,
            {"title": "Updated Django Notes"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.published_material.refresh_from_db()

        self.assertEqual(
            self.published_material.title,
            "Updated Django Notes",
        )

    def create_material_with_file(self, filename, content=b"material bytes"):
        return CourseMaterial.objects.create(
            course=self.course,
            title="Material with attachment",
            description="A file lifecycle fixture.",
            file=SimpleUploadedFile(
                filename,
                content,
                content_type="application/pdf",
            ),
        )

    def material_detail_url(self, material):
        return reverse(
            "course-material-detail",
            kwargs={"course_pk": self.course.id, "pk": material.id},
        )

    def material_download_url(self, material):
        return reverse(
            "course-material-download",
            kwargs={"course_pk": self.course.id, "pk": material.id},
        )

    def test_patch_title_without_file_preserves_existing_attachment(self):
        self.client.force_authenticate(user=self.teacher)
        material = self.create_material_with_file("preserved.pdf")
        old_file_name = material.file.name
        storage = material.file.storage

        response = self.client.patch(
            self.material_detail_url(material),
            {"title": "Renamed material"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        material.refresh_from_db()
        self.assertEqual(material.title, "Renamed material")
        self.assertEqual(material.file.name, old_file_name)
        self.assertTrue(storage.exists(old_file_name))

    def test_patch_file_null_clears_attachment_and_deletes_old_file(self):
        self.client.force_authenticate(user=self.teacher)
        material = self.create_material_with_file("cleared.pdf")
        old_file_name = material.file.name
        storage = material.file.storage

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.patch(
                self.material_detail_url(material),
                {"file": None},
                format="json",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        material.refresh_from_db()
        self.assertFalse(material.file)
        self.assertFalse(response.data["has_file"])
        self.assertFalse(storage.exists(old_file_name))

    def test_replacement_upload_deletes_old_file_after_commit(self):
        self.client.force_authenticate(user=self.teacher)
        material = self.create_material_with_file("original.pdf", b"old")
        old_file_name = material.file.name
        storage = material.file.storage
        replacement = SimpleUploadedFile(
            "replacement.pdf",
            b"new file contents",
            content_type="application/pdf",
        )

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.patch(
                self.material_detail_url(material),
                {"file": replacement},
                format="multipart",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        material.refresh_from_db()
        self.assertNotEqual(material.file.name, old_file_name)
        self.assertFalse(storage.exists(old_file_name))
        self.assertTrue(storage.exists(material.file.name))
        with material.file.open("rb") as saved_file:
            self.assertEqual(saved_file.read(), b"new file contents")

    def test_delete_material_removes_attached_file(self):
        self.client.force_authenticate(user=self.teacher)
        material = self.create_material_with_file("deleted.pdf")
        old_file_name = material.file.name
        storage = material.file.storage

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(self.material_detail_url(material))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            CourseMaterial.objects.filter(pk=material.pk).exists()
        )
        self.assertFalse(storage.exists(old_file_name))

    def test_rollback_does_not_delete_old_file_before_commit(self):
        self.client.force_authenticate(user=self.teacher)
        material = self.create_material_with_file("rollback-original.pdf", b"old")
        old_file_name = material.file.name
        storage = material.file.storage
        replacement = SimpleUploadedFile(
            "rollback-replacement.pdf",
            b"replacement contents",
            content_type="application/pdf",
        )
        callbacks = []

        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            try:
                with transaction.atomic():
                    response = self.client.patch(
                        self.material_detail_url(material),
                        {"file": replacement},
                        format="multipart",
                    )
                    self.assertEqual(
                        response.status_code,
                        status.HTTP_200_OK,
                    )
                    self.assertTrue(storage.exists(old_file_name))
                    raise RuntimeError("force savepoint rollback")
            except RuntimeError as error:
                self.assertEqual(str(error), "force savepoint rollback")

        material.refresh_from_db()
        self.assertEqual(material.file.name, old_file_name)
        self.assertTrue(storage.exists(old_file_name))
        self.assertEqual(callbacks, [])

    def test_download_returns_not_found_when_physical_file_is_missing(self):
        self.client.force_authenticate(user=self.teacher)
        material = self.create_material_with_file("missing.pdf")
        material.file.delete(save=False)

        self.client.raise_request_exception = False
        response = self.client.get(self.material_download_url(material))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_teacher_can_delete_own_course_material(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.delete(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(
            CourseMaterial.objects.filter(
                id=self.published_material.id
            ).exists()
        )

    def test_teacher_cannot_access_another_teachers_materials(self):
        self.client.force_authenticate(user=self.teacher)

        other_course_url = reverse(
            "course-material-list",
            kwargs={"course_pk": self.other_course.id},
        )

        response = self.client.get(other_course_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # -------------------------
    # Student permissions
    # -------------------------

    def test_enrolled_student_can_view_published_materials(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [item["id"] for item in response.data]

        self.assertIn(self.published_material.id, returned_ids)
        self.assertNotIn(self.unpublished_material.id, returned_ids)

    def test_student_cannot_retrieve_unpublished_material(self):
        self.client.force_authenticate(user=self.student)

        unpublished_url = reverse(
            "course-material-detail",
            kwargs={
                "course_pk": self.course.id,
                "pk": self.unpublished_material.id,
            },
        )

        response = self.client.get(unpublished_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unenrolled_student_cannot_view_course_materials(self):
        self.client.force_authenticate(user=self.unenrolled_student)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_student_cannot_create_course_material(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.post(
            self.list_url,
            {"title": "Unauthorized Material"},
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_student_cannot_update_course_material(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.detail_url,
            {"title": "Unauthorized Update"},
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_student_cannot_delete_course_material(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.delete(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class CourseSubmissionAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.media_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=self.media_dir.name))

        self.teacher = User.objects.create_user(
            username="submission_teacher",
            email="submission_teacher@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )

        self.student = User.objects.create_user(
            username="submission_student",
            email="submission_student@example.com",
            password="TestPass123!",
        )

        self.course = Course.objects.create(
            title="Submission Test Course",
            teacher=self.teacher,
        )
        Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )
        self.assignment = CourseAssignment.objects.create(
            course=self.course,
            title="Submission Test Assignment",
            description="Complete the test assignment.",
            due_at=timezone.now() + timedelta(days=1),
            is_published=True,
        )
        self.list_url = reverse(
            "course-submission-list",
            kwargs={
                "course_pk": self.course.id,
                "assignment_pk": self.assignment.id,
            },
        )

        self.client.force_authenticate(user=self.student)

    def test_enrolled_student_can_create_text_only_submission(self):
        response = self.client.post(
            self.list_url,
            {"text_response": "My completed response."},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        submission = Submission.objects.get(id=response.data["id"])
        self.assertEqual(submission.student, self.student)
        self.assertEqual(submission.assignment, self.assignment)
        self.assertEqual(submission.text_response, "My completed response.")
        self.assertFalse(submission.file)

    def test_enrolled_student_can_create_file_only_submission(self):
        uploaded_file = SimpleUploadedFile(
            "response.txt",
            b"Attached response.",
            content_type="text/plain",
        )

        response = self.client.post(
            self.list_url,
            {"file": uploaded_file},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        submission = Submission.objects.get(id=response.data["id"])
        self.assertEqual(submission.text_response, "")
        self.assertTrue(submission.file)
        with submission.file.open("rb") as saved_file:
            self.assertEqual(saved_file.read(), b"Attached response.")

    def test_submission_without_text_or_file_returns_bad_request(self):
        response = self.client.post(self.list_url, {})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", response.data)

    def test_partial_update_preserves_omitted_text_response(self):
        submission = Submission.objects.create(
            assignment=self.assignment,
            student=self.student,
            text_response="Keep this existing response.",
        )
        detail_url = reverse(
            "course-submission-detail",
            kwargs={
                "course_pk": self.course.id,
                "assignment_pk": self.assignment.id,
                "pk": submission.id,
            },
        )

        response = self.client.patch(detail_url, {})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        submission.refresh_from_db()
        self.assertEqual(
            submission.text_response,
            "Keep this existing response.",
        )

    def test_partial_update_preserves_omitted_file(self):
        submission = Submission.objects.create(
            assignment=self.assignment,
            student=self.student,
            text_response="",
            file=SimpleUploadedFile(
                "existing-response.txt",
                b"Keep this attachment.",
                content_type="text/plain",
            ),
        )
        original_file_name = submission.file.name
        detail_url = reverse(
            "course-submission-detail",
            kwargs={
                "course_pk": self.course.id,
                "assignment_pk": self.assignment.id,
                "pk": submission.id,
            },
        )

        response = self.client.patch(
            detail_url,
            {"text_response": "Added text response."},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        submission.refresh_from_db()
        self.assertEqual(submission.text_response, "Added text response.")
        self.assertEqual(submission.file.name, original_file_name)
        with submission.file.open("rb") as saved_file:
            self.assertEqual(saved_file.read(), b"Keep this attachment.")


class CourseAssignmentAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.teacher = User.objects.create_user(
            username="assignment_teacher",
            email="assignment_teacher@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )
        self.other_teacher = User.objects.create_user(
            username="other_assignment_teacher",
            email="other_assignment_teacher@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username="assignment_student",
            email="assignment_student@example.com",
            password="TestPass123!",
        )
        self.unenrolled_student = User.objects.create_user(
            username="unenrolled_assignment_student",
            email="unenrolled_assignment_student@example.com",
            password="TestPass123!",
        )

        self.course = Course.objects.create(
            title="Assignment Test Course",
            teacher=self.teacher,
        )
        self.other_course = Course.objects.create(
            title="Other Teacher Course",
            teacher=self.other_teacher,
        )
        Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )

        due_at = timezone.now() + timedelta(days=1)
        self.published_assignment = CourseAssignment.objects.create(
            course=self.course,
            title="Published Assignment",
            description="A published assignment.",
            due_at=due_at,
            is_published=True,
        )
        self.unpublished_assignment = CourseAssignment.objects.create(
            course=self.course,
            title="Unpublished Assignment",
            description="An unpublished assignment.",
            due_at=due_at,
            is_published=False,
        )
        self.other_assignment = CourseAssignment.objects.create(
            course=self.other_course,
            title="Other Teacher Assignment",
            description="An assignment in another teacher's course.",
            due_at=due_at,
            is_published=True,
        )

        self.list_url = reverse(
            "course-assignment-list",
            kwargs={"course_pk": self.course.id},
        )
        self.detail_url = reverse(
            "course-assignment-detail",
            kwargs={
                "course_pk": self.course.id,
                "pk": self.published_assignment.id,
            },
        )
        self.other_teacher_list_url = reverse(
            "course-assignment-list",
            kwargs={"course_pk": self.other_course.id},
        )
        self.other_teacher_detail_url = reverse(
            "course-assignment-detail",
            kwargs={
                "course_pk": self.other_course.id,
                "pk": self.other_assignment.id,
            },
        )

    def assignment_data(self, **overrides):
        data = {
            "title": "New Course Assignment",
            "description": "Complete this assignment.",
            "due_at": (timezone.now() + timedelta(days=2)).isoformat(),
            "is_published": True,
        }
        data.update(overrides)
        return data

    def test_teacher_can_create_assignment_in_own_course(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.post(
            self.list_url,
            self.assignment_data(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        assignment = CourseAssignment.objects.get(
            id=response.data["id"]
        )
        self.assertEqual(assignment.course, self.course)
        self.assertEqual(assignment.course.teacher, self.teacher)
        self.assertEqual(assignment.title, "New Course Assignment")

    def test_teacher_cannot_access_another_teachers_assignments(self):
        self.client.force_authenticate(user=self.teacher)

        list_response = self.client.get(self.other_teacher_list_url)
        detail_response = self.client.get(self.other_teacher_detail_url)

        self.assertEqual(
            list_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            detail_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_enrolled_student_can_list_published_assignments(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = [item["id"] for item in response.data]
        self.assertIn(self.published_assignment.id, returned_ids)

    def test_student_cannot_see_unpublished_assignments(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = [item["id"] for item in response.data]
        self.assertNotIn(self.unpublished_assignment.id, returned_ids)

    def test_unenrolled_student_cannot_access_assignments(self):
        self.client.force_authenticate(user=self.unenrolled_student)

        list_response = self.client.get(self.list_url)
        detail_response = self.client.get(self.detail_url)

        self.assertEqual(
            list_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            detail_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_student_cannot_create_update_or_delete_assignments(self):
        self.client.force_authenticate(user=self.student)

        create_response = self.client.post(
            self.list_url,
            self.assignment_data(),
            format="json",
        )
        update_response = self.client.patch(
            self.detail_url,
            {"title": "Student Update"},
            format="json",
        )
        delete_response = self.client.delete(self.detail_url)

        self.assertEqual(
            create_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            update_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            delete_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.published_assignment.refresh_from_db()
        self.assertEqual(
            self.published_assignment.title,
            "Published Assignment",
        )
        self.assertTrue(
            CourseAssignment.objects.filter(
                id=self.published_assignment.id
            ).exists()
        )

    def test_teacher_can_update_and_delete_own_assignment(self):
        self.client.force_authenticate(user=self.teacher)

        update_response = self.client.patch(
            self.detail_url,
            {"title": "Updated Assignment"},
            format="json",
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.published_assignment.refresh_from_db()
        self.assertEqual(
            self.published_assignment.title,
            "Updated Assignment",
        )
        self.assertEqual(self.published_assignment.course, self.course)

        delete_response = self.client.delete(self.detail_url)

        self.assertEqual(
            delete_response.status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(
            CourseAssignment.objects.filter(
                id=self.published_assignment.id
            ).exists()
        )

    def test_request_data_cannot_override_course_or_teacher_ownership(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.post(
            self.list_url,
            self.assignment_data(
                course=self.other_course.id,
                teacher=self.other_teacher.id,
            ),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        assignment = CourseAssignment.objects.get(id=response.data["id"])
        self.assertEqual(assignment.course, self.course)
        self.assertEqual(assignment.course.teacher, self.teacher)

        update_response = self.client.patch(
            reverse(
                "course-assignment-detail",
                kwargs={
                    "course_pk": self.course.id,
                    "pk": assignment.id,
                },
            ),
            {
                "course": self.other_course.id,
                "teacher": self.other_teacher.id,
            },
            format="json",
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        assignment.refresh_from_db()
        self.assertEqual(assignment.course, self.course)
        self.assertEqual(assignment.course.teacher, self.teacher)


class CourseSubmissionAPIAccessTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.teacher = User.objects.create_user(
            username="submission_owner_teacher",
            email="submission_owner_teacher@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )
        self.other_teacher = User.objects.create_user(
            username="submission_other_teacher",
            email="submission_other_teacher@example.com",
            password="TestPass123!",
            role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username="submission_owner_student",
            email="submission_owner_student@example.com",
            password="TestPass123!",
        )
        self.other_student = User.objects.create_user(
            username="submission_other_student",
            email="submission_other_student@example.com",
            password="TestPass123!",
        )
        self.unenrolled_student = User.objects.create_user(
            username="submission_unenrolled_student",
            email="submission_unenrolled_student@example.com",
            password="TestPass123!",
        )

        self.course = Course.objects.create(
            title="Submission Access Course",
            teacher=self.teacher,
        )
        self.other_course = Course.objects.create(
            title="Submission Other Course",
            teacher=self.other_teacher,
        )
        Enrollment.objects.create(student=self.student, course=self.course)
        Enrollment.objects.create(
            student=self.other_student,
            course=self.course,
        )

        self.assignment = CourseAssignment.objects.create(
            course=self.course,
            title="Published Submission Assignment",
            description="Submit a response.",
            due_at=timezone.now() + timedelta(days=1),
            max_score=20,
            is_published=True,
        )
        self.unpublished_assignment = CourseAssignment.objects.create(
            course=self.course,
            title="Unpublished Submission Assignment",
            description="Not available to students.",
            due_at=timezone.now() + timedelta(days=1),
            is_published=False,
        )
        self.other_assignment = CourseAssignment.objects.create(
            course=self.other_course,
            title="Other Course Assignment",
            description="Belongs to another course.",
            due_at=timezone.now() + timedelta(days=1),
            is_published=True,
        )

        self.student_submission = Submission.objects.create(
            assignment=self.assignment,
            student=self.student,
            text_response="Student one response.",
        )
        self.other_student_submission = Submission.objects.create(
            assignment=self.assignment,
            student=self.other_student,
            text_response="Student two response.",
        )

    def submissions_url(self, assignment=None, course=None):
        return reverse(
            "course-submission-list",
            kwargs={
                "course_pk": (course or self.course).id,
                "assignment_pk": (assignment or self.assignment).id,
            },
        )

    def submission_detail_url(self, submission=None, assignment=None, course=None):
        return reverse(
            "course-submission-detail",
            kwargs={
                "course_pk": (course or self.course).id,
                "assignment_pk": (assignment or self.assignment).id,
                "pk": (submission or self.student_submission).id,
            },
        )

    def grade_url(self, submission=None, assignment=None, course=None):
        return reverse(
            "course-submission-grade",
            kwargs={
                "course_pk": (course or self.course).id,
                "assignment_pk": (assignment or self.assignment).id,
                "pk": (submission or self.student_submission).id,
            },
        )

    def create_payload(self, **overrides):
        payload = {"text_response": "A new submission response."}
        payload.update(overrides)
        return payload

    def test_enrolled_student_can_submit_to_published_assignment(self):
        Enrollment.objects.create(
            student=self.unenrolled_student,
            course=self.course,
        )
        self.client.force_authenticate(user=self.unenrolled_student)

        response = self.client.post(
            self.submissions_url(),
            self.create_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        submission = Submission.objects.get(id=response.data["id"])
        self.assertEqual(submission.assignment, self.assignment)
        self.assertEqual(submission.student, self.unenrolled_student)
        self.assertEqual(
            submission.text_response,
            "A new submission response.",
        )

    def test_student_cannot_submit_to_unpublished_assignment(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.post(
            self.submissions_url(assignment=self.unpublished_assignment),
            self.create_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Submission.objects.filter(
                assignment=self.unpublished_assignment,
                student=self.student,
            ).exists()
        )

    def test_unenrolled_student_cannot_submit(self):
        self.client.force_authenticate(user=self.unenrolled_student)

        response = self.client.post(
            self.submissions_url(),
            self.create_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Submission.objects.filter(
                assignment=self.assignment,
                student=self.unenrolled_student,
            ).exists()
        )

    def test_student_cannot_submit_to_another_courses_assignment(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.post(
            self.submissions_url(assignment=self.other_assignment),
            self.create_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Submission.objects.filter(
                assignment=self.other_assignment,
                student=self.student,
            ).exists()
        )

    def test_client_ids_cannot_change_submission_assignment_or_student(self):
        Enrollment.objects.create(
            student=self.unenrolled_student,
            course=self.course,
        )
        self.client.force_authenticate(user=self.unenrolled_student)

        response = self.client.post(
            self.submissions_url(),
            self.create_payload(
                assignment=self.other_assignment.id,
                student=self.other_student.id,
            ),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        submission = Submission.objects.get(id=response.data["id"])
        self.assertEqual(submission.assignment, self.assignment)
        self.assertEqual(submission.student, self.unenrolled_student)
        self.assertFalse(
            Submission.objects.filter(
                assignment=self.other_assignment,
                student=self.other_student,
                text_response="A new submission response.",
            ).exists()
        )

    def test_duplicate_submission_is_rejected_without_extra_row(self):
        self.client.force_authenticate(user=self.student)
        initial_count = Submission.objects.filter(
            assignment=self.assignment,
            student=self.student,
        ).count()

        response = self.client.post(
            self.submissions_url(),
            self.create_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            Submission.objects.filter(
                assignment=self.assignment,
                student=self.student,
            ).count(),
            initial_count,
        )

    def test_student_can_retrieve_own_submission(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(self.submission_detail_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.student_submission.id)

    def test_student_cannot_retrieve_another_students_submission(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(
            self.submission_detail_url(
                submission=self.other_student_submission,
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_student_submission_list_contains_only_their_own_submission(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(self.submissions_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item["id"] for item in response.data}
        self.assertEqual(returned_ids, {self.student_submission.id})
        self.assertNotIn(self.other_student_submission.id, returned_ids)

    def test_teacher_can_view_submissions_for_their_course(self):
        self.client.force_authenticate(user=self.teacher)

        list_response = self.client.get(self.submissions_url())
        detail_response = self.client.get(self.submission_detail_url())

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        returned_ids = {item["id"] for item in list_response.data}
        self.assertEqual(
            returned_ids,
            {self.student_submission.id, self.other_student_submission.id},
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

    def test_teacher_cannot_access_another_teachers_submissions(self):
        other_submission = Submission.objects.create(
            assignment=self.other_assignment,
            student=self.unenrolled_student,
            text_response="Other course response.",
        )
        self.client.force_authenticate(user=self.teacher)

        list_response = self.client.get(
            self.submissions_url(
                assignment=self.other_assignment,
                course=self.other_course,
            )
        )
        detail_response = self.client.get(
            self.submission_detail_url(
                submission=other_submission,
                assignment=self.other_assignment,
                course=self.other_course,
            )
        )

        self.assertEqual(
            list_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            detail_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_access_submissions(self):
        list_response = self.client.get(self.submissions_url())
        detail_response = self.client.get(self.submission_detail_url())

        self.assertEqual(
            list_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            detail_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_student_can_update_own_submission_before_deadline(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.submission_detail_url(),
            {"text_response": "Updated response."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.student_submission.refresh_from_db()
        self.assertEqual(
            self.student_submission.text_response,
            "Updated response.",
        )

    def test_student_cannot_update_another_students_submission(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.submission_detail_url(
                submission=self.other_student_submission,
            ),
            {"text_response": "Unauthorized update."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.other_student_submission.refresh_from_db()
        self.assertEqual(
            self.other_student_submission.text_response,
            "Student two response.",
        )

    def test_student_cannot_update_submission_for_unpublished_assignment(self):
        unpublished_submission = Submission.objects.create(
            assignment=self.unpublished_assignment,
            student=self.student,
            text_response="Existing response.",
        )
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.submission_detail_url(
                submission=unpublished_submission,
                assignment=self.unpublished_assignment,
            ),
            {"text_response": "Updated response."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        unpublished_submission.refresh_from_db()
        self.assertEqual(
            unpublished_submission.text_response,
            "Existing response.",
        )

    def test_patch_preserves_omitted_submission_fields(self):
        self.student_submission.feedback = "Teacher feedback."
        self.student_submission.score = 12
        self.student_submission.save(update_fields=["feedback", "score"])
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.submission_detail_url(),
            {"text_response": "Changed response."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.student_submission.refresh_from_db()
        self.assertEqual(self.student_submission.text_response, "Changed response.")
        self.assertEqual(self.student_submission.score, 12)
        self.assertEqual(self.student_submission.feedback, "Teacher feedback.")

    def test_content_patch_preserves_submission_ownership_and_assignment(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.submission_detail_url(),
            {
                "text_response": "Changed response.",
                "assignment": self.other_assignment.id,
                "student": self.other_student.id,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.student_submission.refresh_from_db()
        self.assertEqual(self.student_submission.assignment, self.assignment)
        self.assertEqual(self.student_submission.student, self.student)
        self.assertEqual(self.student_submission.text_response, "Changed response.")

    def test_student_can_retrieve_own_graded_submission(self):
        self.student_submission.score = 15
        self.student_submission.feedback = "Already graded."
        self.student_submission.graded_at = timezone.now()
        self.student_submission.save(
            update_fields=["score", "feedback", "graded_at"]
        )
        self.client.force_authenticate(user=self.student)

        response = self.client.get(self.submission_detail_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.student_submission.id)
        self.assertEqual(response.data["score"], "15.00")
        self.assertEqual(response.data["feedback"], "Already graded.")

    def test_student_cannot_patch_own_graded_submission(self):
        self.student_submission.score = 15
        self.student_submission.feedback = "Already graded."
        self.student_submission.graded_at = timezone.now()
        self.student_submission.save(
            update_fields=["score", "feedback", "graded_at"]
        )
        original_graded_at = self.student_submission.graded_at
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.submission_detail_url(),
            {"text_response": "Edited after grading."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.student_submission.refresh_from_db()
        self.assertEqual(
            self.student_submission.text_response,
            "Student one response.",
        )
        self.assertEqual(self.student_submission.score, 15)
        self.assertEqual(self.student_submission.feedback, "Already graded.")
        self.assertEqual(self.student_submission.graded_at, original_graded_at)

    def test_student_cannot_put_own_graded_submission(self):
        self.student_submission.score = 15
        self.student_submission.feedback = "Already graded."
        self.student_submission.graded_at = timezone.now()
        self.student_submission.save(
            update_fields=["score", "feedback", "graded_at"]
        )
        original_graded_at = self.student_submission.graded_at
        self.client.force_authenticate(user=self.student)

        response = self.client.put(
            self.submission_detail_url(),
            {"text_response": "Replaced after grading."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.student_submission.refresh_from_db()
        self.assertEqual(
            self.student_submission.text_response,
            "Student one response.",
        )
        self.assertEqual(self.student_submission.score, 15)
        self.assertEqual(self.student_submission.feedback, "Already graded.")
        self.assertEqual(self.student_submission.graded_at, original_graded_at)

    def test_student_cannot_manipulate_grading_fields_in_submission_patch(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.submission_detail_url(),
            {
                "text_response": "Updated response.",
                "score": 20,
                "feedback": "Self-awarded feedback.",
                "graded_at": timezone.now().isoformat(),
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.student_submission.refresh_from_db()
        self.assertEqual(self.student_submission.text_response, "Updated response.")
        self.assertIsNone(self.student_submission.score)
        self.assertEqual(self.student_submission.feedback, "")
        self.assertIsNone(self.student_submission.graded_at)

    def test_only_responsible_teacher_can_grade_submission(self):
        grade_payload = {"score": 18, "feedback": "Good work."}
        self.client.force_authenticate(user=self.student)
        student_response = self.client.patch(
            self.grade_url(),
            grade_payload,
            format="json",
        )
        self.assertEqual(
            student_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.other_teacher)
        other_teacher_response = self.client.patch(
            self.grade_url(),
            grade_payload,
            format="json",
        )
        self.assertEqual(
            other_teacher_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.student_submission.refresh_from_db()
        self.assertIsNone(self.student_submission.score)

    def test_responsible_teacher_can_grade_and_grade_is_persisted(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.patch(
            self.grade_url(),
            {"score": "18.50", "feedback": "Well done."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.student_submission.refresh_from_db()
        self.assertEqual(self.student_submission.score, 18.5)
        self.assertEqual(self.student_submission.feedback, "Well done.")
        self.assertIsNotNone(self.student_submission.graded_at)

    def test_grade_rejects_negative_and_over_maximum_scores(self):
        self.client.force_authenticate(user=self.teacher)

        for score in ("-1", "20.01"):
            with self.subTest(score=score):
                response = self.client.patch(
                    self.grade_url(),
                    {"score": score},
                    format="json",
                )
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

        self.student_submission.refresh_from_db()
        self.assertIsNone(self.student_submission.score)
        self.assertIsNone(self.student_submission.graded_at)

    def test_grade_rejects_missing_or_invalid_score(self):
        self.client.force_authenticate(user=self.teacher)

        for payload in ({"feedback": "No score supplied."}, {"score": "invalid"}):
            with self.subTest(payload=payload):
                response = self.client.patch(
                    self.grade_url(),
                    payload,
                    format="json",
                )
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

        self.student_submission.refresh_from_db()
        self.assertIsNone(self.student_submission.score)
        self.assertIsNone(self.student_submission.graded_at)

    def test_submission_before_deadline_is_accepted(self):
        self.client.force_authenticate(user=self.unenrolled_student)
        Enrollment.objects.create(
            student=self.unenrolled_student,
            course=self.course,
        )

        response = self.client.post(
            self.submissions_url(),
            self.create_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            Submission.objects.filter(
                assignment=self.assignment,
                student=self.unenrolled_student,
            ).exists()
        )

    def test_submission_after_deadline_is_rejected_when_late_is_disabled(self):
        self.assignment.due_at = timezone.now() - timedelta(seconds=1)
        self.assignment.allow_late_submissions = False
        self.assignment.save(update_fields=["due_at", "allow_late_submissions"])
        self.client.force_authenticate(user=self.unenrolled_student)
        Enrollment.objects.create(
            student=self.unenrolled_student,
            course=self.course,
        )

        response = self.client.post(
            self.submissions_url(),
            self.create_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            Submission.objects.filter(
                assignment=self.assignment,
                student=self.unenrolled_student,
            ).exists()
        )

    def test_submission_after_deadline_is_accepted_when_late_is_enabled(self):
        self.assignment.due_at = timezone.now() - timedelta(seconds=1)
        self.assignment.allow_late_submissions = True
        self.assignment.save(update_fields=["due_at", "allow_late_submissions"])
        self.client.force_authenticate(user=self.unenrolled_student)
        Enrollment.objects.create(
            student=self.unenrolled_student,
            course=self.course,
        )

        response = self.client.post(
            self.submissions_url(),
            self.create_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            Submission.objects.filter(
                assignment=self.assignment,
                student=self.unenrolled_student,
            ).exists()
        )

    def test_updating_submission_after_deadline_respects_late_setting(self):
        self.client.force_authenticate(user=self.student)

        self.assignment.due_at = timezone.now() - timedelta(seconds=1)
        self.assignment.allow_late_submissions = False
        self.assignment.save(update_fields=["due_at", "allow_late_submissions"])
        rejected_response = self.client.patch(
            self.submission_detail_url(),
            {"text_response": "Too late."},
            format="json",
        )
        self.assertEqual(
            rejected_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.student_submission.refresh_from_db()
        self.assertEqual(
            self.student_submission.text_response,
            "Student one response.",
        )

        self.assignment.allow_late_submissions = True
        self.assignment.save(update_fields=["allow_late_submissions"])
        accepted_response = self.client.patch(
            self.submission_detail_url(),
            {"text_response": "Late allowed update."},
            format="json",
        )
        self.assertEqual(
            accepted_response.status_code,
            status.HTTP_200_OK,
        )
        self.student_submission.refresh_from_db()
        self.assertEqual(
            self.student_submission.text_response,
            "Late allowed update.",
        )

    def test_submission_at_exact_deadline_is_accepted(self):
        self.client.force_authenticate(user=self.unenrolled_student)
        Enrollment.objects.create(
            student=self.unenrolled_student,
            course=self.course,
        )
        self.assignment.due_at = timezone.now()
        self.assignment.save(update_fields=["due_at"])

        with patch("courses.views.timezone.now", return_value=self.assignment.due_at):
            response = self.client.post(
                self.submissions_url(),
                self.create_payload(),
                format="json",
            )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            Submission.objects.filter(
                assignment=self.assignment,
                student=self.unenrolled_student,
            ).exists()
        )
