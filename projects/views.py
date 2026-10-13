import json
from functools import wraps
from http import HTTPStatus
from urllib.parse import quote

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from team_finder.pagination import get_page
from .constants import PROJECTS_PER_PAGE, SKILL_NAME_MAX_LENGTH, SUGGESTIONS_LIMIT
from .forms import ProjectForm
from .models import Project, Skill


def error(message, status):
    """JSON-ответ с ошибкой и HTTP-статусом."""
    return JsonResponse({"status": "error", "error": message}, status=status)


def json_login_required(view):
    """Для AJAX-запросов: неавторизованному возвращает JSON с кодом 401."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error("Требуется авторизация", HTTPStatus.UNAUTHORIZED)
        return view(request, *args, **kwargs)

    return wrapper


def project_list(request):
    """Список проектов с фильтром по навыку (?skill=) и пагинацией."""
    projects = Project.objects.select_related("owner").prefetch_related("participants")
    active_skill = request.GET.get("skill", "").strip()
    if active_skill:
        projects = projects.filter(skills__name=active_skill)

    return render(
        request,
        "projects/project_list.html",
        {
            "projects": projects,
            "page_obj": get_page(request, projects, PROJECTS_PER_PAGE),
            "all_skills": Skill.objects.values_list("name", flat=True),
            "active_skill": active_skill,
            "query_prefix": f"skill={quote(active_skill)}&" if active_skill else "",
        },
    )


def project_detail(request, project_id):
    """Страница проекта."""
    project = get_object_or_404(
        Project.objects.select_related("owner").prefetch_related("participants", "skills"),
        pk=project_id,
    )
    return render(request, "projects/project-details.html", {"project": project})


@login_required
def create_project(request):
    """Создание проекта: автор становится его участником."""
    form = ProjectForm(request.POST or None)
    if not form.is_valid():
        return render(request, "projects/create-project.html", {"form": form, "is_edit": False})
    project = form.save(commit=False)
    project.owner = request.user
    project.save()
    project.participants.add(request.user)
    return redirect(project)


@login_required
def edit_project(request, project_id):
    """Редактирование проекта; доступно только автору."""
    project = get_object_or_404(Project.objects.select_related("owner"), pk=project_id)
    if project.owner != request.user:
        return redirect(project)
    form = ProjectForm(request.POST or None, instance=project)
    if not form.is_valid():
        return render(request, "projects/create-project.html", {"form": form, "is_edit": True})
    form.save()
    return redirect(project)


@require_POST
@json_login_required
def complete_project(request, project_id):
    """Завершение открытого проекта автором."""
    project = get_object_or_404(Project.objects.select_related("owner"), pk=project_id)
    if project.owner != request.user:
        return error("Завершить проект может только его автор", HTTPStatus.FORBIDDEN)
    if project.status != Project.Status.OPEN:
        return error("Проект уже завершён", HTTPStatus.BAD_REQUEST)
    project.status = Project.Status.CLOSED
    project.save(update_fields=["status"])
    return JsonResponse({"status": "ok", "project_status": project.status})


@require_POST
@json_login_required
def toggle_participate(request, project_id):
    """Вступление в проект или выход из него."""
    project = get_object_or_404(Project.objects.select_related("owner"), pk=project_id)
    if project.owner == request.user:
        return error("Автор проекта не может отказаться от участия", HTTPStatus.BAD_REQUEST)
    is_participant = project.participants.filter(pk=request.user.pk).exists()
    if is_participant:
        project.participants.remove(request.user)
    else:
        project.participants.add(request.user)
    return JsonResponse({"status": "ok", "participant": not is_participant})


@require_GET
def skills_autocomplete(request):
    """Подсказки навыков по началу названия (первые десять по алфавиту)."""
    query = request.GET.get("q", "").strip()
    skills = Skill.objects.filter(name__istartswith=query).values("id", "name")
    return JsonResponse(list(skills[:SUGGESTIONS_LIMIT]), safe=False)


def read_payload(request):
    """Читает тело запроса: JSON или обычную форму."""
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
    """Добавляет навык проекту по skill_id или создаёт новый по name."""
    project = get_object_or_404(Project.objects.select_related("owner"), pk=project_id)
    if project.owner != request.user:
        return error("Управлять навыками может только автор проекта", HTTPStatus.FORBIDDEN)

    payload = read_payload(request)
    if payload is None:
        return error("Некорректное тело запроса", HTTPStatus.BAD_REQUEST)

    skill_id, name = payload.get("skill_id"), payload.get("name")
    created = False
    if skill_id not in (None, ""):
        skill = get_object_or_404(Skill, pk=skill_id)
    elif isinstance(name, str) and name.strip():
        name = name.strip()
        if len(name) > SKILL_NAME_MAX_LENGTH:
            return error("Слишком длинное название навыка", HTTPStatus.BAD_REQUEST)
        skill = Skill.objects.filter(name__iexact=name).first()
        if skill is None:
            skill, created = Skill.objects.get_or_create(name=name)
    else:
        return error("Нужно передать skill_id или name", HTTPStatus.BAD_REQUEST)

    added = not project.skills.filter(pk=skill.pk).exists()
    if added:
        project.skills.add(skill)
    return JsonResponse(
        {
            "skill_id": skill.pk,
            "created": created,
            "added": added,
            "id": skill.pk,
            "name": skill.name,
        }
    )


@require_POST
@json_login_required
def remove_skill(request, project_id, skill_id):
    """Убирает навык из проекта; сам навык остаётся в базе."""
    project = get_object_or_404(Project.objects.select_related("owner"), pk=project_id)
    if project.owner != request.user:
        return error("Управлять навыками может только автор проекта", HTTPStatus.FORBIDDEN)
    skill = get_object_or_404(Skill, pk=skill_id)
    if not project.skills.filter(pk=skill.pk).exists():
        return error("Этот навык не добавлен в проект", HTTPStatus.NOT_FOUND)
    project.skills.remove(skill)
    return JsonResponse({"status": "ok"})
