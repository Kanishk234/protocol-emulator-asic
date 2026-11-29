"""Optional exact-image OpenROAD execution without a Docker daemon.

Uses an already operator-provisioned OCI Nix payload read-only. Provisioning and
metadata-overlay completion are separate capabilities; this adapter qualifies
only the command it actually executes. No host HOME, credentials or network.
"""
import json
from pathlib import Path
from pdforge.core.evidence import ROOT,inside,load,sha,pins
from pdforge.core.executor import supervise

class NativeImage:
    def __init__(self,runtime=None,bwrap=None):
        self.root=Path(runtime or ROOT/'pdforge/.local/oci').resolve()
        self.bwrap=Path(bwrap or ROOT/'pdforge/.local/toolchain/bubblewrap/usr/bin/bwrap').resolve()
        if not self.root.is_relative_to(ROOT/'pdforge/.local'):
            raise ValueError('Runtime must remain in owned scratch')
        manifest=self.root/'manifest.json';platform=self.root/'amd64-manifest.json'
        if sha(manifest)!='af2405f5d48d8fe14d406ecce913811177a95e365e3b625859677307cace2469':
            raise ValueError('Runtime image index differs from pinned engine')
        index=load(manifest)
        selected=[v for v in index['manifests'] if v.get('platform')=={'architecture':'amd64','os':'linux'}]
        if len(selected)!=1 or sha(platform)!=selected[0]['digest'].split(':')[1]:
            raise ValueError('Runtime platform manifest differs')
        meta=load(platform);config=self.root/meta['config']['digest'].split(':')[1]
        if sha(config)!=meta['config']['digest'].split(':')[1]:raise ValueError('Runtime environment differs')
        self.config=load(config)
        self.environment=dict(value.split('=',1) for value in self.config['config']['Env'])
        if not (self.root/'rootfs/nix/store').is_dir() or not self.bwrap.is_file():
            raise ValueError('Exact native payload or namespace executable missing')
        self.provenance={'image_index_sha256':sha(manifest),'platform_manifest_sha256':sha(platform),
                         'environment_sha256':sha(config),'bwrap_sha256':sha(self.bwrap),
                         'thread_contract':'OpenROAD operation explicitly uses one thread by default; at most two',
                         'provisioning_scope':'Read-only OCI Nix payload; full metadata-overlay preparation independent'}

    def command(self,work,command,wall_s=60,cpu_s=60,threads=1,disk_bytes=200000000,metrics=False):
        work=Path(work).absolute()
        if not work.is_relative_to(ROOT/'pdforge/.local') or work.is_symlink():
            raise ValueError('Native operation needs owned scratch')
        work=inside(ROOT,str(work.relative_to(ROOT)))
        if command!=['openroad','-version'] and command!=['openroad','-exit','/work/operation.tcl']:
            raise ValueError('Only fixed native version/operation entrypoints admitted')
        if type(threads) is not int or not 1<=threads<=2 or not 0<disk_bytes<=1_000_000_000:
            raise ValueError('Unsupported native thread/disk envelope')
        if command[1]!='-version':
            command=['openroad','-threads',str(threads),*(['-metrics','/work/openroad_metrics.json'] if metrics else []),*command[1:]]
        args=[str(self.bwrap),'--die-with-parent','--unshare-all','--new-session','--clearenv',
              '--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64',
              '--ro-bind',str(self.root/'rootfs/nix'),'/nix','--symlink','usr/bin','/bin',
              '--proc','/proc','--dev','/dev','--tmpfs','/tmp','--bind',str(work),'/work',
              '--setenv','PATH',self.environment['PATH'],'--setenv','HOME','/tmp',
              '--setenv','LANG','C.UTF-8','--chdir','/work','--',
              '/usr/bin/time','-f','%U %S %e %M','-o','/work/native.usage',*command]
        result=supervise(args,work,wall_s,cpu_s,max_log_bytes=1000000,
                         file_limit_bytes=100000000,disk_limit_bytes=disk_bytes,memory_limit_bytes=8_000_000_000)
        meter=work/'native.usage'
        result['supervisor_cpu_s']=result['cpu_s'];result['cpu_s']=None
        if meter.is_file():
            lines=meter.read_text().splitlines()
            values=lines[-1].split() if lines else []
            if len(values)==4:
                result['cpu_s']=float(values[0])+float(values[1]);result['peak_rss_bytes']=int(values[3])*1024
        result['runtime']=self.provenance
        return result
