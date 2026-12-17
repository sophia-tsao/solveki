from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.utils.html import format_html_join
from django.utils.safestring import mark_safe
from .models import (
    Course, Topic, Settings, Classroom, ClassEnrollment, Assignment,
    AssignmentTopic, AssignmentClass, StudentAssignment, ProblemReport,
    AccessEvent, ActivityFlag,
)


# Student privacy: the admin site shows accounts by ID and role only. Names
# are stored encrypted and never decrypted here; emails aren't stored. Seeing
# a student's name takes the audited `reveal_student` command (DESIGN.md,
# "Student privacy").
User = get_user_model()
admin.site.unregister(User)


@admin.register(User)
class PrivateUserAdmin(DjangoUserAdmin):
    list_display = ("id", "username", "is_staff", "date_joined", "last_login")
    list_filter = ("is_staff", "is_superuser", "is_active")
    search_fields = ("=id",)
    ordering = ("id",)
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )


class CourseTopicInline(admin.TabularInline):
    # A topic can be in several courses, so the course page edits its links to
    # topics (the many-to-many table), not the topics themselves.
    model = Topic.courses.through
    extra = 0
    autocomplete_fields = ("topic",)
    verbose_name = "topic"
    verbose_name_plural = "topics"


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("course_name", "grade_level", "is_exam_prep")
    list_filter = ("is_exam_prep",)
    inlines = [CourseTopicInline]


# The "Learn more" link is edited here (seed_topics only fills blank links), so
# it's editable straight from the topic list.
@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ("topic_name", "course_names", "generator_name", "learn_more_url")
    list_editable = ("learn_more_url",)
    list_filter = ("courses",)
    search_fields = ("topic_name", "generator_name")
    filter_horizontal = ("courses",)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("courses")

    @admin.display(description="Courses")
    def course_names(self, obj):
        return ", ".join(c.course_name for c in obj.courses.all())


# Roles are changed from the admin (the /settings/role/ endpoint only lets a
# user set their own role once), so expose it here.
@admin.register(Settings)
class SettingsAdmin(admin.ModelAdmin):
    list_display = ("user_id", "role", "role_chosen", "questions_per_day", "flag_count")
    list_filter = ("role",)
    readonly_fields = ("flag_count",)
    search_fields = ("=user__id",)
    exclude = ("display_name_ct", "email_lookup")


class ClassEnrollmentInline(admin.TabularInline):
    model = ClassEnrollment
    extra = 0


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ("name", "teacher", "join_code", "archived")
    list_filter = ("archived",)
    inlines = [ClassEnrollmentInline]


class AssignmentTopicInline(admin.TabularInline):
    model = AssignmentTopic
    extra = 0


class AssignmentClassInline(admin.TabularInline):
    model = AssignmentClass
    extra = 0


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("title", "teacher", "deck_size")
    inlines = [AssignmentTopicInline, AssignmentClassInline]


@admin.register(StudentAssignment)
class StudentAssignmentAdmin(admin.ModelAdmin):
    list_display = ("student", "assignment", "classroom", "status")
    list_filter = ("status",)


# Student reports of a wrong question/solution, filed from the practice card's
# "Report issue" button. Everything but `resolved` is a record of what the
# student saw and said, so it's read-only; admins tick `resolved` from the list.
@admin.register(ProblemReport)
class ProblemReportAdmin(admin.ModelAdmin):
    list_display = (
        "created_at", "reason", "topic", "course", "user_id",
        "problem_text", "solution_text", "student_answer", "resolved",
    )
    list_editable = ("resolved",)
    list_filter = ("resolved", "reason", "topic__courses", "date")
    search_fields = (
        "details", "problem", "solution", "user_answer",
        "topic__topic_name", "=user__id",
    )
    date_hierarchy = "created_at"
    list_select_related = ("topic", "user")
    readonly_fields = (
        "user", "topic", "course", "reason", "details",
        "problem_text", "solution_text", "steps_text", "student_answer", "date", "created_at",
    )
    fields = readonly_fields + ("resolved",)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("topic__courses")

    @admin.display(description="Course")
    def course(self, obj):
        return obj.topic.home_course if obj.topic else None

    # Problems and solutions are stored with the `$...$` math delimiters the
    # card renders with KaTeX; drop them so "$1+1=$" reads as "1+1=".
    @admin.display(description="Problem", ordering="problem")
    def problem_text(self, obj):
        return obj.problem.replace("$", "")

    @admin.display(description="Solveki's solution", ordering="solution")
    def solution_text(self, obj):
        return obj.solution.replace("$", "")

    @admin.display(description="Steps shown")
    def steps_text(self, obj):
        if not obj.steps:
            return "—"
        lines = []
        for i, step in enumerate(obj.steps, 1):
            line = f"{i}. {step.get('text', '').replace('$', '')}"
            if step.get("math"):
                line += f"  [{step['math']}]"
            lines.append(line)
        return format_html_join(mark_safe("<br>"), "{}", ((line,) for line in lines))

    @admin.display(description="Student's answer", ordering="user_answer")
    def student_answer(self, obj):
        return obj.user_answer or "—"

    def has_add_permission(self, request):
        return False


# The audit trail of name reveals. Read-only: rows can't be added, edited or
# deleted here (the model refuses updates too), and a Cloud Logging copy of
# each row sits in a locked bucket.
@admin.register(AccessEvent)
class AccessEventAdmin(admin.ModelAdmin):
    list_display = ("at", "actor_kind", "actor_id", "purpose", "student_ids", "reason")
    list_filter = ("actor_kind", "purpose")
    date_hierarchy = "at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# Days on which several correct answers came after opening a browser side
# panel (see activity_signals). Read-only, and keyed by user id
# only: no names. Not a finding of cheating, just what teachers are told to
# check in about.
@admin.register(ActivityFlag)
class ActivityFlagAdmin(admin.ModelAdmin):
    list_display = ("date", "user_id", "assignment_id", "unusual_cards", "graded_cards", "created_at")
    list_filter = ("date",)
    search_fields = ("=user__id",)
    date_hierarchy = "date"
    exclude = ("user",)
    readonly_fields = ("user_id", "assignment", "date", "unusual_cards", "graded_cards", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
