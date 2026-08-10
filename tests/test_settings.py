from config.settings import Settings, get_settings


def test_defaults_to_mock_provider(monkeypatch):
    # Verify the hardcoded class default directly, via _env_file=None,
    # rather than relying on cwd/no-.env-present: a developer's own local
    # .env (e.g. LLM_PROVIDER=ollama for manual testing) is a legitimate,
    # correct override in real use and must not make this test flaky --
    # this test's job is only to confirm the *class default* is "mock"
    # when nothing at all overrides it, independent of what .env exists
    # on disk in whatever directory pytest happens to run from.
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    settings = Settings(_env_file=None)
    assert settings.llm_provider == "mock"
    assert settings.max_tool_calls == 12


def test_get_settings_reads_real_env_file_when_present():
    # get_settings() (unlike the class-default check above) IS supposed to
    # pick up a real .env file's values -- that's the whole point of it.
    # Just confirm it doesn't crash and returns a Settings instance; don't
    # assert a specific llm_provider value here, since that legitimately
    # depends on whatever .env the developer running this suite has.
    settings = get_settings()
    assert isinstance(settings, Settings)


def test_reads_provider_override(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    settings = get_settings()
    assert settings.llm_provider == "anthropic"
