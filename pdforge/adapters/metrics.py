"""Conservative LibreLane metric ingestion: preserve stage/corner and source keys."""
import json
import re
from pathlib import Path
from pdforge.core.evidence import sha, finite

MAPPING = {
 'timing__setup__ws': ('setup','ns'), 'timing__hold__ws': ('hold','ns'),
 'route__overflow': ('congestion','count'), 'route__drc_errors': ('drc','count'),
 'design__max_slew_violation__count': ('electrical','count'),
 'design__max_cap_violation__count': ('electrical','count'),
 'design__max_fanout_violation__count': ('electrical','count'),
 'antenna__violating__nets': ('antenna','count'),
 'design__instance__area': ('area','um2'), 'design__instance__utilization': ('utilization','ratio'),
 'design__lvs_error__count': ('lvs','count'), 'ir__drop__worst': ('pdn','V'),
 'clock__skew__worst_hold': ('cts','ns'), 'clock__skew__worst_setup': ('cts','ns'),
 'klayout__drc_error__count': ('drc','count'), 'magic__illegal_overlap__count': ('drc','count'),
 'design__power_grid_violation__count': ('pdn','count'),
 'design__critical_disconnected_pin__count': ('routing','count'),
 'design__instance__count__class:timing_repair_buffer': ('area','count'),
 'design__instance__count__class:antenna_cell': ('antenna','count'),
 'route__antenna_violation__count': ('antenna','count'),
 'timing__setup_r2r__ws': ('setup','ns'), 'timing__hold_r2r__ws': ('hold','ns'),
 'timing__setup_r2r_vio__count': ('setup','count'), 'timing__hold_r2r_vio__count': ('hold','count'),
 'clock__skew': ('cts','ns'), 'design__instance__unplaced__count': ('placement','count')}

def ingest_metrics(path, stage):
    path = Path(path)
    text = path.read_text()
    data = json.loads(text)
    result, unknown = [], []
    for key, value in data.items():
        base = re.split(r'__(?:corner|net|iter):',key)[0]
        if base not in MAPPING:
            unknown.append(key)
            continue
        category, unit = MAPPING[base]
        if value is None: continue
        finite(value)
        result.append({'key':key,'category':category,'value':value,'unit':unit,'stage':stage,
                       'corner':key.split('__corner:')[1].split('__')[0] if '__corner:' in key else None,
                       'dimensions':dict(re.findall(r'__(corner|net|iter):([^_]+(?:_[^_]+)*)',key)),
                       'clamped_margin_possible': base.startswith('timing__') and base.endswith('__ws') and value==0,
                       'evidence':{'path':str(path.resolve()),'sha256':sha(path),
                                   'line':next((i for i,l in enumerate(text.splitlines(),1) if json.dumps(key) in l),1)}})
    return {'observations':result,'unmapped_keys':unknown,'missing_categories':sorted(set(MAPPING[k][0] for k in MAPPING)-{r['category'] for r in result}),
            'official_signoff':False}
