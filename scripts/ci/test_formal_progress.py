"""Telemetry must expose only owned resources and stop its background thread."""
import threading
from formal_progress import tail,resources,monitor


def test_tail_bounds_large_log_and_missing_file(tmp_path):
    path=tmp_path/'log';path.write_text('x'*20000+'\nlast1\nlast2\n')
    assert tail(path,2)==['last1','last2']
    assert tail(tmp_path/'missing')==[]


def test_resources_excludes_unrelated_processes_and_command_lines(tmp_path):
    (tmp_path/'meminfo').write_text('MemTotal: 1000 kB\nMemAvailable: 500 kB\n')
    for pid,parent,name in [(100,1,'owner'),(101,100,'solver'),(102,101,'worker'),(200,1,'unrelated')]:
        folder=tmp_path/str(pid);folder.mkdir()
        (folder/'status').write_text(f'Name: {name}\nPPid: {parent}\nVmRSS: 20 kB\n')
        (folder/'cmdline').write_text('must not be exposed')
    result=resources(tmp_path,100)
    assert result['process_count']==3
    assert {r['pid'] for r in result['largest_owned_processes']}=={100,101,102}
    assert 'must not be exposed' not in str(result)


def test_monitor_stops_thread_on_exception(tmp_path):
    try:
        with monitor(tmp_path,60):raise RuntimeError('stop proof')
    except RuntimeError:pass
    assert not any(t.name=='formal-progress' for t in threading.enumerate())
