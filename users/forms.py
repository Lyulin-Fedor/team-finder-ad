from django import forms
from django.contrib.auth import authenticate, password_validation

from .constants import PHONE_PATTERN
from .models import User


class RegisterForm(forms.ModelForm):
    """Регистрация: имя, фамилия, email и пароль."""

    password = forms.CharField(label="Пароль", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ("name", "surname", "email", "password")

    def clean_email(self):
        """Проверяет, что email не занят (без учёта регистра)."""
        email = User.objects.normalize_email(self.cleaned_data["email"])
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Пользователь с таким email уже существует.")
        return email

    def clean_password(self):
        """Прогоняет пароль через валидаторы Django."""
        password = self.cleaned_data["password"]
        password_validation.validate_password(password)
        return password

    def save(self, commit=True):
        """Сохраняет пользователя, записывая пароль в виде хеша."""
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    """Вход по email и паролю."""

    email = forms.EmailField(label="Email")
    password = forms.CharField(label="Пароль", widget=forms.PasswordInput)

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.user = None

    def clean(self):
        """Аутентифицирует пользователя; при неудаче добавляет общую ошибку формы."""
        cleaned = super().clean()
        email, password = cleaned.get("email"), cleaned.get("password")
        if email and password:
            self.user = authenticate(self.request, email=email, password=password)
            if self.user is None:
                raise forms.ValidationError("Неверный email или пароль")
        return cleaned


class EditProfileForm(forms.ModelForm):
    """Редактирование профиля пользователя."""

    class Meta:
        model = User
        fields = ("name", "surname", "avatar", "about", "phone", "github_url")

    def clean_phone(self):
        """Проверяет формат и уникальность телефона, приводит номер к виду +7XXXXXXXXXX."""
        phone = self.cleaned_data.get("phone", "")
        if not phone:
            return None
        if not PHONE_PATTERN.match(phone):
            raise forms.ValidationError(
                "Номер телефона должен быть в формате 8XXXXXXXXXX или +7XXXXXXXXXX."
            )
        if phone.startswith("8"):
            phone = "+7" + phone[1:]
        if User.objects.filter(phone=phone).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Этот номер телефона уже используется.")
        return phone
