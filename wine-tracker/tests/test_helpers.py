"""
Unit tests for pure helper functions in app.py.
These tests don't need Flask request context (where possible).
"""
import os
import sys

import pytest

APP_DIR = os.path.join(os.path.dirname(__file__), "..", "app")
sys.path.insert(0, APP_DIR)

import app as wine_app


# ── load_options() ────────────────────────────────────────────────────────────

class TestLoadOptions:
    def test_defaults_when_file_missing(self, monkeypatch):
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", "/nonexistent/options.json")
        opts = wine_app.load_options()
        assert opts["currency"] == "CHF"
        assert opts["language"] == "de"
        assert opts["ai_provider"] == "none"

    def test_loads_from_json(self, tmp_path, monkeypatch):
        opts_file = tmp_path / "options.json"
        opts_file.write_text('{"currency": "EUR", "language": "en"}')
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", str(opts_file))
        opts = wine_app.load_options()
        assert opts["currency"] == "EUR"
        assert opts["language"] == "en"
        # Defaults still present for unset keys
        assert opts["ai_provider"] == "none"

    def test_backward_compat_anthropic_autodetect(self, tmp_path, monkeypatch):
        opts_file = tmp_path / "options.json"
        opts_file.write_text('{"anthropic_api_key": "sk-test-123"}')
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", str(opts_file))
        opts = wine_app.load_options()
        assert opts["ai_provider"] == "anthropic"

    def test_invalid_json_uses_defaults(self, tmp_path, monkeypatch):
        opts_file = tmp_path / "options.json"
        opts_file.write_text("{broken json")
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", str(opts_file))
        opts = wine_app.load_options()
        assert opts["currency"] == "CHF"


# ── _is_ai_configured() ──────────────────────────────────────────────────────

class TestIsAiConfigured:
    def test_none_provider(self):
        assert wine_app._is_ai_configured({"ai_provider": "none"}) is False

    def test_anthropic_with_key(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "anthropic", "anthropic_api_key": "sk-123"}
        ) is True

    def test_anthropic_without_key(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "anthropic", "anthropic_api_key": ""}
        ) is False

    def test_openai_with_key(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "openai", "openai_api_key": "sk-456"}
        ) is True

    def test_openrouter_with_key(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "openrouter", "openrouter_api_key": "or-789"}
        ) is True

    def test_ollama_with_host(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "ollama", "ollama_host": "http://localhost:11434"}
        ) is True

    def test_ollama_empty_host(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "ollama", "ollama_host": ""}
        ) is False

    def test_openai_compatible_with_base_url_and_model(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "openai_compatible",
             "openai_compatible_base_url": "http://localhost:11434/v1",
             "openai_compatible_model": "llama3.2"}
        ) is True

    def test_openai_compatible_without_model(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "openai_compatible",
             "openai_compatible_base_url": "http://localhost:11434/v1",
             "openai_compatible_model": ""}
        ) is False

    def test_openai_compatible_without_base_url(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "openai_compatible",
             "openai_compatible_base_url": "",
             "openai_compatible_model": "llama3.2"}
        ) is False

    def test_unknown_provider(self):
        assert wine_app._is_ai_configured({"ai_provider": "unknown"}) is False

    def test_whitespace_in_key(self):
        assert wine_app._is_ai_configured(
            {"ai_provider": "anthropic", "anthropic_api_key": "   "}
        ) is False


# ── allowed() ─────────────────────────────────────────────────────────────────

class TestAllowed:
    @pytest.mark.parametrize("filename,expected", [
        ("photo.jpg", True),
        ("photo.jpeg", True),
        ("photo.png", True),
        ("photo.webp", True),
        ("photo.gif", True),
        ("photo.JPG", True),      # case-insensitive
        ("photo.bmp", False),
        ("photo.svg", False),
        ("photo", False),          # no extension
        (".jpg", True),            # edge case: dot + ext
        ("photo.txt", False),
        ("photo.pdf", False),
    ])
    def test_allowed_extensions(self, filename, expected):
        assert wine_app.allowed(filename) == expected


# ── geocode_region() ──────────────────────────────────────────────────────────

