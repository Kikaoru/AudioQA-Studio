"""命令行：扫描、修复、生成演示库、打开试听对比。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from audioqa import __version__
from audioqa.compare import serve_directory
from audioqa.demo import write_demo_library
from audioqa.integrations.base import registry
from audioqa.jobs import run_job
from audioqa.loop.analyzer import analyze_loop
from audioqa.profiles.manager import export_profile, import_profile, list_presets, load_preset, load_profile_or_spec
from audioqa.report import count_at_or_above, write_csv, write_json
from audioqa.scan import run_scan
from audioqa.spec import load_spec


def _progress(done: int, total: int, name: str) -> None:
    print(f"[{done}/{total}] {name}", flush=True)


def _resolve_library(path: Path, engine: str | None) -> tuple[Path, list[Path] | None]:
    path = Path(path)
    if not engine:
        return path, None
    integration = registry.get(engine)
    files = integration.discover_assets(path)
    return path, files


def _spec_from_args(args) -> tuple[dict | None, dict | None, Path | None]:
    profile_name = getattr(args, "profile", None)
    spec_path = getattr(args, "spec", None)
    if profile_name:
        profile, spec = load_profile_or_spec(preset=profile_name)
        return spec, profile, None
    if spec_path:
        profile, spec = load_profile_or_spec(spec_path)
        return spec, profile, spec_path
    return None, None, None


def _exit_for_fail_on(report: dict, fail_on: str | None) -> int:
    if not fail_on:
        return 0
    count = count_at_or_above(report, fail_on)
    if count:
        print(f"fail-on {fail_on}: {count} finding(s)", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="audioqa",
        description="Game audio asset quality analysis and non-destructive repair",
    )
    parser.add_argument("--version", action="version", version=f"AudioQA {__version__}")
    parser.add_argument("--backend", choices=["auto", "native", "python"], default=None, help="DSP backend")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Scan an audio library and write reports")
    scan.add_argument("library", type=Path, help="Audio library directory or file")
    scan.add_argument("--spec", type=Path, help="Project specification or profile JSON")
    scan.add_argument("--profile", help="Preset profile: general, unity, unreal, fmod, wwise, mobile, pc, custom")
    scan.add_argument("--output", type=Path, default=Path("runs/scan"), help="Report output directory")
    scan.add_argument("--workers", type=int, default=4, help="Scan worker threads")
    scan.add_argument("--fail-on", choices=["info", "warning", "error"], help="Exit 1 if findings reach this severity")
    scan.add_argument("--report", type=Path, help="Write JSON report to this path")
    scan.add_argument("--csv", type=Path, help="Write CSV report to this path")
    scan.add_argument("--engine", choices=["unity", "unreal", "wwise", "fmod"], help="Discover audio through an engine adapter")

    validate = sub.add_parser("validate", help="Scan and write a validation report")
    validate.add_argument("library", type=Path)
    validate.add_argument("--spec", type=Path)
    validate.add_argument("--profile", help="Preset profile name")
    validate.add_argument("--output", type=Path, default=Path("runs/validate"))
    validate.add_argument("--report", type=Path, default=Path("report.json"))
    validate.add_argument("--csv", type=Path)
    validate.add_argument("--workers", type=int, default=4)
    validate.add_argument("--fail-on", choices=["info", "warning", "error"], default="error")
    validate.add_argument("--engine", choices=["unity", "unreal", "wwise", "fmod"])

    repair = sub.add_parser("repair", help="Scan and write repaired copies; originals stay unchanged")
    repair.add_argument("library", type=Path, help="Audio library directory")
    repair.add_argument("--spec", type=Path, help="Project specification JSON")
    repair.add_argument("--profile", help="Preset profile name")
    repair.add_argument("--output", type=Path, default=Path("runs/repair"), help="Report and repair output directory")
    repair.add_argument("--workers", type=int, default=4)
    repair.add_argument("--fail-on", choices=["info", "warning", "error"])

    demo = sub.add_parser("demo", help="Generate a demo library with typical defects")
    demo.add_argument("--output", type=Path, default=Path("data/demo_library"))

    serve = sub.add_parser("serve", help="Serve the HTML report locally")
    serve.add_argument("directory", type=Path, help="Directory containing report.html")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)

    spec_cmd = sub.add_parser("spec", help="Print the default or selected specification")
    spec_cmd.add_argument("--spec", type=Path)
    spec_cmd.add_argument("--profile", help="Print the scan specification for a preset profile")

    profile_cmd = sub.add_parser("profile", help="List, import, or export audio profiles")
    profile_cmd.add_argument("--list", action="store_true")
    profile_cmd.add_argument("--show", help="Preset id to print")
    profile_cmd.add_argument("--import", dest="import_path", type=Path)
    profile_cmd.add_argument("--export", type=Path)
    profile_cmd.add_argument("--preset", default="custom")

    loop_cmd = sub.add_parser("loop", help="Analyze loop boundaries for one file")
    loop_cmd.add_argument("file", type=Path)
    loop_cmd.add_argument("--start", type=float)
    loop_cmd.add_argument("--end", type=float)

    engine_cmd = sub.add_parser("engine", help="Discover audio in an engine project")
    engine_cmd.add_argument("engine", choices=["unity", "unreal", "wwise", "fmod"])
    engine_cmd.add_argument("project", type=Path)

    backend_cmd = sub.add_parser("backend", help="Show or select the DSP backend")
    backend_cmd.add_argument("--set", dest="backend_name", choices=["auto", "native", "python"])

    tools_cmd = sub.add_parser("tools", help="List structured Agent/MCP tool definitions")
    tools_cmd.add_argument("--name", help="Show one tool")

    bench_cmd = sub.add_parser("benchmark", help="Run measured Python vs native DSP benchmarks")
    bench_cmd.add_argument("--output", type=Path, default=Path("BENCHMARKS.md"))
    bench_cmd.add_argument("--files", type=int, default=100, help="Batch file count; larger counts run only if they fit")

    devices_cmd = sub.add_parser("devices", help="List real audio devices")
    devices_cmd.add_argument("--probe", action="store_true", help="Try opening the default device")

    monitor_cmd = sub.add_parser("monitor", help="Run a synthetic or device monitor for a few seconds")
    monitor_cmd.add_argument("--seconds", type=float, default=1.0)
    monitor_cmd.add_argument("--synthetic", action="store_true", default=True)
    monitor_cmd.add_argument("--hardware", action="store_true", help="Open a real device instead of the synthetic stream")
    monitor_cmd.add_argument("--rate", type=int, default=48000)
    monitor_cmd.add_argument("--buffer", type=int, default=256)

    rt_bench = sub.add_parser("benchmark-rt", help="Measure synthetic real-time callback timings")
    rt_bench.add_argument("--output", type=Path, default=Path("BENCHMARKS.md"))
    rt_bench.add_argument("--seconds", type=float, default=1.0)

    llm_cmd = sub.add_parser("llm-test", help="Test the configured LLM backend")
    agent_cmd = sub.add_parser("agent", help="Run a deterministic agent plan")
    agent_cmd.add_argument("task")
    agent_cmd.add_argument("--path", type=Path)
    agent_cmd.add_argument("--output", type=Path, default=Path("runs/agent"))
    agent_cmd.add_argument("--approve", action="store_true")
    agent_bench = sub.add_parser("benchmark-agent", help="Run the agent benchmark with real tool calls")
    agent_bench.add_argument("--output", type=Path, default=Path("runs/agent_benchmark.json"))

    args = parser.parse_args(argv)

    from audioqa.dsp.backend import backend_status, select_backend

    if getattr(args, "backend", None):
        select_backend(args.backend, announce=True)
    else:
        select_backend(announce=False)

    if args.command == "scan":
        spec, _profile, spec_path = _spec_from_args(args)
        library, files = _resolve_library(args.library, args.engine)
        outcome = run_job(
            library,
            args.output,
            spec=spec,
            spec_path=spec_path if spec is None else None,
            repair=False,
            workers=args.workers,
            files=files,
        )
        report = outcome.report
        if args.report:
            write_json(report, args.report)
        if args.csv:
            write_csv(report, args.csv)
        print(f"Scan complete: {report['file_count']} files, {report['finding_count']} findings")
        print(f"Report: {args.output / 'report.html'}")
        return _exit_for_fail_on(report, args.fail_on)

    if args.command == "validate":
        spec, _profile, spec_path = _spec_from_args(args)
        library, files = _resolve_library(args.library, args.engine)
        outcome = run_job(
            library,
            args.output,
            spec=spec,
            spec_path=spec_path if spec is None else None,
            repair=False,
            workers=args.workers,
            files=files,
        )
        report = outcome.report
        write_json(report, args.report)
        csv_path = args.csv or args.report.with_suffix(".csv")
        write_csv(report, csv_path)
        print(f"Validate complete: {report['file_count']} files, {report['finding_count']} findings")
        print(f"JSON: {args.report}")
        print(f"CSV: {csv_path}")
        return _exit_for_fail_on(report, args.fail_on)

    if args.command == "repair":
        spec, _profile, spec_path = _spec_from_args(args)
        report = run_scan(
            args.library,
            args.output,
            spec_path=spec_path if spec is None else None,
            spec=spec,
            repair=True,
            workers=args.workers,
        )
        written = sum(1 for item in report.get("repairs", []) if item.get("written"))
        print(f"Repair complete: wrote {written} files; originals unchanged")
        print(f"Report: {args.output / 'report.html'}")
        print(f"Compare: {args.output / 'compare.html'}")
        return _exit_for_fail_on(report, args.fail_on)

    if args.command == "demo":
        write_demo_library(args.output)
        print(f"Demo library written to {args.output}")
        return 0

    if args.command == "serve":
        serve_directory(args.directory, host=args.host, port=args.port)
        return 0

    if args.command == "spec":
        if args.profile:
            _profile, spec = load_profile_or_spec(preset=args.profile)
            print(json.dumps(spec, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(load_spec(args.spec), ensure_ascii=False, indent=2))
        return 0

    if args.command == "profile":
        if args.list:
            print(json.dumps(list_presets(), ensure_ascii=False, indent=2))
            return 0
        if args.import_path:
            profile = import_profile(args.import_path)
            print(json.dumps(profile, ensure_ascii=False, indent=2))
            return 0
        profile = load_preset(args.show or args.preset)
        if args.export:
            export_profile(profile, args.export)
            print(f"Wrote {args.export}")
            return 0
        print(json.dumps(profile, ensure_ascii=False, indent=2))
        return 0

    if args.command == "loop":
        result = analyze_loop(args.file, start_s=args.start, end_s=args.end)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "engine":
        integration = registry.get(args.engine)
        files = integration.discover_assets(args.project)
        payload = []
        for path in files:
            payload.append(integration.read_import_settings(path))
        print(json.dumps({"engine": args.engine, "count": len(payload), "assets": payload}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "backend":
        if args.backend_name:
            select_backend(args.backend_name, announce=True)
        print(json.dumps(backend_status(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "tools":
        from audioqa.agent.registry import get_tool, list_tools

        if args.name:
            print(json.dumps(get_tool(args.name), ensure_ascii=False, indent=2))
        else:
            print(json.dumps(list_tools(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "benchmark":
        from audioqa.benchmarks import run_benchmarks

        report = run_benchmarks(file_count=args.files)
        args.output.write_text(report, encoding="utf-8")
        print(f"Wrote {args.output}")
        return 0

    if args.command == "devices":
        from audioqa.realtime.engine import list_audio_devices, probe_audio_device

        payload = list_audio_devices()
        if args.probe:
            payload["probe"] = probe_audio_device()
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.command == "monitor":
        from audioqa.realtime.engine import MonitorSession

        session = MonitorSession()
        error = session.start(
            synthetic=not args.hardware,
            sample_rate=args.rate,
            channels=1,
            buffer_frames=args.buffer,
        )
        if error:
            print(error, file=sys.stderr)
            return 1
        time_mod = __import__("time")
        time_mod.sleep(max(0.1, args.seconds))
        print(json.dumps(session.status(), ensure_ascii=False, indent=2))
        session.stop()
        return 0

    if args.command == "benchmark-rt":
        from audioqa.realtime_benchmarks import run_realtime_benchmarks

        report = run_realtime_benchmarks(seconds=args.seconds)
        existing = args.output.read_text(encoding="utf-8") if args.output.exists() else ""
        args.output.write_text(existing.rstrip() + "\n\n" + report, encoding="utf-8")
        print(f"Wrote {args.output}")
        return 0

    if args.command == "llm-test":
        from audioqa.llm.client import test_connection
        from audioqa.llm.store import public_settings

        payload = {"settings": public_settings(), "connection": test_connection()}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if payload["connection"]["ok"] else 1

    if args.command == "agent":
        from audioqa.agent.loop import AgentLoop

        loop = AgentLoop()
        snap = loop.start(args.task, str(args.path) if args.path else None, str(args.output), approve=args.approve)
        print(json.dumps(snap, ensure_ascii=False, indent=2, default=str))
        return 0 if snap["status"] in {"completed", "awaiting_approval"} else 1

    if args.command == "benchmark-agent":
        from audioqa.agent.benchmark import run_agent_benchmark

        report = run_agent_benchmark(args.output.parent / "agent_benchmark_files")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"success_rate": report["success_rate"], "model_ok": report["model"]["ok"], "output": str(args.output)}, indent=2))
        return 0

    return 1
