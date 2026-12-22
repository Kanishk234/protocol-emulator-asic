from pathlib import Path
import sys, os, subprocess, shutil
sys.path.insert(0, str(Path("scripts").resolve()))
import formal_channels as channels
import formal_sram_rotation as rotation
out = Path("runs/proof").resolve()
os.environ["SMTBMC"]="python -m yosys-smtbmc-script"
os.environ["WITNESS"]="python -m yosys-witness-script"
native_run = subprocess.run

def launch(argv, *args, **kwargs):
    if argv[0] == "sby":
        argv = [sys.executable,"-m","sby-script",*argv[1:]]
    return native_run(argv,*args,**kwargs)

subprocess.run=launch
if sys.argv[1] == "channels":
    channels.main(out / "ch")
elif sys.argv[1] == "rotation":
    # Use a scratch copy and relative paths so Yosys can parse the unquoted source list.
    for name in ["src","formal/props"]:
        shutil.copytree(name,out/name)
    os.chdir(out)
    rotation.ROOT = Path(".")
    def relative_paths(config,cwd,task,target,expect,engine):
        translated = config.with_name("windows.sby")
        cfg = config.read_text().replace("\\","/")
        cfg = cfg.replace("src/","../../../../src/").replace("-Isrc ", "-I../../../../src ")
        cfg = cfg.replace("build/trw-rotation/trw_chip.v", "../../trw_chip.v")
        translated.write_text(cfg)
        return channels.run(translated,cwd,task,target,expect,engine)
    rotation.run = relative_paths
    rotation.main()