class TestGeocodeRegion:
    def test_none_input(self):
        assert wine_app.geocode_region(None) is None

    def test_empty_string(self):
        assert wine_app.geocode_region("") is None

    def test_exact_match(self):
        coords = wine_app.geocode_region("Bordeaux")
        assert coords is not None
        assert isinstance(coords, list)
        assert len(coords) == 2

    def test_case_insensitive(self):
        c1 = wine_app.geocode_region("bordeaux")
        c2 = wine_app.geocode_region("BORDEAUX")
        c3 = wine_app.geocode_region("Bordeaux")
        assert c1 == c2 == c3

    def test_country_match(self):
        assert wine_app.geocode_region("Frankreich") is not None
        assert wine_app.geocode_region("France") is not None

    def test_substring_match(self):
        # "Toskana, Italien" should find "toskana"
        coords = wine_app.geocode_region("Toskana, Italien")
        assert coords is not None

    def test_unknown_region(self):
        assert wine_app.geocode_region("Planet Mars") is None


# ── format_date_filter() ──────────────────────────────────────────────────────

class TestFormatDate:
    def test_empty_value(self, app):
        with app.app_context():
            assert wine_app.format_date_filter("") == ""
            assert wine_app.format_date_filter(None) == ""

    def test_valid_date_german(self, app, monkeypatch):
        monkeypatch.setattr(wine_app, "LANG", "de")
        with app.app_context():
            result = wine_app.format_date_filter("2024-03-15")
            assert result == "15.03.2024"

    def test_valid_date_english(self, app, monkeypatch):
        monkeypatch.setattr(wine_app, "LANG", "en")
        with app.app_context():
            result = wine_app.format_date_filter("2024-03-15")
            assert result == "03/15/2024"

    def test_invalid_date(self, app):
        with app.app_context():
            assert wine_app.format_date_filter("not-a-date") == "not-a-date"


# ── thousands_filter() ────────────────────────────────────────────────────────

class TestThousands:
    def test_swiss_apostrophe_and_rounding(self, monkeypatch):
        monkeypatch.setattr(wine_app, "LANG", "de")
        assert wine_app.thousands_filter(12500) == "12'500"
        assert wine_app.thousands_filter(1234.56) == "1'235"
        assert wine_app.thousands_filter(950) == "950"

    def test_separator_follows_the_language(self, monkeypatch):
        monkeypatch.setattr(wine_app, "LANG", "en")
        assert wine_app.thousands_filter(12500) == "12,500"


# ── drink_window_status() ─────────────────────────────────────────────────────

class TestDrinkWindowStatus:
    @pytest.mark.parametrize("drink_from, drink_until, expected", [
        (2015, 2025, "past"),
        (2020, 2026, "last"),
        (None, 2026, "last"),
        (2020, 2030, "in"),
        (2026, 2030, "in"),
        (None, 2030, "in"),
        ("2020", "2030", "in"),
        (2028, 2035, "future"),
        (2028, None, "future"),
        (2020, None, None),
        (None, None, None),
        ("", "", None),
    ])
    def test_status(self, drink_from, drink_until, expected):
        assert wine_app.drink_window_status(drink_from, drink_until, 2026) == expected


# ── consumption_forecast() ────────────────────────────────────────────────────

class TestConsumptionForecast:
    def test_rate_and_reach(self):
        forecast = wine_app.consumption_forecast(consumed=6, days=91.32, stock=30)
        assert forecast["per_month"] == pytest.approx(2.0)
        assert forecast["reach_months"] == pytest.approx(15.0)

    def test_needs_60_days_of_history(self):
        assert wine_app.consumption_forecast(consumed=6, days=59, stock=30) is None

    def test_needs_3_consumed_bottles(self):
        assert wine_app.consumption_forecast(consumed=2, days=180, stock=30) is None


# ── translate_wine_type() ─────────────────────────────────────────────────────

class TestTranslateWineType:
    def test_known_type(self, app, monkeypatch):
        from translations import TRANSLATIONS
        monkeypatch.setattr(wine_app, "T", TRANSLATIONS["en"])
        with app.app_context():
            result = wine_app.translate_wine_type("Rotwein")
            assert result == "Red Wine"

    def test_unknown_type_passthrough(self, app):
        with app.app_context():
            assert wine_app.translate_wine_type("UnknownType") == "UnknownType"


# ── _wine_json_schema() / _wine_json_rules() ─────────────────────────────────

class TestWineJsonSchema:
    def test_schema_contains_all_fields(self):
        schema = wine_app._wine_json_schema()
        for field in ["name", "year", "type", "region", "grape", "price", "notes", "bottle_format"]:
            assert field in schema

    def test_rules_contain_bottle_format(self):
        rules = wine_app._wine_json_rules("de")
        assert "bottle_format" in rules
        assert "0.75" in rules


