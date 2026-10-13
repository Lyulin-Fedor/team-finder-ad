from django import forms

from .models import Project

STATUS_CHOICES = [("open", "Открыт"), ("closed", "Закрыт")]


class ProjectForm(forms.ModelForm):
    status = forms.ChoiceField(label="Статус", choices=STATUS_CHOICES)

    class Meta:
        model = Project
        fields = ("name", "description", "github_url", "status")
        labels = {
            "name": "Название проекта *",
            "description": "Описание проекта",
            "github_url": "Ссылка на GitHub репозиторий",
        }
        widgets = {
            "description": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Опишите ваш проект..."}
            ),
            "github_url": forms.URLInput(
                attrs={"placeholder": "https://github.com/username/repository"}
            ),
        }
