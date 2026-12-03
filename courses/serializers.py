from rest_framework import serializers
from .models import Course, Enrollment, CourseMaterial,CourseAssignment,Submission
from pathlib import Path

class CourseSerializer(serializers.ModelSerializer):
    teacher_username=serializers.CharField(
        source="teacher.username",
        read_only=True,
    )

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "description",
            "teacher",
            "teacher_username",
            "created_at",
            "is_active",
        ]

        read_only_fields = ["id", "teacher", "created_at","teacher_username"]



class EnrollmentSerializer(serializers.ModelSerializer):
    course_details=CourseSerializer(
        source="course",
        read_only=True,
    )

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "student",
            "course",
            "course_details",
            "enrolled_at",
        ]
        read_only_fields = ["id", "student", "enrolled_at","course_details"]
        validators = []

    def validate_course(self, value):
        request = self.context["request"]

        if not value.is_active:
            raise serializers.ValidationError(
                "This course is not available for enrollment."
            )

        already_enrolled = Enrollment.objects.filter(
            student=request.user,
            course=value
        ).exists()

        if already_enrolled:
            raise serializers.ValidationError(
                "You are already enrolled in this course."
            )

        return value


class CourseMaterialSerializer(serializers.ModelSerializer):
    course_title=serializers.CharField(
        source="course.title",
        read_only=True,
    )
    file=serializers.FileField(
        required=False,
        allow_null=True,
        write_only=True,
    )

    has_file=serializers.SerializerMethodField()
    class Meta:
        model=CourseMaterial
        fields=[
            "id",
            "course",
            "course_title",
            "title",
            "description",
            "file",
            "has_file",
            "created_at",
            "updated_at",
            "is_published",
        ]
        read_only_fields = [
            "id",
            "course",
            "course_title",
            "created_at",
            "updated_at",
        ]
    def get_has_file(self, obj):
     return bool(obj.file)


    def validate_file(self,file):
        if file is None:
            return file

        allowed_extensions={
        ".pdf",
        ".ppt",
        ".pptx",
        ".doc",
        ".docx",

        }

        extension=Path(file.name).suffix.lower()

        if extension not in allowed_extensions:
            raise serializers.ValidationError(
                "Unsupported file type. Upload PDF, Powerpoint, or WOrd documents.")
        max_size=10*1024*1024 #10MB


        if file.size>max_size:
            raise serializers.ValidationError(
                "FIle size cannot excced 10 mb."
            )


        return file

class CourseAssignmentSerializer(serializers.ModelSerializer):
    course_title=serializers.CharField(
        source="course.title",
        read_only=True,
    )

    attachment=serializers.FileField(
        required=False,
        allow_null=True,
        write_only=True,
    )

    has_attachment=serializers.SerializerMethodField()

    class Meta:
        model=CourseAssignment
        fields=[
            "id",
            "course",
            "course_title",
            "title",
            "description",
            "due_at",
            "attachment",
            "has_attachment",
            "max_score",
            "allow_late_submissions",
            "is_published",
            "created_at",
            "updated_at",
        ]

        read_only_fields=[
            "id",
            "course",
            "course_title",
            "created_at",
            "updated_at",
        ]

    def get_has_attachment(self,obj):
            return bool(obj.attachment)


    def validate_max_score(self,value):
            if value <=0:
                raise serializers.ValidationError(
                    "Maximum score must be greater than zero."
                )
            return value

class SubmissionSerializer(serializers.ModelSerializer):
    assignment_title=serializers.CharField(
        source="assignment.title",
        read_only=True,
    )

    student_username=serializers.CharField(
        source="student.username",
        read_only=True,
    )

    file=serializers.FileField(
        required=False,
        allow_null=True,
        write_only=True,
    )
    has_file=serializers.SerializerMethodField()

    class Meta:
        model=Submission
        fields=[
            "id",
            "assignment",
            "assignment_title",
            "student",
            "student_username",
            "text_response",
            "file",
            "has_file",
            "submitted_at",
            "score",
            "feedback",
            "graded_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields=[
            "id",
            "assignment",
            "assignment_title",
            "student",
            "student_username",
            "submitted_at",
            "score",
            "feedback",
            "graded_at",
            "created_at",
            "updated_at",
        ]

    def get_has_file(self,obj):
            return bool(obj.file)

    def validate(self,attrs):
            #during updates,retain existing values for fields
            # that were not included in the request.

            text_response=attrs.get(
                "text_response",
                getattr(self.instance,"text_response",""),
            )
            text_response = text_response or ""

            uploaded_file=attrs.get(
                "file",
                getattr(self.instance,"file",None)

            )

            if not text_response.strip() and not uploaded_file:
                raise serializers.ValidationError(
                    "Provide a text response or attach a file."
                )
            return attrs

class SubmissionGradeSerializer(serializers.ModelSerializer):
     class Meta:
          model=Submission
          fields=[
               "score",
               "feedback",
               "graded_at",
          ]

          read_only_fields=[
               "graded_at",
          ]

     def validate(self,attrs):
          score=attrs.get(
               "score",
               getattr(self.instance,"score",None),

          )


          if score is None:
               raise serializers.ValidationError(
                    "A score is required to grade a submission."
               )

          max_score=self.instance.assignment.max_score

          if score<0 or score>max_score:
               raise serializers.ValidationError({
                    "score":(
                         f"Score must be between 0 and {max_score}."
                    )
               })
          return attrs
