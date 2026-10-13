import io
import random
import re
import uuid
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.files.base import ContentFile
from django.db import models
from PIL import Image, ImageDraw, ImageFont

from team_finder.validators import validate_github_url

AVATAR_SIZE = 256
AVATAR_FONT = (
    Path(settings.BASE_DIR) / "static" / "fonts" / "Neue_Haas_Grotesk_Display_Pro_75_Bold.otf"
)
# Спокойные пастельные фоны: тёмная буква на них хорошо читается и не слепит.
AVATAR_BACKGROUNDS = [
    (199, 210, 254),
    (186, 230, 253),
    (167, 243, 208),
    (254, 215, 170),
    (253, 186, 216),
    (221, 214, 254),
    (254, 240, 138),
    (204, 251, 241),
]
AVATAR_LETTER_COLOR = (31, 41, 55)

PHONE_RE = re.compile(r"^(?:\+7|8)\d{10}$")


def generate_avatar(name):
    """Квадратная картинка с первой буквой имени на однотонном фоне (PNG в ContentFile)."""
    letter = (name.strip()[:1] or "?").upper()
    image = Image.new("RGB", (AVATAR_SIZE, AVATAR_SIZE), random.choice(AVATAR_BACKGROUNDS))
    font = ImageFont.truetype(str(AVATAR_FONT), int(AVATAR_SIZE * 0.55))
    draw = ImageDraw.Draw(image)
    draw.text(
        (AVATAR_SIZE / 2, AVATAR_SIZE / 2),
        letter,
        font=font,
        fill=AVATAR_LETTER_COLOR,
        anchor="mm",
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.png")


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Email обязателен")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("У суперпользователя is_staff и is_superuser должны быть True")
        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("Email", unique=True)
    name = models.CharField("Имя", max_length=124)
    surname = models.CharField("Фамилия", max_length=124)
    # Заполняется в save(), поэтому blank=True: форме не нужно требовать загрузку файла.
    avatar = models.ImageField("Аватар", upload_to="avatars/", blank=True)
    # null вместо "": регистрация идёт без телефона, а уникальность должна работать.
    phone = models.CharField("Телефон", max_length=12, unique=True, null=True, blank=True)
    github_url = models.URLField("Ссылка на GitHub", blank=True, validators=[validate_github_url])
    about = models.TextField("О себе", max_length=256, blank=True)
    is_active = models.BooleanField("Активен", default=True)
    is_staff = models.BooleanField("Администратор", default=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name", "surname"]

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"

    def __str__(self):
        return f"{self.name} {self.surname} <{self.email}>"

    def save(self, *args, **kwargs):
        if not self.avatar:
            self.avatar = generate_avatar(self.name)
        super().save(*args, **kwargs)
