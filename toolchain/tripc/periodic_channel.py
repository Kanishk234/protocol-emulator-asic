"""Exact occupancy analysis for one blocking channel with periodic service."""
from math import lcm

from .channel_graph import forwarding_ports


def _validate_schedule(period, phase):
    if (type(period) is not int or period <= 0
            or type(phase) is not int or not 0 <= phase < period):
        raise ValueError('Periods must be positive integers and phases within the period')


def _validate_tags(arrival_tags, accept):
    if (not isinstance(arrival_tags, (list, tuple)) or not arrival_tags
            or any(type(tag) is not int or not 0 <= tag <= 3 for tag in arrival_tags)):
        raise ValueError('Arrival tags must be a nonempty sequence of integers from 0 to 3')
    if type(accept) is not int or not 0 <= accept <= 0xf:
        raise ValueError('Accept must be a four-bit mask')


def analyze_periodic_channel(arrival_period, service_period, *,
                             arrival_phase=0, service_phase=0, max_cycle=100_000,
                             arrival_tags=(0,), accept=0xf):
    """Analyze an initially empty, one-token channel under fixed schedules.

    Each arrival requests a load. A service opportunity takes the current
    token if present. A token taken at the current edge releases the producer
    for the next clock, so a simultaneous new arrival can still overrun.
    Phase offsets select the first event, relative to clock zero.
    Arrival tags repeat in order. A rejected token releases at the next
    edge without service, but still occupies the producer until that edge.
    """
    for period, phase in ((arrival_period, arrival_phase), (service_period, service_phase)):
        _validate_schedule(period, phase)
    if type(max_cycle) is not int or max_cycle <= 0:
        raise ValueError('Simulation limit must be a positive integer')

    _validate_tags(arrival_tags, accept)

    repeat = lcm(arrival_period * len(arrival_tags), service_period)
    pending = None
    seen = set()
    for clock in range(max_cycle):
        phase = clock % repeat
        if phase == 0:
            if pending in seen:
                return {'status': 'no_overrun', 'clocks_checked': clock}
            seen.add(pending)
        arrives = clock % arrival_period == arrival_phase
        serves = clock % service_period == service_phase
        if arrives:
            if pending is not None:
                return {'status': 'overrun', 'clock': clock}
            index = clock // arrival_period % len(arrival_tags)
            pending = bool(accept & (1 << arrival_tags[index]))
        elif serves or pending is False:
            pending = None
    if max_cycle % repeat == 0 and pending in seen:
        return {'status': 'no_overrun', 'clocks_checked': max_cycle}
    return {'status': 'unknown', 'clocks_checked': max_cycle}


