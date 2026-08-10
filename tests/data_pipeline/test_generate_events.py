from data_pipeline.generate_events import generate_synthetic_events


def test_generates_requested_row_count():
    df = generate_synthetic_events(n_events=500, seed=1)
    assert len(df) == 500
    assert set(df.columns) == {
        "zone",
        "channel",
        "audience_segment",
        "dwell_seconds",
        "impression_count",
        "event_date",
    }


def test_deterministic_given_seed():
    df_a = generate_synthetic_events(n_events=50, seed=9)
    df_b = generate_synthetic_events(n_events=50, seed=9)
    assert df_a.equals(df_b)


def test_values_in_sane_ranges():
    df = generate_synthetic_events(n_events=200, seed=1)
    assert (df["dwell_seconds"] > 0).all()
    assert (df["impression_count"] > 0).all()
    assert set(df["channel"].unique()) <= {"Roadside", "Rail", "Mall", "Airport"}
