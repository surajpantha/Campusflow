from rest_framework.routers import DefaultRouter
from django.urls import path
from .views import (
    CourseViewSet,
    EnrollmentViewSet,
    AvailableCourseViewSet,
    CourseAccessViewSet,
    CourseMaterialViewSet,
    CourseMaterialDownloadView,
    CourseAssignmentViewSet,
SubmissionViewSet,
)

router = DefaultRouter()

router.register(
    r'courses',
    CourseViewSet,
    basename='courses'
)
router.register(
    r'enrollments',
    EnrollmentViewSet,
    basename='enrollments'
)
router.register(
    r'available-courses',
    AvailableCourseViewSet,
    basename='available-courses'
)
router.register(
    r"course-access",
    CourseAccessViewSet,
    basename="course-access",
)
urlpatterns = router.urls + [
    path(
        "courses/<int:course_pk>/materials/",
        CourseMaterialViewSet.as_view({
            "get": "list",
            "post": "create",
        }),
        name="course-material-list",
    ),

    path(
        "courses/<int:course_pk>/materials/<int:pk>/",
        CourseMaterialViewSet.as_view({
            "get": "retrieve",
            "patch": "partial_update",
            "put": "update",
            "delete": "destroy",
        }),
        name="course-material-detail",
    ),
    path(
    "courses/<int:course_pk>/materials/<int:pk>/download/",
    CourseMaterialDownloadView.as_view(),
    name="course-material-download",
),
    # Course assignments: list and create
    path(
        "courses/<int:course_pk>/assignments/",
        CourseAssignmentViewSet.as_view({
            "get": "list",
            "post": "create",
        }),
        name="course-assignment-list",
    ),

    # Course assignment: retrieve, update and delete
    path(
        "courses/<int:course_pk>/assignments/<int:pk>/",
        CourseAssignmentViewSet.as_view({
            "get": "retrieve",
            "patch": "partial_update",
            "put": "update",
            "delete": "destroy",
        }),
        name="course-assignment-detail",
    ),

    # Submissions: list and create
    path(
        "courses/<int:course_pk>/assignments/<int:assignment_pk>/submissions/",
        SubmissionViewSet.as_view({
            "get": "list",
            "post": "create",
        }),
        name="course-submission-list",
    ),

    # Individual submission: retrieve and update
    path(
        "courses/<int:course_pk>/assignments/<int:assignment_pk>/submissions/<int:pk>/",
        SubmissionViewSet.as_view({
            "get": "retrieve",
            "patch": "partial_update",
            "put": "update",
        }),
        name="course-submission-detail",
    ),

    # Teacher grading endpoint
    path(
        "courses/<int:course_pk>/assignments/<int:assignment_pk>/submissions/<int:pk>/grade/",
        SubmissionViewSet.as_view({
            "patch": "grade",
        }),
        name="course-submission-grade",
    ),
]
