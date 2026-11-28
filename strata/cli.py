import argparse
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from . import __version__, engine
from .demo import CASES, QUESTIONS, demo_repo
from .report import markdown, present, report, verify
from .repository import Repository
from .server import serve
from .store import Store


def evaluation():
    passed = 0
    with tempfile.TemporaryDirectory() as tmp:
        repo, store = Repository(demo_repo(tmp)), Store(tmp)
        for question, expected in CASES:
            s = engine.advance(store, engine.start(store, repo, question), 132)
            r = report(s)
            got = [(c["after"], c["old"], c["new"]) for c in r["changes"]]
            ok = (s["status"] == "complete" and r["read"] == 9 and not r["unknown"]
                  and got == expected and not verify(s)["mismatches"])
            if not expected:
                ok = ok and all(i["kind"] == "missing_key" for i in s["observations"].values())
            passed += int(ok)
            print(f"{'PASS' if ok else 'FAIL'}  {question}\n      {r['summary']}")
    print(f"\n{passed}/{len(CASES)} 个案例通过")
    return int(passed != len(CASES))


def main(argv=None):
    p = argparse.ArgumentParser(description="Strata 层迹 · 本地 Git 版本考古 Agent")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--state", type=Path, default=Path(__file__).resolve().parents[1] / ".strata",
                   help="本地状态目录（默认项目下的 .strata）")
    subs = p.add_subparsers(dest="cmd", required=True)
    studio = subs.add_parser("studio", help="启动多智能体工作室")
    studio.add_argument("--repo",default=str(Path(__file__).resolve().parents[1]))
    studio.add_argument("--key-file",type=Path,default=Path(__file__).resolve().parents[1]/"key.property")
    studio.add_argument("--port",type=int,default=8765)
    studio.add_argument("--open",action="store_true")
    for name in ("demo", "serve"):
        sub = subs.add_parser(name, help="启动演示工作台" if name == "demo" else "为自己的仓库启动工作台")
        if name == "serve":
            sub.add_argument("--repo", required=True)
        sub.add_argument("--port", type=int, default=8765, help="0 表示自动分配端口")
        sub.add_argument("--open", action="store_true", help="打开默认浏览器")
        sub.add_argument("--model", help="可选的本机 Ollama 模型名称")
    sub = subs.add_parser("ask", help="开始一次调查")
    sub.add_argument("question")
    source = sub.add_mutually_exclusive_group(required=True)
    source.add_argument("--repo")
    source.add_argument("--demo", action="store_true")
    sub.add_argument("--target", help="path#/pointer 或 path::text")
    sub.add_argument("--window", type=int, default=64)
    sub.add_argument("--model")
    for name in ("resume", "report", "verify"):
        sub = subs.add_parser(name)
        sub.add_argument("id", help="会话 ID")
        if name == "resume":
            sub.add_argument("--target", help="确认处于等待状态的调查目标")
        if name == "report":
            sub.add_argument("--format", choices=("md", "json"), default="md")
    for name in ("ask", "resume"):
        subs.choices[name].add_argument("--budget", type=int, choices=range(133), metavar="0..132", default=132)
        subs.choices[name].add_argument("--json", action="store_true")
    subs.add_parser("eval", help="运行带独立真值的合成案例")
    args = p.parse_args(argv)
    if args.cmd == "eval":
        return evaluation()
    store = Store(args.state)
    if args.cmd == "studio":
        from .studio.workspaces import Workspaces
        repo=Repository(args.repo)
        workspaces=Workspaces(args.state,repo,args.key_file,deployment_root=Path(__file__).resolve().parents[1])
        try:
            serve(store,repo,port=args.port,model=None,demo=False,launch=args.open,workspaces=workspaces)
        finally:
            workspaces.close()
        return 0
    if args.cmd in ("demo", "serve"):
        demo = args.cmd == "demo"
        repo = Repository(demo_repo(args.state) if demo else args.repo)
        if demo and not store.recent(repo.path):
            engine.advance(store, engine.start(store, repo, QUESTIONS[0]), 132)
        serve(store, repo, port=args.port, launch=args.open, model=args.model, demo=demo)
        return 0
    if args.cmd == "ask":
        repo = Repository(demo_repo(args.state) if args.demo else args.repo)
        s = engine.start(store, repo, args.question, target=args.target, window=args.window, model=args.model)
    else:
        s = store.read(args.id)
    if args.cmd == "report":
        print(json.dumps(present(store, s), ensure_ascii=False, indent=2) if args.format == "json" else markdown(s))
        return 0
    if args.cmd == "verify":
        result = verify(s)
        print(json.dumps(result, ensure_ascii=False))
        return int(bool(result["mismatches"]) or not result["observations"])
    if args.cmd == "resume" and args.target:
        if s["status"] != "needs_target":
            raise ValueError("当前调查无需确认目标")
        s = engine.choose(store, s["id"], args.target, s["version"])
    s = engine.advance(store, s, args.budget)
    if args.json:
        print(json.dumps(present(store, s), ensure_ascii=False, indent=2))
    else:
        print(report(s)["summary"])
        if s["target"]:
            print("目标", s["target"]["spec"])
        for c in report(s)["changes"]:
            print(f"  {c['sha'][:9]}  {c['old']} → {c['new']}  {s['commits'][c['after']]['title']}")
        if s["status"] == "needs_target":
            if s["suggestion"]:
                print("模型建议", s["suggestion"])
            print("候选", *s["choices"], sep="\n  ")
            print("使用 resume 会话ID --target 完整目标 继续")
        print("会话", s["id"], "·", s["status"])
    return 0


def entry():
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print("Strata:", str(exc), file=sys.stderr)
        sys.exit(2)
