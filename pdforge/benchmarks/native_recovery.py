"""Real native failure-injection recovery on a verified routed checkpoint.

These are named physical fault/recovery controls, not historical closure or a
model-effectiveness comparison. Native commands really execute; stdout fixtures
cannot satisfy this runner. The baseline needs independent fresh corner evidence.
"""
import argparse,json,re,shutil,sys,uuid
from pathlib import Path
from pdforge.adapters.native_image import NativeImage
from pdforge.core.evidence import ROOT,inside,sha,digest,load,workspace
from pdforge.core.ledger import Ledger,validate
from pdforge.core.physical_analysis import parse_def

PREAMBLE='''read_db /work/input.odb
set block [ord::get_db_block]
if {[catch {check_placement -verbose} message]} {error "Baseline placement invalid: $message"}
foreach net {VPWR VGND} {
 if {[catch {check_power_grid -net $net} message] || !$message} {error "Baseline power grid invalid: $net $message"}
}
write_def /work/before.def
puts "PDFORGE_BASELINE_PASS 1"
'''
PLACEMENT='''set selected ""
foreach inst [$block getInsts] {
 if {[$inst getPlacementStatus] eq "PLACED"} {set selected $inst; break}
}
if {$selected eq ""} {error "No placed standard-cell fault target"}
set location [$selected getLocation]
$selected setLocation [expr {[lindex $location 0]+1}] [lindex $location 1]
set failed [catch {check_placement -verbose} message]
puts "PDFORGE_INJECTED_FAILURE $failed"
puts "PDFORGE_DIAGNOSIS $message"
if {!$failed} {error "Injected off-site cell did not trigger native placement check"}
write_def /work/fault.def
# Fixed native strategy chosen for measured placement legality failure.
detailed_placement
if {[catch {check_placement -verbose} message]} {error "Placement recovery failed: $message"}
'''
PDN='''set power [$block findNet VPWR]
set deleted 0
foreach wire [$power getSWires] {
 foreach box [$wire getWires] {
  if {[$box isVia]} {odb::dbSBox_destroy $box; incr deleted}
 }
}
if {!$deleted} {error "No power vias for native connectivity fault"}
set failed [catch {check_power_grid -net VPWR} message]
if {!$failed && !$message} {set failed 1}
puts "PDFORGE_INJECTED_FAILURE $failed"
puts "PDFORGE_DIAGNOSIS $message"
if {!$failed} {error "Injected disconnected grid was not detected"}
write_def /work/fault.def
# Reconstruct the grid from the actual source-step configuration, using native
# PDN generation; never restore a pre-labelled success artifact.
pdngen -ripup
set_voltage_domain -name CORE -power VPWR -ground VGND
define_pdn_grid -name pdforge_recovery -starts_with POWER -voltage_domain CORE -pins {Metal4 TopMetal1}
add_pdn_stripe -grid pdforge_recovery -layer Metal4 -width 1 -pitch 50 -offset 10 -spacing 2 -starts_with POWER -extend_to_core_ring
add_pdn_stripe -grid pdforge_recovery -layer TopMetal1 -width 2 -pitch 50 -offset 10 -spacing 4 -starts_with POWER -extend_to_core_ring
add_pdn_connect -grid pdforge_recovery -layers {Metal4 TopMetal1}
add_pdn_stripe -grid pdforge_recovery -layer Metal1 -width 0.44 -followpins
add_pdn_connect -grid pdforge_recovery -layers {Metal1 Metal4}
pdngen
'''
SITE_SNAP="""set x [lindex [$selected getLocation] 0]
set y [lindex [$selected getLocation] 1]
set snapped 0
foreach row [$block getRows] {
 set origin [$row getOrigin]
 if {[lindex $origin 1] == $y} {
  set width [[$row getSite] getWidth]
  set target [expr {[lindex $origin 0]+round(double($x-[lindex $origin 0])/$width)*$width}]
  $selected setLocation $target $y
  set snapped 1
  break
 }
}
if {!$snapped} {error "No matching legal row for measured off-site cell"}
"""
POSTAMBLE='''if {[catch {check_placement -verbose} message]} {error "Collateral placement failure: $message"}
foreach net {VPWR VGND} {
 if {[catch {check_power_grid -net $net} message] || !$message} {error "Collateral grid failure: $net $message"}
}
write_def /work/after.def
write_db /work/recovered.odb
puts "PDFORGE_RECOVERY_PASS 1"
'''