# ── ENV variable config override ─────────────────────────────────────────────

class TestEnvConfig:
    """Tests for ENV variable configuration override (standalone Docker)."""

    # All ENV keys that load_options() reads - clear them before each test
    _ENV_KEYS = [
        "CURRENCY", "LANGUAGE", "AI_PROVIDER",
        "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL",
        "OPENAI_API_KEY", "OPENAI_MODEL",
        "OPENROUTER_API_KEY", "OPENROUTER_MODEL",
        "OLLAMA_HOST", "OLLAMA_MODEL",
        "OPENAI_COMPATIBLE_BASE_URL", "OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_MODEL",
    ]

    def _clear_env(self, monkeypatch):
        for key in self._ENV_KEYS:
            monkeypatch.delenv(key, raising=False)

    def test_env_overrides_defaults(self, monkeypatch):
        """ENV vars should override built-in defaults when no options.json exists."""
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", "/nonexistent/options.json")
        self._clear_env(monkeypatch)
        monkeypatch.setenv("CURRENCY", "EUR")
        monkeypatch.setenv("LANGUAGE", "en")
        opts = wine_app.load_options()
        assert opts["currency"] == "EUR"
        assert opts["language"] == "en"

    def test_env_overrides_options_json(self, tmp_path, monkeypatch):
        """ENV vars should take precedence over options.json values."""
        opts_file = tmp_path / "options.json"
        opts_file.write_text('{"currency": "CHF", "language": "de"}')
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", str(opts_file))
        self._clear_env(monkeypatch)
        monkeypatch.setenv("CURRENCY", "USD")
        opts = wine_app.load_options()
        assert opts["currency"] == "USD"  # ENV wins
        assert opts["language"] == "de"   # options.json kept

    def test_options_json_still_works(self, tmp_path, monkeypatch):
        """options.json values should work when no ENV override is set."""
        opts_file = tmp_path / "options.json"
        opts_file.write_text('{"currency": "EUR"}')
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", str(opts_file))
        self._clear_env(monkeypatch)
        opts = wine_app.load_options()
        assert opts["currency"] == "EUR"

    def test_all_env_keys_mapped(self, monkeypatch):
        """All ENV keys in env_map should be applied correctly."""
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", "/nonexistent/options.json")
        self._clear_env(monkeypatch)
        monkeypatch.setenv("AI_PROVIDER", "openai")
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
        monkeypatch.setenv("OPENAI_MODEL", "gpt-5")
        opts = wine_app.load_options()
        assert opts["ai_provider"] == "openai"
        assert opts["openai_api_key"] == "sk-test-key"
        assert opts["openai_model"] == "gpt-5"

    def test_empty_env_does_not_override(self, tmp_path, monkeypatch):
        """Empty string ENV vars should not override options.json."""
        opts_file = tmp_path / "options.json"
        opts_file.write_text('{"currency": "CHF"}')
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", str(opts_file))
        self._clear_env(monkeypatch)
        # os.environ.get returns "" for empty string, but load_options
        # only overrides when val is truthy
        monkeypatch.setenv("CURRENCY", "")
        opts = wine_app.load_options()
        assert opts["currency"] == "CHF"  # empty ENV should not override


# ── View modal translations ─────────────────────────────────────────────────

class TestViewModalTranslations:
    def test_view_modal_translations_all_languages(self):
        """All 7 languages should have view modal translation keys."""
        from translations import TRANSLATIONS
        for lang in TRANSLATIONS:
            assert "modal_view_title" in TRANSLATIONS[lang], f"Missing modal_view_title in {lang}"
            assert "btn_close" in TRANSLATIONS[lang], f"Missing btn_close in {lang}"
            assert "view_drink_window" in TRANSLATIONS[lang], f"Missing view_drink_window in {lang}"


# ── Out-of-stock translations ────────────────────────────────────────────────

class TestOutOfStockTranslations:
    def test_out_of_stock_keys_in_all_languages(self):
        """All 7 languages need the out-of-stock ribbon and settings keys, non-empty."""
        from translations import TRANSLATIONS
        for lang in TRANSLATIONS:
            for key in ("ribbon_empty", "settings_show_empty"):
                assert key in TRANSLATIONS[lang], f"Missing {key} in {lang}"
                assert TRANSLATIONS[lang][key].strip(), f"Empty {key} in {lang}"


