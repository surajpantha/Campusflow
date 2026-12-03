from rest_framework.permissions import BasePermission,SAFE_METHODS

class CourseMaterialPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        role=request.user.role

        if request.method in SAFE_METHODS:
            return role in ["teacher","student"]

        return role=="teacher"

    def has_object_permission(self, request, view, obj):
        user=request.user


        # the owning teacher can access their material
        if obj.course.teacher_id==user.pk:
            return True

        # students can only read published materials
        # from courses in which they are enrolled.
        if request.method in SAFE_METHODS and user.role=="student":
            return (obj.is_published
                    and obj.course.enrollments.filter(student=user).exists()
                    )
        return False



class CourseAssignmentPermission(BasePermission):
    def has_permission(self, request, view):
        user=request.user

        if not user or not user.is_authenticated:
            return False

        if request.method in SAFE_METHODS:
            return user.role in ["teacher","student"]

        return user.role=="teacher"


    def has_object_permission(self, request, view, obj):
        user=request.user

        # Teachers can Access assignments belonging to their courses.
        if user.role=="teacher":
            return obj.course.teacher_id==user.pk

        # students can only read published assignments from courses in which they are enrolled;

        if user.role =="student":
            return (
                request.method in SAFE_METHODS
                and obj.is_published
                and obj.course.enrollments.filter(
                    student=user
                ).exists()
            )
        return False

class SubmissionPermission(BasePermission):
    def has_permission(self, request, view):
        user=request.user

        if not user or not user.is_authenticated:
            return False

        # only teachers can use the grading action
        if view.action=="grade":
            return user.role=="teacher"

        if request.method in SAFE_METHODS:
            return user.role in ["teacher","student"]

        # Students can create and update their own submissions.
        if request.method in ["POST","PUT","PATCH"]:
            return user.role=="student"

        return False

    def has_object_permission(self, request, view, obj):
        user=request.user

        if user.role=="teacher":
            return (
                obj.assignment.course.teacher_id==user.pk and (
                    request.method in SAFE_METHODS or
                    view.action=="grade"
                )
            )

        if user.role=="student":
            has_access=(
                obj.student_id==user.pk
                and obj.assignment.is_published
                and obj.assignment.course.enrollments.filter(
                    student=user
                ).exists()
            )

            if not has_access:
                return False
            if request.method in SAFE_METHODS:
                return True
            if request.method in ["PUT","PATCH"]:
                return obj.graded_at is None
            return False