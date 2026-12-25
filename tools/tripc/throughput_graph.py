"""Asymptotic throughput ceiling analysis for unconditional blocking TEG/HSDF graphs.

Models single-slot registered fabric handshakes and unconditional single-slot
forwarding lanes as a Timed Event Graph (TEG / HSDF). Computes the exact
maximum cycle mean ``lambda_max`` (clocks/token) and asymptotic sustainable
throughput ceiling ``theta_max = 1 / lambda_max`` (tokens/clock) using exact
``fractions.Fraction`` arithmetic.

This is NOT a phase-aligned zero-loss proof (use ``periodic_channel`` for
exact phase-aligned overrun checking).
"""
from collections.abc import Mapping
from fractions import Fraction

from .channel_graph import forwarding_ports


ASSUMPTIONS = [
    'Unconditional single-slot forwarding lanes only; no conditionals, CALLs, or multiple slots.',
    'Blocking bindings only; tap bindings are excluded from backpressure and listed in ignored_tap_bindings.',
    'Asymptotic self-timed TEG/HSDF rate ceiling only; global fire_period phase gating can yield a lower actual rate.',
    'Does NOT prove phase-aligned zero-loss delivery for fixed periodic arrival/service schedules.',
    'All tokens arriving on blocking bindings are assumed accepted; filtered tags bypass downstream backpressure.',
    'External sources (HOST_IN, U*.rx) and sinks (HOST_OUT, U*.tx) are separate nodes to preserve pin turnaround.',
]


def _validate_positive_int(value, label):
    if type(value) is not int or value <= 0:
        raise ValueError(f'{label} must be a positive integer')


def _is_external_endpoint(name):
    return isinstance(name, str) and (
        name in ('HOST_IN', 'HOST_OUT') or name.endswith(('.rx', '.tx'))
    )


def _validate_args(fire_period, external_periods, max_iters):
    _validate_positive_int(fire_period, 'fire_period')
    _validate_positive_int(max_iters, 'max_iters')
    if external_periods is None:
        return {}
    if not isinstance(external_periods, Mapping):
        raise ValueError('external_periods must be a mapping from endpoint name to positive integer')
    validated = {}
    for name, period in external_periods.items():
        if not isinstance(name, str) or not name or not _is_external_endpoint(name):
            raise ValueError(f'external_periods key must be an external source/sink name, got {name!r}')
        _validate_positive_int(period, f'external_periods[{name!r}]')
        validated[name] = period
    return validated


def _format_fraction(value):
    return {'num': value.numerator, 'den': value.denominator}


def _unsupported(reason, ignored_tap_bindings=None):
    return {
        'status': 'unsupported',
        'model': 'teg_hsdf',
        'guarantee_kind': 'asymptotic_rate_ceiling',
        'phase_aligned_zero_loss_proven': False,
        'reason': reason,
        'lambda_max_clocks_per_token': None,
        'theta_max_tokens_per_clock': None,
        'critical_cycle': None,
        'ignored_tap_bindings': list(ignored_tap_bindings or ()),
        'assumptions': list(ASSUMPTIONS),
    }


def _split_lane_port(endpoint):
    lane, sep, port = endpoint.partition('.')
    if not sep or port not in ('I0', 'I1', 'O0', 'O1'):
        return None, None
    return lane, port


def _find_zero_token_cycle(nodes, edges):
    """Return an elementary directed cycle using only ``m == 0`` edges, or None."""
    adj = {node: [] for node in nodes}
    for edge in edges:
        if edge['m'] == 0:
            adj[edge['from']].append(edge)

    color = {node: 0 for node in nodes}  # 0=unvisited, 1=visiting, 2=done
    node_stack = []
    edge_stack = []
    pos = {}

    for start in nodes:
        if color[start] != 0:
            continue
        frames = [(start, 0)]
        color[start] = 1
        pos[start] = len(node_stack)
        node_stack.append(start)

        while frames:
            u, idx = frames[-1]
            outgoing = adj[u]
            if idx < len(outgoing):
                frames[-1] = (u, idx + 1)
                edge = outgoing[idx]
                v = edge['to']
                if color[v] == 1:
                    start_pos = pos[v]
                    return edge_stack[start_pos:] + [edge]
                if color[v] == 0:
                    color[v] = 1
                    pos[v] = len(node_stack)
                    node_stack.append(v)
                    edge_stack.append(edge)
                    frames.append((v, 0))
            else:
                frames.pop()
                color[u] = 2
                node_stack.pop()
                del pos[u]
                if edge_stack:
                    edge_stack.pop()
    return None


