"""在 Fusion 页对当前合成添加 Saver 并用 comp.Render() 渲染 PNG 序列（绕过 Deliver 对脚本修改合成不生效的问题）。"""
from rv import *
import time, sys, shutil
name = sys.argv[1]; start, end = int(sys.argv[2]), int(sys.argv[3]); step = int(sys.argv[4]) if len(sys.argv) > 4 else 1
out = os.path.abspath(f"../render/{name}_frames"); shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
resolve.OpenPage("fusion"); time.sleep(4)
comp = resolve.Fusion().GetCurrentComp()
tools = {t.GetAttrs()["TOOLS_Name"]: t for t in comp.GetToolList(False).values()}
print("current comp tools", len(tools), "has FINAL", "FINAL_COLOR_Vignette" in tools)
for n, t in tools.items():
    if n.startswith("OUT_Saver"): t.Delete()
comp.Lock()
sv = comp.AddTool("Saver", 6, 0); sv.SetAttrs({"TOOLS_Name": "OUT_Saver"})
sv.SetInput("Clip", os.path.join(out, "f_0000.png")); sv.ConnectInput("Input", tools["FINAL_COLOR_Vignette"])
comp.Unlock()
t0 = time.time(); ok = comp.Render({"Start": start, "End": end, "Wait": True, "Step": step})
print("render", ok, round(time.time() - t0, 1), "s", len(os.listdir(out)), "files")
sv.Delete(); pm.SaveProject()
