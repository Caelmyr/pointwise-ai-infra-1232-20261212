"""Command line entry point for rowledger."""
import argparse
import json

from .demo import benchmark, failure_probes, fuzz, sample
from .http_api import serve
from .workbench import Workbench


def emit(value):
    print(json.dumps(value, ensure_ascii=False, sort_keys=True))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="rowledger")
    parser.add_argument("--db", default=":memory:")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo")
    demo.add_argument("--policy", choices=["flight_first", "whole_wait", "both"],
                      default="flight_first")
    probe = commands.add_parser("probe")
    probe.add_argument("--round", default="ROUND-88-PROBE")
    bench = commands.add_parser("bench")
    bench.add_argument("--segments", type=int, default=2000)
    bench.add_argument("--runs", type=int, default=5)
    replay = commands.add_parser("fuzz")
    replay.add_argument("--segments", type=int, default=80)
    replay.add_argument("--turns", type=int, default=20)
    replay.add_argument("--seed", type=int, default=17)
    server = commands.add_parser("serve")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=24603)
    args = parser.parse_args(argv)
    if args.command == "demo":
        with Workbench(args.db) as workbench:
            if args.policy == "both":
                # The two strategies freeze different rounds, so the file DB
                # keeps both side by side; the in-memory DB simply runs both.
                emit({
                    "flight_first": sample(workbench, "flight_first"),
                    "whole_wait": sample(workbench, "whole_wait"),
                })
            else:
                emit(sample(workbench, args.policy))
    elif args.command == "probe":
        with Workbench(args.db) as workbench:
            emit(failure_probes(workbench, args.round))
    elif args.command == "bench":
        emit(benchmark(args.segments, args.runs))
    elif args.command == "fuzz":
        emit(fuzz(args.segments, args.turns, args.seed))
    elif args.command == "serve":
        with Workbench(args.db) as workbench:
            serve(workbench, args.host, args.port)


if __name__ == "__main__":
    main()
