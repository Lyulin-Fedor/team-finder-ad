from django.urls import path, re_path

from . import views

app_name = "projects"

urlpatterns = [
    path("list/", views.project_list, name="list"),
    path("create-project/", views.create_project, name="create"),
    path("skills/", views.skills_autocomplete, name="skills"),
    path("<int:project_id>/", views.project_detail, name="detail"),
    path("<int:project_id>/edit/", views.edit_project, name="edit"),
    path("<int:project_id>/complete/", views.complete_project, name="complete"),
    # В ТЗ эти адреса записаны без завершающего слеша, а skills.js/projects.js ходят со слешем.
    re_path(
        r"^(?P<project_id>\d+)/toggle-participate/?$",
        views.toggle_participate,
        name="toggle_participate",
    ),
    re_path(r"^(?P<project_id>\d+)/skills/add/?$", views.add_skill, name="add_skill"),
    path("<int:project_id>/skills/<int:skill_id>/remove/", views.remove_skill, name="remove_skill"),
]
