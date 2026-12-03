import mimetypes
import os
from django.utils import timezone
from django.db import transaction

from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from django.http import FileResponse
from rest_framework.views import APIView
from rest_framework.exceptions import NotFound

from rest_framework.permissions import IsAuthenticated
from rest_framework import viewsets, mixins
from .models import (
    Course,
    Enrollment,
    CourseMaterial,
    CourseAssignment,
    Submission,
)
from .serializers import (
      CourseSerializer,
    EnrollmentSerializer,
    CourseMaterialSerializer,
    CourseAssignmentSerializer,
    SubmissionSerializer,
    SubmissionGradeSerializer,
)
from accounts.permissions import IsTeacher, IsStudent
from django.db.models import Q
from .permissions import (
    CourseMaterialPermission,
    CourseAssignmentPermission,
    SubmissionPermission,
)
from django.shortcuts import get_object_or_404
from rest_framework.parsers import (
    JSONParser,
    MultiPartParser,
    FormParser,
)

class CourseViewSet(viewsets.ModelViewSet):
    serializer_class=CourseSerializer
    permission_classes=[IsAuthenticated,IsTeacher]

    def get_queryset(self):
        return Course.objects.filter(
            teacher=self.request.user
        )
    def perform_create(self, serializer):
        return serializer.save(teacher=self.request.user)

class EnrollmentViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = EnrollmentSerializer
    permission_classes = [IsAuthenticated, IsStudent]

    def get_queryset(self):
        return Enrollment.objects.filter(
            student=self.request.user
        ).select_related("course")

    def perform_create(self, serializer):
        serializer.save(student=self.request.user)


class AvailableCourseViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class=CourseSerializer
    permission_classes=[IsAuthenticated,IsStudent]

    def get_queryset(self):
        return Course.objects.filter(is_active=True)


