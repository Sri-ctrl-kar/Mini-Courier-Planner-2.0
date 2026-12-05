import pytest
from streamlit.testing.v1 import AppTest

PAGES = ["Overview Dashboard", "Parcel Management", "Smart Dispatch", "Route Planner & 2-Opt",
         "Capacity Analytics", "Delivery Manifest", "Algorithm Analytics"]


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("MCP_WORKSPACE", str(tmp_path / "workspace.json"))
    return AppTest.from_file("../app.py", default_timeout=120).run()


def test_all_pages_render(app):
    for page in PAGES:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, (page, [e.value for e in app.exception])
        assert not app.error, (page, [e.value for e in app.error])


def test_two_opt_toggle_and_capacity(app):
    app.sidebar.toggle[0].set_value(False).run()
    assert not app.exception
    app.sidebar.slider[0].set_value(60).run()
    assert not app.exception
    assert app.session_state.ws.capacity == 60


def test_pytest_section_waits_for_button(app):
    app.sidebar.radio[0].set_value("Algorithm Analytics").run()
    assert not app.exception
    labels = [b.label for b in app.button]
    assert "Run Pytest Tests" in labels
    assert "pytest_result" not in app.session_state  # not executed on page load
    text = " ".join(m.value for m in app.markdown)
    assert "Automated Pytest Results" in text and "Application Validation Checks" in text
    suites = [df.value for df in app.dataframe if "Validation" in df.value.columns]
    assert suites and "Checks" in suites[0].columns and "Tests" not in suites[0].columns