# ── UI string translations (login, image actions, import errors) ─────────────

class TestUiStringTranslations:
    def test_keys_in_all_languages(self):
        """All 7 languages need the login, image action and import error keys."""
        from translations import TRANSLATIONS
        keys = (
            "login_username", "login_password", "login_submit", "login_error",
            "img_rotate", "img_delete", "filter_button",
            "import_err_no_file", "import_err_empty", "import_err_token",
            "import_err_strategy", "import_err_expired", "import_err_not_prepared",
        )
        for lang in TRANSLATIONS:
            for key in keys:
                assert key in TRANSLATIONS[lang], f"Missing {key} in {lang}"
                assert TRANSLATIONS[lang][key].strip(), f"Empty {key} in {lang}"

    def test_key_parity_across_languages(self):
        """Every language exposes exactly the same key set."""
        from translations import TRANSLATIONS
        base = set(TRANSLATIONS["de"])
        for lang, entries in TRANSLATIONS.items():
            assert set(entries) == base, f"Key drift in {lang}"


# ── parse_user_string / DEV_AUTH ─────────────────────────────────────────────

class TestParseUserString:
    """Tests for parse_user_string() used by AUTH_ENABLED and DEV_AUTH."""

    def test_single_user_default_role(self):
        """Single user without role should default to 'admin'."""
        from werkzeug.security import check_password_hash
        result = wine_app.parse_user_string("myuser:mypass")
        assert "myuser" in result
        assert result["myuser"]["role"] == "admin"
        assert check_password_hash(result["myuser"]["hash"], "mypass")

    def test_single_user_with_role(self):
        """Single user with explicit role should use that role."""
        result = wine_app.parse_user_string("viewer:secret:readonly")
        assert "viewer" in result
        assert result["viewer"]["role"] == "readonly"

    def test_multiple_users(self):
        """Comma-separated users should all be parsed."""
        result = wine_app.parse_user_string("admin:pass1:admin,viewer:pass2:readonly")
        assert len(result) == 2
        assert result["admin"]["role"] == "admin"
        assert result["viewer"]["role"] == "readonly"

    def test_empty_string(self):
        """Empty string should return empty dict."""
        result = wine_app.parse_user_string("")
        assert result == {}

    def test_whitespace_only(self):
        """Whitespace-only string should return empty dict."""
        result = wine_app.parse_user_string("   ")
        assert result == {}

    def test_strips_whitespace(self):
        """Whitespace around entries should be stripped."""
        result = wine_app.parse_user_string("  admin : pass : admin , viewer : pw : readonly  ")
        assert "admin" in result
        assert "viewer" in result
        assert result["admin"]["role"] == "admin"
        assert result["viewer"]["role"] == "readonly"

    def test_invalid_entry_skipped(self):
        """Entries without colon should be skipped."""
        result = wine_app.parse_user_string("valid:pass,invalidentry")
        assert len(result) == 1
        assert "valid" in result

    def test_password_hash_is_valid(self):
        """Parsed passwords should be properly hashed and verifiable."""
        from werkzeug.security import check_password_hash
        result = wine_app.parse_user_string("test:hunter2")
        assert check_password_hash(result["test"]["hash"], "hunter2")
        assert not check_password_hash(result["test"]["hash"], "wrongpass")


# ── _build_wine_cellar_context() ──────────────────────────────────────────────

