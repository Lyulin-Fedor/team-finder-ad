# TeamFinder

Платформа, где разработчики, дизайнеры и другие специалисты находят единомышленников для pet-проектов. Пользователи публикуют идеи проектов, указывают, какие навыки нужны, и откликаются на чужие проекты. Проекты можно фильтровать по необходимым навыкам.

Стек: Python, Django 5.2, PostgreSQL (в Docker), Pillow. Приложения: `users` (аккаунты и профили) и `projects` (проекты и навыки).

## Запуск

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env_example .env
docker compose up -d
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Тестовые пользователи: `maria@yandex.ru`, `alexey@example.com`, `dmitry@example.com`, `olga@example.com`, пароль у всех `password`. Тесты: `python manage.py test`.