def run(category,directory,db,*,authorized=False,strategy='native',resume=None):
    workspace()
    if not authorized:raise PermissionError('Explicit native experiment authorization required')
    if category not in ('placement','pdn'):raise ValueError('Unsupported native failure control')
    artifact=Path(directory).resolve();receipt=load(artifact/'physical_result.json')
    audit=load(artifact/'stage_audit.json')
    if receipt.get('execution_status')!='completed' or audit.get('timing_electrical_feasible') is not True:
        raise ValueError('Recovery fixture lacks completed native/fresh corner evidence')
    for name in ('stage_audit.json','clean/final/odb/trw_pdforge_checkpoint_counter.odb','clean/21-openroad-generatepdn/config.json'):
        if receipt.get('files',{}).get(name)!=sha(inside(artifact,name)):raise ValueError('Recovery fixture changed')
    # This named small-design benchmark has a fixed source PDN recipe; fail closed
    # if another checkpoint/config is supplied rather than guessing its grid.
    config=load(artifact/'clean/21-openroad-generatepdn/config.json')
    expected={'PDN_VERTICAL_LAYER':'Metal4','PDN_HORIZONTAL_LAYER':'TopMetal1','PDN_RAIL_LAYER':'Metal1',
              'PDN_VWIDTH':1,'PDN_HWIDTH':2,'PDN_VPITCH':50,'PDN_HPITCH':50,'PDN_VOFFSET':10,'PDN_HOFFSET':10,
              'PDN_VSPACING':2,'PDN_HSPACING':4,'PDN_RAIL_WIDTH':.44,'PDN_MULTILAYER':True,'PDN_CORE_RING':False}
    if any(config.get(k)!=v for k,v in expected.items()):raise ValueError('Checkpoint power-grid recipe is not this benchmark')
    if strategy not in ('native','site_snap') or (category!='placement' and strategy!='native'):raise ValueError('Unsupported native recovery strategy')
    operation={'placement':PLACEMENT,'pdn':PDN}[category]
    if strategy=='site_snap':operation=operation.replace('detailed_placement\n', SITE_SNAP)
    script=PREAMBLE+operation+POSTAMBLE
    ledger=Ledger(db)
    if not ledger.db.execute('SELECT id FROM policy').fetchone():ledger.configure()
    runtime=NativeImage()
    proposal=dict(family='native-control-'+category,mechanism=({'placement':'native detailed placement legalization','pdn':'native grid regeneration from unchanged source recipe'}[category] if strategy=='native' else 'geometry-derived minimal row/site snapping'),expected_effect='Detect and repair a real native '+category+' violation',falsifier='Negative control not detected, native repair fails or unrelated physical view changes',baseline=sha(artifact/'physical_result.json'),patch_hash=digest(script),config_hash=digest(expected),tool_hash=digest(runtime.provenance),checks=['native fault detection','native repair','collateral placement/power/connectivity'],stage='global_route',rollback='Retain isolated fault and repaired checkpoints',evidence=[sha(artifact/'stage_audit.json')],seed=0,cost=dict(wall_s=60,cpu_s=60,disk_bytes=100000000,remote_minutes=0,agent_tokens=0,spend_usd=0,full_flows=0))
    previous=next((r for r in ledger.rows() if r['fingerprint']==validate(proposal)),None)
    if previous and not resume:
        old=ROOT/'pdforge/.local'/('native-recovery-'+previous['id'])
        if previous['state'] in ('completed','failed') and previous['result']:
            cached=json.loads(previous['result'])
            if cached.get('evidence')!=sha(old/'native-result.json') or digest((old/'operation.tcl').read_text())!=proposal['patch_hash']:
                raise ValueError('Cached native result changed')
            if sha(old/'input.odb')!=sha(artifact/'clean/final/odb/trw_pdforge_checkpoint_counter.odb'):
                raise ValueError('Cached native checkpoint differs')
            ledger.db.close();return {**cached,'cached':True}
        if previous['state']=='running':resume=previous['id']
        else:raise ValueError('Prior native intent unresolved; reconcile rather than relaunch')
    if resume:
        row=next(r for r in ledger.rows() if r['id']==resume)
        if row['state']!='running' or row['backend']!='native' or json.loads(row['proposal'])['patch_hash']!=proposal['patch_hash']:
            raise ValueError('Resume requires this exact native operation awaiting postprocessing')
        eid=resume;work=ROOT/'pdforge/.local'/('native-recovery-'+eid)
        event=ledger.db.execute("SELECT data FROM events WHERE experiment=? AND kind='native-command-finished' ORDER BY seq DESC LIMIT 1",(eid,)).fetchone()
        if not event or json.loads(event[0])['sha256']!=sha(work/'native-result.json'):
            raise ValueError('Resume lacks durable completed native command evidence')
        if sha(work/'input.odb')!=sha(artifact/'clean/final/odb/trw_pdforge_checkpoint_counter.odb'):
            raise ValueError('Resume source checkpoint changed')
        result=load(work/'native-result.json')
    else:
        eid=ledger.reserve(proposal,'native');work=ROOT/'pdforge/.local'/('native-recovery-'+eid);work.mkdir()
        shutil.copyfile(artifact/'clean/final/odb/trw_pdforge_checkpoint_counter.odb',work/'input.odb')
        (work/'operation.tcl').write_text(script)
        ledger.transition(eid,'submitting');ledger.transition(eid,'running',remote_id='native-'+eid)
        result=runtime.command(work,['openroad','-exit','/work/operation.tcl'])
        (work/'native-result.json').write_text(json.dumps(result,indent=2)+'\n')
        ledger.event(eid,'native-command-finished',{'sha256':sha(work/'native-result.json')})
    success=result['status']=='completed' and 'PDFORGE_INJECTED_FAILURE 1' in result['log'] and 'PDFORGE_RECOVERY_PASS 1' in result['log']
    collateral=None
    if success:
        before=parse_def(work/'before.def','global_route',include_special=True)
        after=parse_def(work/'after.def','global_route',include_special=True)
        def places(g):return {k:{n:v[n] for n in ('master','location_um','orientation','status')} for k,v in g['components'].items()}
        def signals(g):return {k:{'connections':sorted((x['instance'],x['pin']) for x in v['connections']),
                                  'geometry':{n:w for n,w in v.items() if n not in ('evidence','connections')}} for k,v in g['nets'].items() if k not in ('VPWR','VGND')}
        collateral={'placement_unchanged':places(before)==places(after),'signal_geometry_connectivity_unchanged':signals(before)==signals(after),
                    'whole_def_identical':sha(work/'before.def')==sha(work/'after.def')}
        success=all(collateral[k] for k in ('placement_unchanged','signal_geometry_connectivity_unchanged'))
    evidence=sha(work/'native-result.json')
    out={'status':'pass' if success else 'fail','evidence':evidence,'category':category,'origin':'native_failure_injection',
         'native_fault_and_recovery_validated':success,'strategy':strategy,'collateral':collateral,'directory':str(work),
         'scope':'Named native failure/recovery control on the verified counter; not historical autonomous closure or full-chip signoff',
         'physical_qualified':False,'limitations':['No post-repair extraction/IR-drop/EM/DRC/LVS qualification','Deterministic native recovery policy, not a model superiority benchmark']}
    ledger.transition(eid,'completed' if success else 'failed',result=out)
    ledger.record_usage(eid,{k:result[k] for k in ('wall_s','cpu_s') if result[k] is not None})
    (work/'result.json').write_text(json.dumps(out,indent=2)+'\n');ledger.db.close();return out


