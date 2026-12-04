import pandas as pd
import pytest

from infrastructure.reporting.exporter import ReportExporter


def test_dashboard_embeds_chart_images(tmp_path):
    chart = tmp_path / "chart.png"
    chart.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\x0b\n\x0e\x1f\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    exporter = ReportExporter(tmp_path)
    dashboard = exporter.dashboard(
        title="Report",
        overview={"baskets": 1},
        tables={"Summary": pd.DataFrame([{"item": "milk", "units": 2}])},
        charts=[chart],
    )

    html = dashboard.read_text(encoding="utf-8")
    assert "data:image/png;base64," in html
    assert "src='chart.png'" not in html


@pytest.mark.parametrize(
    "name",
    [
        "../escape",
        "nested/path",
        "nested\\path",
        "",
        "   ",
        "/absolute",
    ],
)
def test_exporter_rejects_unsafe_output_names(tmp_path, name):
    exporter = ReportExporter(tmp_path)
    df = pd.DataFrame([{"item": "milk", "units": 2}])

    with pytest.raises(ValueError):
        exporter.csv(df, name=name)


def test_dashboard_uses_guessed_mime_for_non_png_chart(tmp_path):
    chart = tmp_path / "chart.jpg"
    chart.write_bytes(b"not-a-real-jpeg")

    exporter = ReportExporter(tmp_path)
    dashboard = exporter.dashboard(
        title="Report",
        overview={"baskets": 1},
        tables={"Summary": pd.DataFrame([{"item": "milk", "units": 2}])},
        charts=[chart],
    )

    html = dashboard.read_text(encoding="utf-8")
    assert "data:image/jpeg;base64," in html


def test_dashboard_raises_for_missing_chart_file(tmp_path):
    missing_chart = tmp_path / "missing.png"

    exporter = ReportExporter(tmp_path)
    with pytest.raises(FileNotFoundError):
        exporter.dashboard(
            title="Report",
            overview={"baskets": 1},
            tables={"Summary": pd.DataFrame([{"item": "milk", "units": 2}])},
            charts=[missing_chart],
        )