def analyze_periodic_pipeline(arrival_period, service_period, *,
                              arrival_phase=0, service_phase=0, fire_period=1,
                              stages=1, max_cycle=100_000, arrival_tags=(0,), accept=0xf):
    """Check a chain of initially empty blocking channels and forwarding reflexes.

    The reflex consumes at EVAL, reserves its output, and loads it at EXEC
    one clock later. Both receivers can see only already-committed tokens.
    """
    _validate_schedule(arrival_period, arrival_phase)
    _validate_schedule(service_period, service_phase)
    _validate_schedule(fire_period, 0)
    _validate_tags(arrival_tags, accept)
    if type(stages) is not int or stages <= 0:
        raise ValueError('Pipeline stage count must be a positive integer')
    if type(max_cycle) is not int or max_cycle <= 0:
        raise ValueError('Simulation limit must be a positive integer')

    repeat = lcm(arrival_period * len(arrival_tags), service_period, fire_period)
    occupied = (False,) * (stages + 1)
    reserved = (False,) * stages
    rejected = False
    seen = set()
    for clock in range(max_cycle + 1):
        if clock % repeat == 0:
            state = occupied, reserved, rejected
            if state in seen:
                return {'status': 'no_overrun', 'clocks_checked': clock}
            seen.add(state)
        if clock == max_cycle:
            break
        arrives = clock % arrival_period == arrival_phase
        if arrives and occupied[0]:
            return {'status': 'overrun', 'clock': clock}
        serves = clock % service_period == service_phase
        evaluates = tuple(
            clock % fire_period == 0 and occupied[i] and not (occupied[i + 1] or reserved[i])
            and not (i == 0 and rejected)
            for i in range(stages)
        )
        takes = (evaluates[0] or rejected, *evaluates[1:], serves)
        occupied = tuple(
            load or (full and not take)
            for load, full, take in zip((arrives, *reserved), occupied, takes)
        )
        rejected = arrives and not (accept & (1 << arrival_tags[clock // arrival_period % len(arrival_tags)]))
        reserved = evaluates
    return {'status': 'unknown', 'clocks_checked': max_cycle}


def analyze_compiled_channel(image, schedule):
    """Check declared service for all blocking subscribers of a producer."""
    if isinstance(schedule, dict) and 'consumers' in schedule:
        return _analyze_compiled_multicast(image, schedule)
    required = {'consumer', 'arrival_period', 'service_period'}
    optional = {'arrival_phase', 'service_phase', 'arrival_tags'}
    if not isinstance(schedule, dict) or not required <= schedule.keys() <= required | optional:
        raise ValueError('Expected consumer, arrival_period, service_period and optional phases')
    consumer = schedule['consumer']
    producer, accept = _blocking_binding(image, consumer)
    if accept != 0xf and 'arrival_tags' not in schedule:
        raise ValueError('Expected an unfiltered blocking consumer or explicit arrival_tags')
    args = {key: value for key, value in schedule.items() if key != 'consumer'}
    return {'producer': producer, 'consumer': consumer, **analyze_periodic_channel(accept=accept, **args)}


def _analyze_compiled_multicast(image, schedule):
    required = {'consumers', 'arrival_period'}
    optional = {'arrival_phase', 'arrival_tags'}
    if not required <= schedule.keys() <= required | optional:
        raise ValueError('Expected consumers, arrival_period and optional arrival phase/tags')
    consumers = schedule['consumers']
    if not isinstance(consumers, dict) or not consumers:
        raise ValueError('Expected a nonempty map of blocking consumers to service schedules')
    bindings = {port: (producer, mode, accept) for port, producer, mode, accept in image['connect']}
    sources = {bindings[port][0] for port in consumers
               if port in bindings and bindings[port][1] == 'blocking'}
    if len(sources) != 1:
        raise ValueError('Expected all blocking consumers of one producer')
    producer, = sources
    masks = {port: accept for port, (source, mode, accept) in bindings.items()
             if source == producer and mode == 'blocking'}
    if consumers.keys() != masks.keys():
        raise ValueError('Expected all blocking consumers of one producer')
    if 'arrival_tags' not in schedule and any(accept != 0xf for accept in masks.values()):
        raise ValueError('Filtered blocking consumers require explicit arrival_tags')
    arrivals = {key: value for key, value in schedule.items() if key != 'consumers'}
    results = {}
    for port, service in consumers.items():
        if not isinstance(service, dict) or not {'service_period'} <= service.keys() <= {
            'service_period', 'service_phase',
        }:
            raise ValueError(f'{port}: expected service_period and optional service_phase')
        results[port] = analyze_periodic_channel(**arrivals, **service, accept=masks[port])
    # Before the first rejected load, each subscriber's projection sees
    # every arrival. A producer can load only when every projection is empty.
    overruns = [result['clock'] for result in results.values() if result['status'] == 'overrun']
    status = 'overrun' if overruns else (
        'unknown' if any(result['status'] == 'unknown' for result in results.values()) else 'no_overrun'
    )
    outcome = {'clock': min(overruns)} if overruns else {}
    return {'producer': producer, 'status': status, **outcome, 'consumers': results}


def _blocking_binding(image, consumer):
    bindings = {port: (producer, mode, accept) for port, producer, mode, accept in image['connect']}
    if not isinstance(consumer, str) or consumer not in bindings:
        raise ValueError('Expected a configured consumer port')
    producer, mode, accept = bindings[consumer]
    if mode != 'blocking':
        raise ValueError('Expected an unfiltered blocking consumer, or a filtered blocking consumer with arrival_tags')
    if any(port != consumer and bound_producer == producer and bound_mode == 'blocking'
           for port, (bound_producer, bound_mode, _) in bindings.items()):
        raise ValueError('Producer has more than one blocking consumer')
    return producer, accept


def analyze_compiled_pipeline(image, schedule):
    """Check a declared schedule on an unconditional host-to-host chain."""
    required = {'arrival_period', 'service_period'}
    optional = {'lane', 'lanes', 'arrival_phase', 'service_phase', 'fire_period', 'arrival_tags'}
    if (not isinstance(schedule, dict) or not required <= schedule.keys() <= required | optional
            or len(schedule.keys() & {'lane', 'lanes'}) != 1):
        raise ValueError('Expected lane or lanes, arrival_period, service_period and optional phases or fire_period')
    lanes = [schedule['lane']] if 'lane' in schedule else schedule['lanes']
    if (not isinstance(lanes, list) or not lanes or not all(isinstance(lane, str) for lane in lanes)
            or len(set(lanes)) != len(lanes) or not set(lanes) <= image['lanes'].keys()):
        raise ValueError('Expected distinct programmed forwarding lanes in pipeline order')
    inputs, outputs = [], []
    for lane in lanes:
        ports = forwarding_ports(image['lanes'][lane]['slots'])
        if ports is None:
            raise ValueError(f'{lane}: expected one unconditional forwarding slot')
        inputs.append(f'{lane}.I{ports[0]}')
        outputs.append(f'{lane}.O{ports[1]}')
    source, accept = _blocking_binding(image, inputs[0])
    if source != 'HOST_IN' or any(_blocking_binding(image, port) != (producer, 0xf)
                                  for port, producer in zip((*inputs[1:], 'HOST_OUT'), outputs)):
        raise ValueError('Expected a blocking HOST_IN to lane to HOST_OUT pipeline')
    if accept != 0xf and 'arrival_tags' not in schedule:
        raise ValueError('Filtered pipeline input requires explicit arrival_tags')
    args = {key: value for key, value in schedule.items() if key not in {'lane', 'lanes'}}
    result = analyze_periodic_pipeline(stages=len(lanes), accept=accept, **args)
    if 'lane' in schedule:
        return {'lane': lanes[0], 'input': inputs[0], 'output': outputs[0], **result}
    return {'lanes': lanes, 'inputs': inputs, 'outputs': outputs, **result}
