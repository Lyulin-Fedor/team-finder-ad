import json
from http import HTTPStatus

from django.test import TestCase
from django.urls import reverse

from users.models import User
from .models import Project, Skill


class ProjectsBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            "owner@example.com", "pass12345", name="Олег", surname="Орлов"
        )
        cls.other = User.objects.create_user(
            "other@example.com", "pass12345", name="Ника", surname="Новикова"
        )
        cls.project = Project.objects.create(name="Проект", description="Описание", owner=cls.owner)
        cls.project.participants.add(cls.owner)

    def post_json(self, url, data=None):
        return self.client.post(url, json.dumps(data or {}), content_type="application/json")


class ProjectPagesTests(ProjectsBase):
    def test_root_redirects_to_project_list(self):
        self.assertRedirects(
            self.client.get("/"), reverse("projects:list"), fetch_redirect_response=False
        )

    def test_list_is_paginated_and_sorted(self):
        for i in range(13):
            Project.objects.create(name=f"P{i}", owner=self.owner)
        response = self.client.get(reverse("projects:list"))
        page = response.context["page_obj"]
        self.assertEqual(len(page), 12)
        self.assertEqual(page[0].name, "P12")
        self.assertEqual(
            len(self.client.get(reverse("projects:list"), {"page": 2}).context["page_obj"]), 2
        )

    def test_filter_by_skill(self):
        python, django = Skill.objects.create(name="Python"), Skill.objects.create(name="Django")
        self.project.skills.add(python)
        other = Project.objects.create(name="Другой", owner=self.owner)
        other.skills.add(django)
        response = self.client.get(reverse("projects:list"), {"skill": "Python"})
        self.assertEqual([p.pk for p in response.context["page_obj"]], [self.project.pk])
        self.assertEqual(response.context["active_skill"], "Python")
        self.assertEqual(list(response.context["all_skills"]), ["Django", "Python"])

    def test_detail_page(self):
        response = self.client.get(reverse("projects:detail", args=[self.project.id]))
        self.assertContains(response, "Необходимые навыки")
        self.assertEqual(
            self.client.get(reverse("projects:detail", args=[9999])).status_code,
            HTTPStatus.NOT_FOUND,
        )

    def test_create_requires_login(self):
        self.assertEqual(self.client.get(reverse("projects:create")).status_code, HTTPStatus.FOUND)

    def test_create_sets_owner_and_participant(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("projects:create"),
            {
                "name": "Новый",
                "description": "d",
                "github_url": "https://github.com/x/y",
                "status": "open",
            },
        )
        project = Project.objects.get(name="Новый")
        self.assertRedirects(
            response, reverse("projects:detail", args=[project.id]), fetch_redirect_response=False
        )
        self.assertEqual(project.owner, self.other)
        self.assertIn(self.other, project.participants.all())

    def test_create_validation(self):
        self.client.force_login(self.other)
        for data in (
            {"name": "", "status": "open"},
            {"name": "x", "status": "open", "github_url": "https://gitlab.com/x/y"},
            {"name": "x", "status": "weird"},
        ):
            response = self.client.post(reverse("projects:create"), data)
            self.assertEqual(response.status_code, HTTPStatus.OK, data)
        self.assertEqual(Project.objects.filter(owner=self.other).count(), 0)

    def test_edit_only_by_owner(self):
        url = reverse("projects:edit", args=[self.project.id])
        self.client.force_login(self.other)
        self.client.post(url, {"name": "Взлом", "status": "open"})
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Проект")

        self.client.force_login(self.owner)
        self.assertTrue(self.client.get(url).context["is_edit"])
        self.client.post(url, {"name": "Обновлён", "status": "closed"})
        self.project.refresh_from_db()
        self.assertEqual((self.project.name, self.project.status), ("Обновлён", "closed"))


class ProjectActionsTests(ProjectsBase):
    def test_complete_project(self):
        url = reverse("projects:complete", args=[self.project.id])
        self.assertEqual(self.post_json(url).status_code, HTTPStatus.UNAUTHORIZED)
        self.client.force_login(self.other)
        self.assertEqual(self.post_json(url).status_code, HTTPStatus.FORBIDDEN)
        self.client.force_login(self.owner)
        response = self.post_json(url)
        self.assertEqual(response.json(), {"status": "ok", "project_status": "closed"})
        self.assertEqual(self.post_json(url).status_code, HTTPStatus.BAD_REQUEST)

    def test_toggle_participate(self):
        url = reverse("projects:toggle_participate", args=[self.project.id])
        self.assertEqual(self.post_json(url).status_code, HTTPStatus.UNAUTHORIZED)
        self.client.force_login(self.other)
        self.assertEqual(self.post_json(url).json(), {"status": "ok", "participant": True})
        self.assertIn(self.other, self.project.participants.all())
        self.assertEqual(self.post_json(url).json(), {"status": "ok", "participant": False})
        self.assertEqual(self.client.get(url).status_code, HTTPStatus.METHOD_NOT_ALLOWED)

    def test_owner_cannot_leave_own_project(self):
        self.client.force_login(self.owner)
        response = self.post_json(reverse("projects:toggle_participate", args=[self.project.id]))
        self.assertEqual(response.status_code, HTTPStatus.BAD_REQUEST)
        self.assertIn(self.owner, self.project.participants.all())


