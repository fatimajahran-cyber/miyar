from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_renders_sign_in_without_runtime_errors():
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py")).run()
    assert not app.exception
    assert app.title[0].value == "Miyar | معيار"