class TestBuildWineCellarContext:
    """AI sommelier context must include the fields the chat CRUD feature needs."""

    def test_empty_cellar_returns_empty_string(self, app):
        with app.app_context():
            text, count = wine_app._build_wine_cellar_context()
        assert text == ""
        assert count == 0

    def test_includes_quantity_rating_and_location(self, app, sample_wine):
        """Chat CRUD needs quantity, rating and location to answer stock/search questions."""
        with app.app_context():
            text, count = wine_app._build_wine_cellar_context()
        assert count == 1
        assert "Château Test" in text
        # Context must carry data required for CRUD / search use cases
        assert "Menge: 3" in text
        assert "Bewertung: 4/5" in text
        assert "Lagerort: Keller A" in text

    def test_includes_id_for_crud_references(self, app, sample_wine):
        """IDs are required so the AI can reference a specific wine for CRUD ops."""
        wine_id = sample_wine["wine"]["id"]
        with app.app_context():
            text, _ = wine_app._build_wine_cellar_context()
        assert f"[ID:{wine_id}]" in text

    def test_skips_out_of_stock_wines(self, app, client, sample_wine):
        """Wines with quantity=0 should not appear in the AI context."""
        wine_id = sample_wine["wine"]["id"]
        # Drain the wine
        with app.app_context():
            db = wine_app.get_db()
            db.execute("UPDATE wines SET quantity = 0 WHERE id = ?", (wine_id,))
            db.commit()
            text, count = wine_app._build_wine_cellar_context()
        assert count == 0
        assert text == ""

    def test_respects_language_setting(self, app, sample_wine, monkeypatch):
        """Labels should follow the configured language."""
        monkeypatch.setattr(wine_app, "LANG", "en")
        with app.app_context():
            text, _ = wine_app._build_wine_cellar_context()
        assert "Quantity: 3 btl." in text
        assert "Rating: 4/5" in text
        assert "Location: Keller A" in text

    def test_falls_back_to_english_for_unknown_language(self, app, sample_wine, monkeypatch):
        monkeypatch.setattr(wine_app, "LANG", "xx")
        with app.app_context():
            text, _ = wine_app._build_wine_cellar_context()
        # English fallback applied
        assert "Vintage 2020" in text


# ── warn_missing_secret_key() ─────────────────────────────────────────────────

class TestSecretKeyWarning:
    def test_warns_when_auth_enabled_without_secret_key(self, monkeypatch, capsys):
        monkeypatch.setattr(wine_app, "AUTH_ENABLED", True)
        monkeypatch.delenv("SECRET_KEY", raising=False)
        wine_app.warn_missing_secret_key()
        assert "SECRET_KEY" in capsys.readouterr().out

    def test_silent_when_secret_key_set(self, monkeypatch, capsys):
        monkeypatch.setattr(wine_app, "AUTH_ENABLED", True)
        monkeypatch.setenv("SECRET_KEY", "some-persistent-key")
        wine_app.warn_missing_secret_key()
        assert capsys.readouterr().out == ""

    def test_silent_when_auth_disabled(self, monkeypatch, capsys):
        monkeypatch.setattr(wine_app, "AUTH_ENABLED", False)
        monkeypatch.delenv("SECRET_KEY", raising=False)
        wine_app.warn_missing_secret_key()
        assert capsys.readouterr().out == ""


# ── Production server dependency ──────────────────────────────────────────────

class TestServerDependency:
    def test_waitress_is_available(self):
        """app.py serves via waitress in production - the import must work."""
        import waitress  # noqa: F401


# ── chat_opts() ───────────────────────────────────────────────────────────────

class TestChatOpts:
    def test_chat_model_overrides_provider_model(self):
        opts = {"ai_provider": "openai", "openai_model": "gpt-mini", "chat_model": "gpt-big"}
        out = wine_app.chat_opts(opts)
        assert out["openai_model"] == "gpt-big"
        assert opts["openai_model"] == "gpt-mini"

    def test_without_chat_model_opts_unchanged(self):
        opts = {"ai_provider": "openai", "openai_model": "gpt-mini", "chat_model": ""}
        assert wine_app.chat_opts(opts) is opts

    def test_unknown_provider_unchanged(self):
        opts = {"ai_provider": "none", "chat_model": "gpt-big"}
        assert wine_app.chat_opts(opts) == opts

    def test_chat_model_overrides_openai_compatible_model(self):
        opts = {"ai_provider": "openai_compatible",
                "openai_compatible_model": "llama3.2", "chat_model": "qwen3"}
        out = wine_app.chat_opts(opts)
        assert out["openai_compatible_model"] == "qwen3"
        assert opts["openai_compatible_model"] == "llama3.2"


class TestExplicitProviderNone:
    def test_explicit_none_in_options_not_overridden(self, tmp_path, monkeypatch):
        """An explicit ai_provider "none" wins over the Anthropic auto-detect."""
        opts_file = tmp_path / "options.json"
        opts_file.write_text('{"ai_provider": "none", "anthropic_api_key": "sk-test-123"}')
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", str(opts_file))
        assert wine_app.load_options()["ai_provider"] == "none"


# ── cleanup_orphan_uploads() ──────────────────────────────────────────────────