def campaign(directory,db,*,authorized=False):
    """Bounded measured-feedback policy: refuse collateral, change mechanism.

    Repeated calls reuse hash-checked completed commands. Infrastructure failures
    are retained, not retried indefinitely. Only this named fixture is supported.
    """
    first=run('placement',directory,db,authorized=authorized)
    placement=first;decisions=[]
    if first['status']=='fail' and first.get('collateral',{}).get('placement_unchanged') is False:
        decision={'reason':'Broad native legalization changed unrelated placement',
                  'measured_failure':first['evidence'],'selected_mechanism':'geometry-derived minimal row/site snapping'}
        ledger=Ledger(db);ledger.event(None,'autonomous-native-recovery-decision',decision);ledger.db.close()
        decisions.append(decision)
        placement=run('placement',directory,db,authorized=authorized,strategy='site_snap')
    pdn=run('pdn',directory,db,authorized=authorized)
    return {'placement_first_attempt':first,'placement_final':placement,'pdn':pdn,'decisions':decisions,
            'all_named_controls_validated':placement['status']=='pass' and pdn['status']=='pass',
            'origin':'native_failure_injection','historical_closure_claim':False,'physical_qualified':False,
            'limit':'At most two placement mechanisms and one PDN mechanism; immutable ledger budgets and duplicate fingerprints apply'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('category',choices=['placement','pdn','campaign']);p.add_argument('artifact_dir')
    p.add_argument('--resume');p.add_argument('--strategy',choices=['native','site_snap'],default='native');p.add_argument('--db',default='pdforge/.local/native-recovery.sqlite');p.add_argument('--authorize-native',action='store_true');a=p.parse_args()
    try:
        r=campaign(a.artifact_dir,a.db,authorized=a.authorize_native) if a.category=='campaign' else run(a.category,a.artifact_dir,a.db,authorized=a.authorize_native,strategy=a.strategy,resume=a.resume)
        print(json.dumps(r,indent=2));return 0 if r.get('status')=='pass' or r.get('all_named_controls_validated') else 1
    except (ValueError,OSError,KeyError,PermissionError) as e:print(json.dumps({'error':str(e)}));return 2
if __name__=='__main__':sys.exit(main())
