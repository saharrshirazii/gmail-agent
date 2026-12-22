import pytest

from config.settings import PROJECT_ROOT, READONLY_SCOPE, ConfigError, load_settings


def test_defaults_match_the_spec():
    settings = load_settings({})
    assert settings.scopes == (READONLY_SCOPE,)
    assert settings.search_default_limit == 10
    assert settings.search_max_limit == 50
    assert settings.body_max_chars == 20_000
    assert settings.thread_max_messages == 25
    assert settings.token_file == PROJECT_ROOT / "secrets" / "token.json"
    assert settings.actions_log == PROJECT_ROOT / "actions.log"


def test_values_can_be_changed_and_blank_means_default():
    settings = load_settings({"SEARCH_DEFAULT_LIMIT": "5", "SEARCH_MAX_LIMIT": ""})
    assert settings.search_default_limit == 5
    assert settings.search_max_limit == 50


@pytest.mark.parametrize("value", ["ten", "0", "-1"])
def test_bad_number_names_the_setting(value):
    with pytest.raises(ConfigError, match="BODY_MAX_CHARS"):
        load_settings({"BODY_MAX_CHARS": value})


def test_env_example_matches_the_defaults():
    from dotenv import dotenv_values

    assert load_settings(dotenv_values(PROJECT_ROOT / ".env.example")) == load_settings({})
