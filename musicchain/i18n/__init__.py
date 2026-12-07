"""In-website translations for all MusicChain users."""

from musicchain.i18n.catalog import get_catalog, translate
from musicchain.i18n.site_locale import (
    DEFAULT_LOCALE,
    LANG_COOKIE,
    SUPPORTED_LANGUAGES,
    resolve_locale,
    save_user_locale,
    mark_lang_login_toast,
    consume_lang_login_toast,
)

__all__ = [
    "DEFAULT_LOCALE",
    "LANG_COOKIE",
    "SUPPORTED_LANGUAGES",
    "get_catalog",
    "resolve_locale",
    "save_user_locale",
    "translate",
    "mark_lang_login_toast",
    "consume_lang_login_toast",
]
