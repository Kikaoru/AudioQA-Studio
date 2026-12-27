"""修复前后试听对比页。"""
from __future__ import annotations

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from audioqa.report import write_html


def write_compare_page(report: dict, output_dir: Path) -> Path:
    page = output_dir / "compare.html"
    write_html(report, page)
    return page


def serve_directory(directory: Path, host: str = "127.0.0.1", port: int = 8765) -> None:
    directory = directory.resolve()

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"试听对比：http://{host}:{port}/compare.html")
    print(f"检测报告：http://{host}:{port}/report.html")
    server.serve_forever()
