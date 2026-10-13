import json
from functools import wraps
from urllib.parse import quote

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .forms import ProjectForm
from .models import Project, Skill

PROJECTS_PER_PAGE = 12
SUGGESTIONS_LIMIT = 10
SKILL_NAME_MAX_LENGTH = Skill._meta.get_field("name").max_length


def json_login_required(view):
    """Для AJAX-эндпоинтов: вместо редиректа на логин отдаём 401 в JSON."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"status": "error", "error": "Требуется авторизация"}, status=401)
        return view(request, *args, **kwargs)

    return wrapper


def error(message, status):
    return JsonResponse({"status": "error", "error": message}, status=status)


def project_list(request):
    projects = Project.objects.select_related("owner").prefetch_related("participants")
    active_skill = request.GET.get("skill", "").strip()
    if active_skill:
        projects = projects.filter(skills__name=active_skill)
    projects = projects.order_by("-created_at")

    page_obj = Paginator(projects, PROJECTS_PER_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "projects/project_list.html",
        {
            "projects": projects,
            "page_obj": page_obj,
            "all_skills": Skill.objects.order_by("name").values_list("name", flat=True),
            "active_skill": active_skill,
            "query_prefix": f"skill={quote(active_skill)}&" if active_skill else "",
        },
    )


def project_detail(request, project_id):
    project = get_object_or_404(
        Project.objects.select_related("owner").prefetch_related("participants", "skills"),
        pk=project_id,
    )
    return render(request, "projects/project-details.html", {"project": project})


@login_required
def create_project(request):
    form = ProjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        project = form.save(commit=False)
        project.owner = request.user
        project.save()
        project.participants.add(request.user)
        return redirect("projects:detail", project_id=project.id)
    return render(request, "projects/create-project.html", {"form": form, "is_edit": False})


@login_required
def edit_project(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.owner_id != request.user.id:
        return redirect("projects:detail", project_id=project.id)
    form = ProjectForm(request.POST or None, instance=project)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("projects:detail", project_id=project.id)
    return render(request, "projects/create-project.html", {"form": form, "is_edit": True})


@require_POST
@json_login_required
def complete_project(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.owner_id != request.user.id:
        return error("Завершить проект может только его автор", 403)
    if project.status != Project.Status.OPEN:
        return error("Проект уже завершён", 400)
    project.status = Project.Status.CLOSED
    project.save(update_fields=["status"])
    return JsonResponse({"status": "ok", "project_status": project.status})


@require_POST
@json_login_required
def toggle_participate(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.owner_id == request.user.id:
        return error("Автор проекта не может отказаться от участия", 400)
    if project.participants.filter(pk=request.user.pk).exists():
        project.participants.remove(request.user)
        participant = False
    else:
        project.participants.add(request.user)
        participant = True
    return JsonResponse({"status": "ok", "participant": participant})


@require_GET
def skills_autocomplete(request):
    query = request.GET.get("q", "").strip()
    skills = (
        Skill.objects.filter(name__istartswith=query)
        .order_by("name")
        .values("id", "name")[:SUGGESTIONS_LIMIT]
    )
    return JsonResponse(list(skills), safe=False)


def read_payload(request):
    """Тело запроса: JSON (так шлёт skills.js) или обычная форма."""
    if request.content_type == "application/json":
        try:
            payload = json.loads(request.body or b"{}")
        except ValueError:
            return None
        return payload if isinstance(payload, dict) else None
    return request.POST


@require_POST
@json_login_required
def add_skill(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.owner_id != request.user.id:
        return error("Управлять навыками может только автор проекта", 403)

    payload = read_payload(request)
    if payload is None:
        return error("Некорректное тело запроса", 400)

    skill_id, name = payload.get("skill_id"), payload.get("name")
    created = False
    if skill_id not in (None, ""):
        try:
            skill = Skill.objects.get(pk=int(skill_id))
        except (TypeError, ValueError, Skill.DoesNotExist):
            return error("Навык не найден", 404)
    elif isinstance(name, str) and name.strip():
        name = name.strip()
        if len(name) > SKILL_NAME_MAX_LENGTH:
            return error("Слишком длинное название навыка", 400)
        skill = Skill.objects.filter(name__iexact=name).first()
        if skill is None:
            skill, created = Skill.objects.get_or_create(name=name)
    else:
        return error("Нужно передать skill_id или name", 400)

    added = not project.skills.filter(pk=skill.pk).exists()
    if added:
        project.skills.add(skill)
    # id и name — дополнительно к полям из ТЗ: именно их читает static/js/skills.js.
    return JsonResponse(
        {
            "skill_id": skill.id,
            "created": created,
            "added": added,
            "id": skill.id,
            "name": skill.name,
        }
    )


@require_POST
@json_login_required
def remove_skill(request, project_id, skill_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.owner_id != request.user.id:
        return error("Управлять навыками может только автор проекта", 403)
    skill = get_object_or_404(Skill, pk=skill_id)
    if not project.skills.filter(pk=skill.pk).exists():
        return error("Этот навык не добавлен в проект", 404)
    project.skills.remove(skill)
    return JsonResponse({"status": "ok"})
