from django.core.management.base import BaseCommand
from django.db import transaction

from projects.models import Project, Skill
from users.models import User

PASSWORD = "password"

USERS = [
    (
        "maria@yandex.ru",
        "Мария",
        "Петрова",
        "UX/UI дизайнер, увлекаюсь созданием пользовательских интерфейсов.",
    ),
    (
        "alexey@example.com",
        "Алексей",
        "Иванов",
        "Frontend разработчик с опытом работы в React и TypeScript.",
    ),
    (
        "dmitry@example.com",
        "Дмитрий",
        "Сидоров",
        "Backend разработчик, специализируюсь на Python и Django.",
    ),
    (
        "olga@example.com",
        "Ольга",
        "Васильева",
        "Product-менеджер, ищу команду для запуска pet-проектов.",
    ),
]

PROJECTS = [
    (
        "Социальная сеть для программистов",
        "Платформа для общения разработчиков, обмена опытом и поиска команды.",
        ["Python", "Django", "React"],
    ),
    (
        "Мобильное приложение для фитнеса",
        "Приложение для тренировок и питания. Ищем мобильных разработчиков и дизайнера.",
        ["Flutter", "Figma"],
    ),
    (
        "Приложение для инвестиций",
        "Ищу UX/UI-дизайнера. В команде уже есть product-менеджер.",
        ["Figma", "SQL"],
    ),
    (
        "Трекер привычек",
        "Минималистичный трекер привычек с напоминаниями и статистикой.",
        ["TypeScript", "React"],
    ),
    (
        "Агрегатор вакансий",
        "Сервис собирает вакансии из разных источников и фильтрует их по навыкам.",
        ["Python", "PostgreSQL", "Docker"],
    ),
    (
        "Бот для изучения языков",
        "Telegram-бот с карточками слов и интервальными повторениями.",
        ["Python", "Docker"],
    ),
    (
        "Платформа для хакатонов",
        "Сайт для организации хакатонов: регистрация команд, трекинг, жюри.",
        ["Django", "PostgreSQL", "JavaScript"],
    ),
    (
        "Open-source редактор заметок",
        "Заметки в Markdown с синхронизацией между устройствами.",
        ["TypeScript", "Rust"],
    ),
    (
        "Карта городских событий",
        "Интерактивная карта концертов, выставок и митапов в городе.",
        ["JavaScript", "PostgreSQL"],
    ),
    (
        "Сервис аренды инструментов",
        "Соседи сдают друг другу в аренду инструменты и технику.",
        ["Django", "Figma"],
    ),
    (
        "Игра-головоломка",
        "Небольшая 2D-головоломка для браузера, нужны художник и разработчик.",
        ["JavaScript", "Figma"],
    ),
    (
        "Дашборд личных финансов",
        "Учёт расходов и доходов с графиками и категориями.",
        ["React", "SQL"],
    ),
    (
        "Планировщик путешествий",
        "Совместное планирование маршрутов и бюджета поездок.",
        ["Flutter", "Python"],
    ),
    (
        "Генератор резюме",
        "Конструктор резюме с экспортом в PDF и несколькими шаблонами.",
        ["TypeScript", "Docker"],
    ),
]


class Command(BaseCommand):
    help = "Создаёт демо-данные: пользователей, навыки и проекты (повторный запуск безопасен)."

    @transaction.atomic
    def handle(self, *args, **options):
        """Создаёт демо-пользователей, навыки и проекты."""
        users = []
        for email, name, surname, about in USERS:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={"name": name, "surname": surname, "about": about},
            )
            if created:
                user.set_password(PASSWORD)
                user.save()
            users.append(user)

        for index, (title, description, skills) in enumerate(PROJECTS):
            owner = users[index % len(users)]
            project, created = Project.objects.get_or_create(
                name=title,
                owner=owner,
                defaults={"description": description},
            )
            if not created:
                continue
            project.participants.add(owner, users[(index + 1) % len(users)])
            for skill_name in skills:
                skill, _ = Skill.objects.get_or_create(name=skill_name)
                project.skills.add(skill)
            if index % 5 == 4:
                project.status = Project.Status.CLOSED
                project.save(update_fields=["status"])

        emails = ", ".join(u.email for u in users)
        self.stdout.write(
            self.style.SUCCESS(f"Готово. Пользователи: {emails}; пароль у всех: {PASSWORD}")
        )