class TestCleanupOrphanUploads:
    def test_removes_old_orphans_keeps_referenced_and_fresh(self):
        """Old unreferenced uploads are swept; referenced and fresh ones stay."""
        import os
        import pathlib
        import sqlite3
        import time as time_mod

        wine_app.init_db()
        upload_dir = pathlib.Path(wine_app.UPLOAD_DIR)
        db_path = wine_app.DB_PATH

        old = time_mod.time() - 48 * 3600
        for name in ("orphan-old.jpg", "wine-ref.jpg", "chat-ref.jpg", "orphan-fresh.jpg"):
            (upload_dir / name).write_bytes(b"x")
        for name in ("orphan-old.jpg", "wine-ref.jpg", "chat-ref.jpg"):
            os.utime(upload_dir / name, (old, old))

        conn = sqlite3.connect(db_path)
        conn.execute("INSERT INTO wines (name, image) VALUES ('W', 'wine-ref.jpg')")
        conn.execute("INSERT INTO chat_sessions (title, created, updated) VALUES ('s', 'c', 'u')")
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content, timestamp, image_path) "
            "VALUES (1, 'user', 'hi', 't', 'chat-ref.jpg')"
        )
        conn.commit()
        conn.close()

        wine_app.cleanup_orphan_uploads()

        assert not (upload_dir / "orphan-old.jpg").exists()
        assert (upload_dir / "wine-ref.jpg").exists()
        assert (upload_dir / "chat-ref.jpg").exists()
        assert (upload_dir / "orphan-fresh.jpg").exists()


class TestAddonConfigSchema:
    @staticmethod
    def _config_block(name):
        path = os.path.join(APP_DIR, "..", "config.yaml")
        keys, inside = set(), False
        with open(path) as f:
            for line in f:
                if line.startswith(f"{name}:"):
                    inside = True
                elif inside and not line.startswith("  "):
                    inside = False
                elif inside:
                    keys.add(line.split(":", 1)[0].strip())
        return keys

    def test_every_option_default_is_declared(self, monkeypatch):
        monkeypatch.setattr(wine_app, "OPTIONS_PATH", "/nonexistent/options.json")
        monkeypatch.setattr(wine_app, "DB_PATH", "/nonexistent/wine.db")
        defaults = set(wine_app.load_options())
        assert defaults <= self._config_block("options")
        assert defaults <= self._config_block("schema")

    def test_every_schema_key_is_translated_in_every_language(self):
        import glob
        import re
        schema = self._config_block("schema")
        files = glob.glob(os.path.join(APP_DIR, "..", "translations", "*.yaml"))
        assert len(files) == 7
        for path in files:
            with open(path) as f:
                translated = set(re.findall(r"^  ([a-z_]+):$", f.read(), re.MULTILINE))
            assert translated == schema, path

    def test_api_key_options_are_masked(self):
        path = os.path.join(APP_DIR, "..", "config.yaml")
        with open(path) as f:
            schema = f.read().split("\nschema:\n", 1)[1]
        key_lines = [l.strip() for l in schema.splitlines() if "_api_key:" in l]
        assert len(key_lines) == 6
        assert all(l.endswith(": password?") for l in key_lines), key_lines


# ── _call_ai() provider dispatch ──────────────────────────────────────────────

