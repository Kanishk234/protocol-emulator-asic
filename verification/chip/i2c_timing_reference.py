"""Digital I2C edge checks from UM10204 Table 11 at a 20 ns system clock.

Analog rise/fall times and pad thresholds are outside these sampled checks.
"""
def check_timing(scl, sda, period):
    assert len(scl) == len(sda) and scl
    limits = dict(low=235, high=200, setup=13, start=200, stop=200, free=235, cycle=500) if period == 500 else dict(
        low=65, high=30, setup=5, start=30, stop=30, free=65, cycle=125)
    assert period in (500, 130)
    events = []
    last_data = 0
    high_start = 0
    low_start = None
    last_rise = None
    pending_start = None
    pending_stop = None
    minima = {name: [] for name in limits}
    for t in range(1, len(scl)):
        changed = sda[t] != sda[t - 1]
        if scl[t] and scl[t - 1] and changed:
            if not sda[t]:
                events.append(('START', t))
                pending_start = t
                if pending_stop is not None:
                    minima['free'].append(t - pending_stop)
            else:
                events.append(('STOP', t))
                pending_stop = t
                minima['stop'].append(t - high_start)
        if scl[t] and not scl[t - 1]:
            high_start = t
            minima['setup'].append(t - last_data)
            if low_start is not None:
                minima['low'].append(t - low_start)
            if last_rise is not None:
                minima['cycle'].append(t - last_rise)
            last_rise = t
        if not scl[t] and scl[t - 1]:
            low_start = t
            minima['high'].append(t - high_start)
            if pending_start is not None:
                minima['start'].append(t - pending_start)
                pending_start = None
        if changed:
            last_data = t
    assert [name for name, _ in events] == ['START', 'STOP', 'START', 'STOP'], events
    measured = {}
    for name, values in minima.items():
        assert values, ('No timing observation', name)
        measured[name] = min(values)
        assert measured[name] >= limits[name], (name, measured[name], limits[name], events)
    return measured
