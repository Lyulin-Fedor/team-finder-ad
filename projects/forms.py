from django import forms

from .models import Project


class ProjectForm(forms.ModelForm):
    """Создание и редактирование проекта."""

    class Meta:
        model = Project
        fields = ("name", "description", "github_url", "status")
        widgets = {
            "description": forms.Textarea(attrs={"placeholder": "Опишите ваш проект..."}),
            "github_url": forms.URLInput(
                attrs={"placeholder": "https://github.com/username/repository"}
            ),
        }