class TestCallAiDispatch:
    """The consolidated AI layer must route each provider to the right SDK call."""

    @staticmethod
    def _openai_mock():
        from unittest.mock import MagicMock
        client = MagicMock()
        client.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content="reply"))
        ]
        return client

    def test_openrouter_uses_base_url_and_completion_tokens(self):
        from unittest.mock import patch
        client = self._openai_mock()
        with patch("openai.OpenAI", return_value=client) as MockOpenAI:
            out = wine_app._call_ai(
                "openrouter", [{"role": "user", "content": "hi"}], "sys",
                {"openrouter_api_key": "k"},
            )
        assert out == "reply"
        assert MockOpenAI.call_args.kwargs["base_url"] == "https://openrouter.ai/api/v1"
        kwargs = client.chat.completions.create.call_args.kwargs
        assert kwargs["max_completion_tokens"] == wine_app._AI_MAX_OUTPUT_TOKENS
        assert kwargs["model"] == "anthropic/claude-opus-4.8"
        assert kwargs["messages"][0] == {"role": "system", "content": "sys"}

    def test_minimax_uses_max_tokens(self):
        from unittest.mock import patch
        client = self._openai_mock()
        with patch("openai.OpenAI", return_value=client):
            wine_app._call_ai(
                "minimax", [{"role": "user", "content": "hi"}], None,
                {"minimax_api_key": "k"},
            )
        kwargs = client.chat.completions.create.call_args.kwargs
        assert kwargs["max_tokens"] == wine_app._AI_MAX_OUTPUT_TOKENS
        assert kwargs["messages"] == [{"role": "user", "content": "hi"}]

    def test_openai_compatible_base_url_from_opts_and_key_fallback(self):
        from unittest.mock import patch
        client = self._openai_mock()
        with patch("openai.OpenAI", return_value=client) as MockOpenAI:
            wine_app._call_ai(
                "openai_compatible", [{"role": "user", "content": "hi"}], None,
                {"openai_compatible_base_url": "http://localhost:11434/v1/",
                 "openai_compatible_model": "llama3.2"},
            )
        assert MockOpenAI.call_args.kwargs["base_url"] == "http://localhost:11434/v1"
        assert MockOpenAI.call_args.kwargs["api_key"] == "none"
        assert client.chat.completions.create.call_args.kwargs["model"] == "llama3.2"

    def test_single_shot_image_becomes_content_parts(self):
        from unittest.mock import patch
        client = self._openai_mock()
        with patch("openai.OpenAI", return_value=client):
            wine_app._call_ai_single("openai", "QUJD", "image/png", "analyze", {"openai_api_key": "k"})
        kwargs = client.chat.completions.create.call_args.kwargs
        assert kwargs["max_completion_tokens"] == wine_app._AI_MAX_OUTPUT_TOKENS
        content = kwargs["messages"][0]["content"]
        assert content[0]["image_url"]["url"] == "data:image/png;base64,QUJD"
        assert content[1] == {"type": "text", "text": "analyze"}

    def test_anthropic_system_prompt_and_image(self):
        from unittest.mock import MagicMock, patch
        client = MagicMock()
        client.messages.create.return_value.content = [MagicMock(type="text", text="reply")]
        with patch("anthropic.Anthropic", return_value=client):
            out = wine_app._call_ai(
                "anthropic", [{"role": "user", "content": "hi"}], "sys",
                {"anthropic_api_key": "k"}, image_b64="QUJD", media_type="image/png",
            )
        assert out == "reply"
        kwargs = client.messages.create.call_args.kwargs
        assert kwargs["system"] == "sys"
        assert kwargs["max_tokens"] == wine_app._AI_MAX_OUTPUT_TOKENS
        content = kwargs["messages"][0]["content"]
        assert content[0]["source"]["data"] == "QUJD"

    def test_anthropic_single_shot_has_no_system(self):
        from unittest.mock import MagicMock, patch
        client = MagicMock()
        client.messages.create.return_value.content = [MagicMock(type="text", text="reply")]
        with patch("anthropic.Anthropic", return_value=client):
            wine_app._call_ai_single("anthropic", None, "image/jpeg", "analyze", {"anthropic_api_key": "k"})
        kwargs = client.messages.create.call_args.kwargs
        assert "system" not in kwargs
        assert kwargs["max_tokens"] == wine_app._AI_MAX_OUTPUT_TOKENS

    def test_anthropic_skips_thinking_blocks(self):
        """Models that think by default return a thinking block before the text."""
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        client = MagicMock()
        client.messages.create.return_value.content = [
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text='{"name": "Barolo"}'),
        ]
        with patch("anthropic.Anthropic", return_value=client):
            out = wine_app._call_ai_single("anthropic", None, "image/jpeg", "analyze", {"anthropic_api_key": "k"})
        assert out == '{"name": "Barolo"}'

    def test_ollama_payload_and_image(self):
        from unittest.mock import MagicMock, patch
        resp = MagicMock()
        resp.json.return_value = {"message": {"content": "reply"}}
        with patch("requests.post", return_value=resp) as mock_post:
            out = wine_app._call_ai(
                "ollama", [{"role": "user", "content": "hi"}], "sys",
                {"ollama_host": "http://box:11434/", "ollama_model": "llava"},
                image_b64="QUJD",
            )
        assert out == "reply"
        args, kwargs = mock_post.call_args
        assert args[0] == "http://box:11434/api/chat"
        payload = kwargs["json"]
        assert payload["model"] == "llava"
        assert payload["messages"][0] == {"role": "system", "content": "sys"}
        assert payload["messages"][1]["images"] == ["QUJD"]

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError):
            wine_app._call_ai("nope", [{"role": "user", "content": "hi"}], None, {})