def _find_positive_cycle(nodes, edges, lam):
    """Find a directed cycle with sum(w) - lam * sum(m) > 0 via Bellman-Ford.

    Negates edge lengths to ``lam * m - w`` and runs standard negative-cycle
    detection with exact ``Fraction`` arithmetic.
    """
    n = len(nodes)
    dist = {node: Fraction(0) for node in nodes}
    parent_node = {}
    parent_edge = {}

    costs = [lam * edge['m'] - edge['w'] for edge in edges]

    updated_node = None
    for iteration in range(n):
        updated_node = None
        for edge, cost in zip(edges, costs):
            u, v = edge['from'], edge['to']
            cand = dist[u] + cost
            if cand < dist[v]:
                dist[v] = cand
                parent_node[v] = u
                parent_edge[v] = edge
                updated_node = v
        if updated_node is None:
            return None

    # Walk back n steps to guarantee entry into the negative cycle.
    cur = updated_node
    for _ in range(n):
        cur = parent_node[cur]

    cycle = []
    start = cur
    while True:
        edge = parent_edge[cur]
        cycle.append(edge)
        cur = parent_node[cur]
        if cur == start:
            break
    cycle.reverse()
    return cycle


def _maximum_cycle_mean(nodes, edges, max_iters):
    """Compute exact (lambda_max, critical_cycle) assuming no zero-token cycles."""
    lam = Fraction(0)
    critical_cycle = None

    # Seed from the worst single-edge self-loop so critical_cycle is always a cycle.
    for edge in edges:
        if edge['from'] == edge['to'] and edge['m'] > 0:
            ratio = Fraction(edge['w'], edge['m'])
            if ratio > lam:
                lam = ratio
                critical_cycle = [edge]

    for _ in range(max_iters):
        cycle = _find_positive_cycle(nodes, edges, lam)
        if cycle is None:
            return lam, critical_cycle
        total_w = sum(edge['w'] for edge in cycle)
        total_m = sum(edge['m'] for edge in cycle)
        if total_m <= 0:
            raise RuntimeError('Encountered non-positive marking cycle after zero-token check')
        next_lam = Fraction(total_w, total_m)
        if next_lam <= lam:
            return lam, critical_cycle
        lam = next_lam
        critical_cycle = cycle

    raise RuntimeError(f'Cycle-ratio iteration exceeded max_iters={max_iters}')


