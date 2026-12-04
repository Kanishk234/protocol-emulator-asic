"""Check actual external SCL durations in native formal ACK cover witnesses."""


def external_scl_frames(text):
    scope=[]
    scl_id=None
    step_id=None
    body=False
    values={}
    frames={}
    for row in text.splitlines():
        fields=row.split()
        if not body:
            if fields[:1]==['$scope']:scope.append(fields[2])
            elif fields[:1]==['$upscope']:scope.pop()
            elif fields[:1]==['$var']:
                if fields[4]=='smt_step':step_id=fields[3]
                if scope==['i2c_ack_hold'] and fields[4]=='scl':scl_id=fields[3]
            elif fields[:1]==['$enddefinitions']:
                body=True
                if scl_id is None or step_id is None:raise ValueError('Missing witness SCL or step')
        elif row.startswith('#'):
            if step_id in values and scl_id in values:frames[values[step_id]]=values[scl_id]
        elif row.startswith('b'):
            value,ident=fields
            if ident in (scl_id,step_id):values[ident]=int(value[1:],2)
        elif row and row[0] in '01':
            if row[1:] in (scl_id,step_id):values[row[1:]]=int(row[0])
    if step_id in values and scl_id in values:frames[values[step_id]]=values[scl_id]
    if not frames:raise ValueError('No actual SCL witness frames')
    return sorted(frames.items())


def check_minimum_edges(text, *, high, low):
    frames=external_scl_frames(text)
    edges=[step for (last_step,last),(step,level) in zip(frames,frames[1:]) if level!=last]
    if len(edges)!=3 or frames[0][1]!=1:
        raise ValueError('Expected exactly fall/rise/fall in completed ACK cover')
    if edges[1]-edges[0]!=low or edges[2]-edges[1]!=high:
        raise ValueError('Cover did not exercise exact declared low/high minima')
    return dict(fall_rise_fall_steps=edges,low_clocks=low,high_clocks=high)
