"""Command line: python -m tripc PROGRAM.trw [-p NAME=VALUE ...] [-o image.json] [-r report.md]"""

import argparse
import json
import pathlib
import sys

from .admission import analyze_admission, format_admission_report
from .compiler import TrwError, compile_file, required_delivery_ports
from .expr import evaluate
from .fault_warnings import SOUNDINESS_LIMITS, check_image_faults
from .response import analyze_queries, response_report
from .linked_budget import compose_linked_response, linked_budget_report
from .periodic_channel import analyze_compiled_channel, analyze_compiled_pipeline
from .throughput_graph import analyze_throughput


def main():
    ap = argparse.ArgumentParser(prog="tripc", description="Compile a TRIPWIRE .trw program.")
    ap.add_argument("program")
    ap.add_argument("-p", "--param", action="append", default=[], help="override a param: NAME=EXPR")
    ap.add_argument("-o", "--output", help="write the image as JSON")
    ap.add_argument("-r", "--report", help="write the report (Markdown); default: print it")
    ap.add_argument('--response-queries', help='JSON mapping of conditional single-token response contracts')
    ap.add_argument('--response-results', help='write full conditional response results as JSON')
    ap.add_argument('--linked-budget', help='JSON edge-gap/setup assumptions for conditional linked-response composition')
    schedule_group = ap.add_mutually_exclusive_group()
    schedule_group.add_argument('--channel-schedule', help='JSON arrival and service schedule for one producer')
    schedule_group.add_argument('--pipeline-schedule', help='JSON arrival and service schedule for a forwarding lane chain')
    ap.add_argument('--admission-schedule', help='JSON tripwire.admission.v1 workload schedule for one producer')
    ap.add_argument('--admission-results', help='write tripwire.admission.v1 JSON results')
    ap.add_argument('--throughput-graph', action='store_true', help='append TEG/HSDF asymptotic throughput ceiling report')
    ap.add_argument('--chip-version', default='v1.2', help='target silicon version for known-fault warnings (default: v1.2; pass v1.1.0 for v1.1.0 errata)')
    ap.add_argument('--no-warn-faults', action='store_true', help='suppress known chip-fault warnings')
    ap.add_argument('--no-warn-fault', action='append', default=[], metavar='ID', help='suppress one chip-fault warning ID (e.g. 160)')
    ap.add_argument('--error-on-fault', action='store_true', help='exit 2 if any enabled chip-fault warning is emitted')
    args = ap.parse_args()
    if args.response_results and not args.response_queries:
        ap.error('--response-results requires --response-queries')
    if args.linked_budget and not args.response_queries:
        ap.error('--linked-budget requires --response-queries')
    if args.admission_results and not args.admission_schedule:
        ap.error('--admission-results requires --admission-schedule')
    params = {}
    for p in args.param:
        name, _, expr = p.partition("=")
        params[name] = evaluate(expr, {})
    try:
        image, report = compile_file(
            args.program,
            params,
            warn_faults=not args.no_warn_faults,
            disabled_faults=args.no_warn_fault,
            chip_version=args.chip_version,
        )
    except TrwError as e:
        print(f"tripc: {e}", file=sys.stderr)
        return 1
    results = None
    channel = None
    admission = None
    throughput = None
    if args.channel_schedule or args.pipeline_schedule:
        try:
            schedule = json.loads(pathlib.Path(args.channel_schedule or args.pipeline_schedule).read_text())
            analyze = analyze_compiled_pipeline if args.pipeline_schedule else analyze_compiled_channel
            channel = analyze(image, schedule)
        except (OSError, ValueError) as e:
            print(f'tripc: channel schedule: {e}', file=sys.stderr)
            return 2
        heading = 'pipeline' if args.pipeline_schedule else 'channel'
        report += (
            f'\n## Declared {heading} schedule\n\n'
            'Conditional on initially empty channels, static bindings and the supplied '
            'periodic arrival and service opportunities. The compiler does not establish '
            'that the running program supplies those opportunities.\n\n'
            f'```json\n{json.dumps({"schedule": schedule, "result": channel}, indent=2)}\n```\n'
        )
    if args.response_queries:
        try:
            queries = json.loads(pathlib.Path(args.response_queries).read_text())
            results = analyze_queries(image, queries)
            if args.linked_budget:
                budget = json.loads(pathlib.Path(args.linked_budget).read_text())
                for result in results.values():
                    result['linked_budget'] = compose_linked_response(image, result, budget)
        except (OSError, ValueError) as e:
            print(f'tripc: response query: {e}', file=sys.stderr)
            return 2
        report += '\n' + response_report(results)
        if args.linked_budget:
            report += '\n' + linked_budget_report(results)
        if args.response_results:
            pathlib.Path(args.response_results).write_text(json.dumps(results, indent=2) + '\n')
    if args.admission_schedule:
        try:
            adm_schedule = json.loads(pathlib.Path(args.admission_schedule).read_text())
            req_ports = required_delivery_ports(pathlib.Path(args.program).read_text(), params, file=args.program)
            admission = analyze_admission(image, adm_schedule, required_ports=req_ports)
        except (OSError, ValueError, TrwError) as e:
            print(f'tripc: admission schedule: {e}', file=sys.stderr)
            return 2
        report += '\n' + format_admission_report(admission)
        if args.admission_results:
            pathlib.Path(args.admission_results).write_text(json.dumps(admission, indent=2) + '\n')
    if args.throughput_graph:
        throughput = analyze_throughput(image)
        report += (
            '\n## Asymptotic throughput graph (TEG/HSDF)\n\n'
            'Conditional asymptotic ceiling for blocking unconditional forwarding lanes only; '
            'NOT a phase-aligned zero-loss proof.\n\n'
            f'```json\n{json.dumps(throughput, indent=2)}\n```\n'
        )
    fault_warnings = []
    if not args.no_warn_faults:
        fault_warnings = check_image_faults(
            image, chip_version=args.chip_version, disabled=args.no_warn_fault
        )
        for fw in fault_warnings:
            print(f'tripc: warning: {fw.format()}', file=sys.stderr)
        if fault_warnings:
            print(f'tripc: note: {SOUNDINESS_LIMITS}', file=sys.stderr)
    if args.output:
        with open(args.output, "w") as f:
            json.dump(image, f, indent=1)
    if args.report:
        with open(args.report, "w") as f:
            f.write(report)
    else:
        print(report)
    if args.error_on_fault and fault_warnings:
        return 2
    if channel and channel['status'] != 'no_overrun':
        return 2
    if admission and admission['classification'] != 'conditional_pass':
        return 2
    if throughput and throughput['status'] == 'deadlock':
        return 2
    return 2 if results and any(r['status'] != 'bounded' or
                              r.get('linked_budget', {}).get('status', 'conditional_pass') != 'conditional_pass'
                              for r in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
