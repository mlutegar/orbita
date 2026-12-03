import os, sys, subprocess, time
sys.path.insert(0, r"C:\Users\mlute\gerenciar_claude_no_iphone")
from cw import lifecycle
from cw.updater import helper_creationflags
out = sys.argv[1]
subprocess.Popen(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-WindowStyle","Hidden","-File",
    r"C:\Users\mlute\orbita_test\repro\helper_probe.ps1","-Out",out], creationflags=helper_creationflags(),
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
print("mortos por kill_children (igual ao Sair do app):", lifecycle.kill_children())
os._exit(0)