class SkillsTests(ProjectsBase):
    def setUp(self):
        for name in ("Python", "PostgreSQL", "pytest", "Django", "Go"):
            Skill.objects.create(name=name)

    def add_url(self):
        return reverse("projects:add_skill", args=[self.project.id])

    def test_autocomplete(self):
        response = self.client.get(reverse("projects:skills"), {"q": "py"})
        self.assertEqual([s["name"] for s in response.json()], ["pytest", "Python"])
        self.assertEqual(set(response.json()[0]), {"id", "name"})

    def test_autocomplete_limit_ten_alphabetical(self):
        for i in range(15):
            Skill.objects.create(name=f"Lang{i:02d}")
        names = [
            s["name"] for s in self.client.get(reverse("projects:skills"), {"q": "lang"}).json()
        ]
        self.assertEqual(names, [f"Lang{i:02d}" for i in range(10)])

    def test_add_existing_skill_by_id(self):
        self.client.force_login(self.owner)
        skill = Skill.objects.get(name="Python")
        data = self.post_json(self.add_url(), {"skill_id": str(skill.id)}).json()
        self.assertEqual(
            (data["skill_id"], data["created"], data["added"]), (skill.id, False, True)
        )
        again = self.post_json(self.add_url(), {"skill_id": skill.id}).json()
        self.assertEqual((again["created"], again["added"]), (False, False))

    def test_add_new_skill_by_name(self):
        self.client.force_login(self.owner)
        data = self.post_json(self.add_url(), {"name": "  Rust "}).json()
        self.assertEqual((data["created"], data["added"], data["name"]), (True, True, "Rust"))
        self.assertTrue(self.project.skills.filter(name="Rust").exists())
        # то же имя в другом регистре не плодит дубликаты
        data = self.post_json(self.add_url(), {"name": "rust"}).json()
        self.assertEqual((data["created"], data["added"]), (False, False))
        self.assertEqual(Skill.objects.filter(name__iexact="rust").count(), 1)

    def test_add_skill_permissions_and_validation(self):
        self.assertEqual(
            self.post_json(self.add_url(), {"name": "Rust"}).status_code, HTTPStatus.UNAUTHORIZED
        )
        self.client.force_login(self.other)
        self.assertEqual(
            self.post_json(self.add_url(), {"name": "Rust"}).status_code, HTTPStatus.FORBIDDEN
        )
        self.client.force_login(self.owner)
        self.assertEqual(self.post_json(self.add_url(), {}).status_code, HTTPStatus.BAD_REQUEST)
        self.assertEqual(
            self.post_json(self.add_url(), {"skill_id": 99999}).status_code, HTTPStatus.NOT_FOUND
        )
        self.assertEqual(
            self.post_json(self.add_url(), {"name": "x" * 125}).status_code, HTTPStatus.BAD_REQUEST
        )
        bad = self.client.post(self.add_url(), "{not json", content_type="application/json")
        self.assertEqual(bad.status_code, HTTPStatus.BAD_REQUEST)

    def test_add_skill_form_encoded(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.add_url(), {"name": "Rust"})
        self.assertEqual(response.json()["created"], True)

    def test_remove_skill(self):
        skill = Skill.objects.get(name="Go")
        self.project.skills.add(skill)
        url = reverse("projects:remove_skill", args=[self.project.id, skill.id])
        self.client.force_login(self.other)
        self.assertEqual(self.post_json(url).status_code, HTTPStatus.FORBIDDEN)
        self.client.force_login(self.owner)
        self.assertEqual(self.post_json(url).status_code, HTTPStatus.OK)
        self.assertFalse(self.project.skills.filter(pk=skill.pk).exists())
        self.assertTrue(Skill.objects.filter(pk=skill.pk).exists())
        self.assertEqual(self.post_json(url).status_code, HTTPStatus.NOT_FOUND)
        missing = reverse("projects:remove_skill", args=[self.project.id, 99999])
        self.assertEqual(self.post_json(missing).status_code, HTTPStatus.NOT_FOUND)
