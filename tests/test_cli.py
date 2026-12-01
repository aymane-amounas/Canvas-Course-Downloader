from argparse import Namespace
from pathlib import Path

from canvas_downloader import cli


def test_main_handles_keyboard_interrupt(monkeypatch, capsys):
    config = Namespace(
        base_url="https://school.instructure.com",
        token="tok",
        output=Path("downloads"),
        timeout=5,
        retries=3,
        include_discussions=False,
        dry_run=False,
    )
    monkeypatch.setattr(cli.Config, "from_args", lambda _args: config)

    class InterruptingClient:
        host = "school.instructure.com"
        api = "https://school.instructure.com/api/v1"

        def __init__(self, *_args):
            pass

        def json(self, _url):
            raise KeyboardInterrupt

    monkeypatch.setattr(cli, "CanvasClient", InterruptingClient)

    assert cli.main(["--course", "123"]) == 130
    assert capsys.readouterr().err.strip() == "Interrupted."