class CourseAccessViewSet(
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class=CourseSerializer
    permission_classes=[IsAuthenticated]

    def get_queryset(self):
        user=self.request.user


        return Course.objects.filter(
            Q(teacher=user)|
            Q(enrollments__student=user)
        ).select_related("teacher").distinct()


class CourseMaterialViewSet(
     mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class=CourseMaterialSerializer
    permission_classes=[IsAuthenticated,CourseMaterialPermission]
    parser_classes=[
        JSONParser,
        MultiPartParser,
        FormParser,
    ]

    def get_course(self):
        user=self.request.user


        if user.role=="teacher":
            courses=Course.objects.filter(teacher=user)
        elif user.role=="student":
            courses=Course.objects.filter(
                enrollments__student=user
            )
        else:
            courses=Course.objects.none()

        return get_object_or_404(
            courses,
            pk=self.kwargs["course_pk"],
        )

    def get_queryset(self):
        course=self.get_course()

        materials=CourseMaterial.objects.filter(
            course=course
        ).select_related("course","course__teacher")

        if self.request.user.role=="student":
            materials=materials.filter(is_published=True)

        return materials

    def perform_create(self, serializer):
        course=self.get_course()
        serializer.save(course=course)

    def perform_update(self,serializer):
        instance=self.get_object()

        old_file_name=instance.file.name
        old_storage=instance.file.storage

        updated_instance=serializer.save()

        new_file_name=updated_instance.file.name

        if old_file_name and old_file_name !=new_file_name:
            transaction.on_commit(
                lambda:old_storage.delete(old_file_name)
            )

    def perform_destroy(self,instance):
        old_file_name=instance.file.name
        old_storage=instance.file.storage

        instance.delete()

        if old_file_name:
            transaction.on_commit(
                lambda:old_storage.delete(old_file_name)
            )

class CourseMaterialDownloadView(APIView):
    permission_classes=[
        IsAuthenticated,
        CourseMaterialPermission,
    ]

    def get(self,request,course_pk,pk):
        material=get_object_or_404(
            CourseMaterial.objects.select_related("course"),
            pk=pk,
            course_id=course_pk,
        )

        # Run the object level authorization checks.
        self.check_object_permissions(request,material)

        # A material may exist without an attached file.
        if not material.file:
            raise NotFound("this material does not have an attached file")

        # Open the file through django's configured storage backend

        try:
            file_handle=material.file.open("rb")
        except FileNotFoundError:
            raise NotFound("the attached file could not be found") from None

        # Determine the response MIME type from the filename.
        content_type,_=mimetypes.guess_type(material.file.name)

        # stream the file as a download.
        return FileResponse(
            file_handle,
            as_attachment=True,
            filename=os.path.basename(material.file.name),
            content_type=content_type or "application/octet-stream",
        )

class CourseAssignmentViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class=CourseAssignmentSerializer

    permission_classes=[
        IsAuthenticated,
        CourseAssignmentPermission,
    ]

    parser_classes=[
        JSONParser,
        MultiPartParser,
        FormParser,
    ]

    def get_course(self):
        user=self.request.user
        if user.role=="teacher":
            courses=Course.objects.filter(
                teacher=user
            )
        elif user.role=="student":
            courses=Course.objects.filter(
                enrollments__student=user
            )
        else:
            courses=Course.objects.none()

        return get_object_or_404(
            courses,
            pk=self.kwargs["course_pk"],
        )

    def get_queryset(self):
        course=self.get_course()

        assignments=CourseAssignment.objects.filter(
            course=course
        ).select_related(
            "course",
            "course__teacher",
        )

        if self.request.user.role=="student":
            assignments=assignments.filter(
                is_published=True
            )

        return assignments

    def perform_create(self,serializer):
        course=self.get_course()
        serializer.save(course=course)



class SubmissionViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class=SubmissionSerializer
    permission_classes=[
        IsAuthenticated,
        SubmissionPermission,
    ]

    parser_classes=[
        JSONParser,
        MultiPartParser,
        FormParser,
    ]

    def get_serializer_class(self):
        print("CURRENT ACTION:", self.action)
        if self.action=="grade":
            return SubmissionGradeSerializer
        return SubmissionSerializer

    def get_assignment(self):
        user=self.request.user

        assignments=CourseAssignment.objects.select_related(
            "course",
            "course__teacher",
        ).filter(
            pk=self.kwargs["assignment_pk"],
            course_id=self.kwargs["course_pk"],

        )

        if user.role=="teacher":
            assignments=assignments.filter(
                course__teacher=user
            )
        elif user.role=="student":
            assignments=assignments.filter(
                course__enrollments__student=user,
                is_published=True
            )
        else:
            assignments=assignments.none()

        return get_object_or_404(assignments)

    def get_queryset(self):
        assignment=self.get_assignment()
        submissions=Submission.objects.filter(
            assignment=assignment
        ).select_related(
            "assignment",
            "assignment__course",
            "student",
        )

        if self.request.user.role=="student":
            submissions=submissions.filter(
                student=self.request.user
            )
        return submissions

    def check_submission_deadline(self,assignment):
        if(
            timezone.now() > assignment.due_at
            and not assignment.allow_late_submissions
        ):
            raise ValidationError(
                "The submission deadline has passed."
            )
    def perform_create(self,serializer):
        assignment=self.get_assignment()

        self.check_submission_deadline(assignment)

        already_submitted=Submission.objects.filter(
            assignment=assignment,
            student=self.request.user
        ).exists()

        if already_submitted:
            raise ValidationError(
                "You have already submitted this assignment."
                "Update  your existing submission instead."
            )
        serializer.save(
            assignment=assignment,
            student=self.request.user,
        )

    def perform_update(self,serializer):
        assignment=self.get_assignment()
        self.check_submission_deadline(assignment)

        serializer.save(
            submitted_at=timezone.now()
        )


    def grade(self,request,*args,**kwargs):
        submission=self.get_object()

        serializer=self.get_serializer(
            submission,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        serializer.save(
            graded_at=timezone.now()
        )

         # Return the normal submission representation,
        # not the restricted grading serializer representation.
        response_serializer = SubmissionSerializer(
            submission,
            context=self.get_serializer_context(),
        )

        return Response(response_serializer.data)
