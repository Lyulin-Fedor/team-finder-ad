import re

from django.conf import settings

NAME_MAX_LENGTH = 124
SURNAME_MAX_LENGTH = 124
PHONE_MAX_LENGTH = 12
ABOUT_MAX_LENGTH = 256
USERS_PER_PAGE = 12

PHONE_PATTERN = re.compile(r"^(?:\+7|8)\d{10}$")

AVATAR_SIZE = 256
AVATAR_LETTER_RATIO = 0.55
AVATAR_FONT = settings.BASE_DIR / "static" / "fonts" / "Neue_Haas_Grotesk_Display_Pro_75_Bold.otf"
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
