from django.contrib import admin

from .models import Project, Skill


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    """Админка навыков."""

    search_fields = ("name",)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    """Админка проектов: правка и удаление любых проектов."""

    list_display = ("name", "owner", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("name", "owner__email", "owner__name", "owner__surname")
    autocomplete_fields = ("skills",)
    raw_id_fields = ("owner", "participants")
