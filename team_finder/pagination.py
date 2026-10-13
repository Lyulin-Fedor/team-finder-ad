from django.core.paginator import Paginator


def get_page(request, queryset, per_page):
    """Возвращает страницу пагинатора по параметру ?page= из запроса."""
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))