def analyze_throughput(image, *, fire_period=1, external_periods=None, max_iters=1024):
    """Analyze the asymptotic throughput ceiling of a compiled TRIPWIRE image.

    Returns a dict with:
      - status: 'asymptotic_bound' | 'deadlock' | 'unsupported'
      - model: 'teg_hsdf'
      - guarantee_kind: 'asymptotic_rate_ceiling'
      - phase_aligned_zero_loss_proven: False
      - lambda_max_clocks_per_token: {'num': int, 'den': int} or None
      - theta_max_tokens_per_clock: {'num': int, 'den': int} or None
      - critical_cycle: list of {'from', 'to', 'w', 'm', 'kind'} or None
      - ignored_tap_bindings: list of [port, producer, accept]
      - assumptions: list of str
    """
    ext_periods = _validate_args(fire_period, external_periods, max_iters)

    # Last-binding-wins on image['connect'].
    final = {}
    for port, producer, mode, accept in image['connect']:
        final[port] = (producer, mode, accept)

    blocking_bindings = []
    ignored_tap_bindings = []
    for port, (producer, mode, accept) in final.items():
        if mode == 'tap':
            ignored_tap_bindings.append([port, producer, accept])
        elif mode == 'blocking':
            blocking_bindings.append((port, producer, accept))
        else:
            return _unsupported(
                f'Unsupported binding mode {mode!r} on port {port}',
                ignored_tap_bindings,
            )

    if not blocking_bindings:
        return _unsupported('No blocking bindings found in image', ignored_tap_bindings)

    lanes_map = image.get('lanes', {})
    active_lanes = set()
    lane_inputs = {}
    lane_outputs = {}

    for port, producer, _accept in blocking_bindings:
        if not _is_external_endpoint(port):
            lane, port_name = _split_lane_port(port)
            if lane is None or port_name not in ('I0', 'I1'):
                return _unsupported(f'Unsupported consumer port {port!r}', ignored_tap_bindings)
            active_lanes.add(lane)
            lane_inputs.setdefault(lane, set()).add(port_name)

        if not _is_external_endpoint(producer):
            lane, prod_name = _split_lane_port(producer)
            if lane is None or prod_name not in ('O0', 'O1'):
                return _unsupported(f'Unsupported producer port {producer!r}', ignored_tap_bindings)
            active_lanes.add(lane)
            lane_outputs.setdefault(lane, set()).add(prod_name)

    for lane in sorted(active_lanes):
        if lane not in lanes_map:
            return _unsupported(
                f'Lane {lane} has blocking bindings but is absent from image["lanes"]',
                ignored_tap_bindings,
            )
        ports = forwarding_ports(lanes_map[lane]['slots'])
        if ports is None:
            return _unsupported(
                f'Lane {lane} does not have a single unconditional forwarding slot',
                ignored_tap_bindings,
            )
        expected_in = f'I{ports[0]}'
        expected_out = f'O{ports[1]}'
        extra_inputs = sorted(lane_inputs.get(lane, set()) - {expected_in})
        if extra_inputs:
            dangling = ', '.join(f'{lane}.{p}' for p in extra_inputs)
            return _unsupported(
                f'Lane {lane} has dangling unused blocking input(s): {dangling} '
                f'(forwarding slot reads {lane}.{expected_in})',
                ignored_tap_bindings,
            )
        extra_outputs = sorted(lane_outputs.get(lane, set()) - {expected_out})
        if extra_outputs:
            unused = ', '.join(f'{lane}.{p}' for p in extra_outputs)
            return _unsupported(
                f'Lane {lane} has blocking binding(s) on undriven output(s): {unused} '
                f'(forwarding slot writes {lane}.{expected_out})',
                ignored_tap_bindings,
            )

    nodes = set()
    edges = []

    def add_edge(src, dst, w, m, kind):
        nodes.add(src)
        nodes.add(dst)
        edges.append({'from': src, 'to': dst, 'w': w, 'm': m, 'kind': kind})

    for lane in sorted(active_lanes):
        ev = f'{lane}.eval'
        ex = f'{lane}.exec'
        add_edge(ev, ex, 1, 0, 'lane_exec')
        add_edge(ex, ev, 1, 1, 'lane_unreserve')
        add_edge(ev, ev, fire_period, 1, 'lane_cadence')

    for port, producer, _accept in blocking_bindings:
        if _is_external_endpoint(port):
            target_node = port
        else:
            lane, _ = _split_lane_port(port)
            target_node = f'{lane}.eval'

        if _is_external_endpoint(producer):
            prod_load_node = producer
            prod_credit_node = producer
        else:
            lane, _ = _split_lane_port(producer)
            prod_load_node = f'{lane}.exec'
            prod_credit_node = f'{lane}.eval'

        add_edge(prod_load_node, target_node, 1, 0, 'forward')
        add_edge(target_node, prod_credit_node, 1, 1, 'credit_release')

    for ext_node, period in sorted(ext_periods.items()):
        if ext_node in nodes:
            add_edge(ext_node, ext_node, period, 1, 'external_period')

    ordered_nodes = sorted(nodes)

    deadlock_cycle = _find_zero_token_cycle(ordered_nodes, edges)
    if deadlock_cycle is not None:
        return {
            'status': 'deadlock',
            'model': 'teg_hsdf',
            'guarantee_kind': 'asymptotic_rate_ceiling',
            'phase_aligned_zero_loss_proven': False,
            'deadlock_cycle': deadlock_cycle,
            'lambda_max_clocks_per_token': None,
            'theta_max_tokens_per_clock': {'num': 0, 'den': 1},
            'critical_cycle': deadlock_cycle,
            'ignored_tap_bindings': ignored_tap_bindings,
            'assumptions': list(ASSUMPTIONS),
        }

    lam_max, critical_cycle = _maximum_cycle_mean(ordered_nodes, edges, max_iters)
    theta_max = Fraction(1, 1) / lam_max

    return {
        'status': 'asymptotic_bound',
        'model': 'teg_hsdf',
        'guarantee_kind': 'asymptotic_rate_ceiling',
        'phase_aligned_zero_loss_proven': False,
        'lambda_max_clocks_per_token': _format_fraction(lam_max),
        'theta_max_tokens_per_clock': _format_fraction(theta_max),
        'critical_cycle': critical_cycle,
        'ignored_tap_bindings': ignored_tap_bindings,
        'assumptions': list(ASSUMPTIONS),
    }
