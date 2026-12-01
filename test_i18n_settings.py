import unittest

from i18n import LANGUAGES, translate


class LanguageSettingsTests(unittest.TestCase):
    def test_five_locales_are_available(self):
        self.assertEqual(set(LANGUAGES), {"ru", "en", "es", "fr", "zh"})

    def test_russian_is_source_language(self):
        self.assertEqual(translate("ru", "Настройки"), "Настройки")

    def test_settings_labels_are_translated(self):
        expected = {
            "en": ("Settings", "Interface language", "Theme", "Automatic", "Light", "Dark"),
            "es": ("Ajustes", "Idioma de la interfaz", "Tema", "Automática", "Claro", "Oscuro"),
            "fr": ("Paramètres", "Langue de l’interface", "Thème", "Automatique", "Clair", "Sombre"),
            "zh": ("设置", "界面语言", "主题", "自动", "浅色", "深色"),
        }
        for language, values in expected.items():
            with self.subTest(language=language):
                self.assertEqual(tuple(translate(language, x) for x in ("Настройки", "Язык интерфейса", "Тема", "Автоматическая", "Светлая", "Тёмная")), values)
                self.assertNotEqual(translate(language, "Автоматическая тема следует оформлению Windows."), "Автоматическая тема следует оформлению Windows.")

    def test_primary_navigation_is_localized(self):
        for language in ("en", "es", "fr", "zh"):
            with self.subTest(language=language):
                self.assertNotEqual(translate(language, "Катушки"), "Катушки")
                self.assertNotEqual(translate(language, "Журнал"), "Журнал")

    def test_theme_setting_labels_are_localized(self):
        for language in ("en", "es", "fr", "zh"):
            with self.subTest(language=language):
                for source in ("Тёмная", "Светлая", "Язык будет применён сразу"):
                    self.assertNotEqual(translate(language, source), source)

    def test_cloud_inventory_names_remain_verbatim(self):
        spool_name = "НИТ PETG Basic · чёрный"
        for language in LANGUAGES:
            self.assertEqual(translate(language, spool_name), spool_name)

    def test_unknown_error_payload_is_preserved(self):
        detail = "unexpected cloud status 403"
        for language in LANGUAGES:
            self.assertEqual(translate(language, detail), detail)


if __name__ == "__main__":
    unittest.main()
