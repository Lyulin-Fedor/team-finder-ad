from urllib.parse import urlparse

from django.core.exceptions import ValidationError

GITHUB_HOSTS = {"github.com", "www.github.com"}


def validate_github_url(value):
    """Проверяет, что ссылка ведёт на github.com."""
    host = (urlparse(value).hostname or "").lower()
    if host not in GITHUB_HOSTS:
        raise ValidationError("Ссылка должна вести на GitHub (github.com).")
