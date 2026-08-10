from config.settings import get_settings
import scripts.prepare_data as prepare_data


def test_prepare_data_creates_expected_outputs(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("CHROMA_DIR", str(tmp_path / "data" / "chroma"))
    monkeypatch.setenv(
        "AUDIENCE_PARQUET_PATH", str(tmp_path / "data" / "audience" / "aggregated.parquet")
    )
    get_settings.cache_clear()
    try:
        prepare_data.main()

        assert (tmp_path / "data" / "raw_events" / "events.parquet").exists()
        assert (tmp_path / "data" / "audience" / "aggregated.parquet").exists()
        assert (tmp_path / "data" / "chroma").exists()
    finally:
        get_settings.cache_clear()
