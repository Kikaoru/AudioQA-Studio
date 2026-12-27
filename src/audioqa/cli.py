"""命令行：扫描、修复、生成演示库、打开试听对比。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from audioqa import __version__
from audioqa.compare import serve_directory
from audioqa.demo import write_demo_library
from audioqa.scan import run_scan
from audioqa.spec import load_spec


def _progress(done: int, total: int, name: str) -> None:
    print(f"[{done}/{total}] {name}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="audioqa",
        description="游戏音频资产质量检测与修复",
    )
    parser.add_argument("--version", action="version", version=f"AudioQA {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="扫描音频库并生成检测报告")
    scan.add_argument("library", type=Path, help="音频库目录")
    scan.add_argument("--spec", type=Path, help="项目音频资产规格 JSON")
    scan.add_argument("--output", type=Path, default=Path("runs/scan"), help="报告输出目录")
    scan.add_argument("--workers", type=int, default=4, help="并行扫描线程数")

    repair = sub.add_parser("repair", help="扫描并修复，原始文件保持不变")
    repair.add_argument("library", type=Path, help="音频库目录")
    repair.add_argument("--spec", type=Path, help="项目音频资产规格 JSON")
    repair.add_argument("--output", type=Path, default=Path("runs/repair"), help="报告与修复输出目录")
    repair.add_argument("--workers", type=int, default=4)

    demo = sub.add_parser("demo", help="生成带典型问题的演示音频库")
    demo.add_argument("--output", type=Path, default=Path("data/demo_library"))

    serve = sub.add_parser("serve", help="在本地打开检测报告与试听对比")
    serve.add_argument("directory", type=Path, help="包含 report.html 的输出目录")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)

    spec_cmd = sub.add_parser("spec", help="打印默认或指定规格")
    spec_cmd.add_argument("--spec", type=Path)

    args = parser.parse_args(argv)

    if args.command == "scan":
        report = run_scan(
            args.library,
            args.output,
            spec_path=args.spec,
            repair=False,
            workers=args.workers,
        )
        print(f"扫描完成：{report['file_count']} 个文件，{report['finding_count']} 条问题")
        print(f"报告：{args.output / 'report.html'}")
        return 0

    if args.command == "repair":
        report = run_scan(
            args.library,
            args.output,
            spec_path=args.spec,
            repair=True,
            workers=args.workers,
        )
        written = sum(1 for item in report.get("repairs", []) if item.get("written"))
        print(f"修复完成：写出 {written} 个文件，原始文件未改动")
        print(f"报告：{args.output / 'report.html'}")
        print(f"试听对比：{args.output / 'compare.html'}")
        return 0

    if args.command == "demo":
        write_demo_library(args.output)
        print(f"演示库已写入 {args.output}")
        return 0

    if args.command == "serve":
        serve_directory(args.directory, host=args.host, port=args.port)
        return 0

    if args.command == "spec":
        print(json.dumps(load_spec(args.spec), ensure_ascii=False, indent=2))
        return 0

    return 1
