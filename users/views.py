from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from projects.models import Project
from team_finder.pagination import get_page
from .constants import USERS_PER_PAGE
from .forms import EditProfileForm, LoginForm, RegisterForm
from .models import User


def register_view(request):
    """Регистрация; после успеха перенаправляет на страницу входа."""
    form = RegisterForm(request.POST or None)
    if not form.is_valid():
        return render(request, "users/register.html", {"form": form})
    form.save()
    return redirect("users:login")


def login_view(request):
    """Вход в систему; после успеха ведёт на next или на список проектов."""
    form = LoginForm(request.POST or None, request=request)
    if not form.is_valid():
        return render(request, "users/login.html", {"form": form})
    login(request, form.user)
    next_url = request.GET.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect("projects:list")


def logout_view(request):
    """Выход из системы."""
    logout(request)
    return redirect("projects:list")


def user_detail(request, user_id):
    """Публичная страница пользователя с его проектами."""
    projects = Project.objects.prefetch_related("participants")
    user = get_object_or_404(
        User.objects.prefetch_related(Prefetch("owned_projects", queryset=projects)),
        pk=user_id,
    )
    return render(request, "users/user-details.html", {"user": user})


def users_list(request):
    """Список всех пользователей с пагинацией."""
    page_obj = get_page(request, User.objects.all(), USERS_PER_PAGE)
    return render(
        request,
        "users/participants.html",
        {
            "participants": page_obj.object_list,
            "page_obj": page_obj,
            "query_prefix": "",
        },
    )


@login_required
def edit_profile(request):
    """Редактирование профиля текущего пользователя."""
    form = EditProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if not form.is_valid():
        return render(request, "users/edit_profile.html", {"form": form})
    form.save()
    return redirect(request.user)


@login_required
def change_password(request):
    """Смена пароля текущего пользователя."""
    form = PasswordChangeForm(request.user, request.POST or None)
    if not form.is_valid():
        return render(request, "users/change_password.html", {"form": form})
    user = form.save()
    update_session_auth_hash(request, user)
    return redirect(user)
