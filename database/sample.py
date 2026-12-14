"""Produce the shared browser and API demo fixture. Times are Unix milliseconds."""
import json
import math
from pathlib import Path

end = 1797213960000  # 2026-12-14 10:06 UTC+08
labs = [
    dict(id="A101", name="计算机实验室", building="实验楼 A 栋 · 1 层"),
    dict(id="A102", name="网络实验室", building="实验楼 A 栋 · 1 层"),
    dict(id="B201", name="电子实验室", building="实验楼 B 栋 · 2 层"),
]
devices, points = [], []
for index, room in enumerate([0, 0, 0, 1, 1, 2]):
    code = f"D{index+1:03}"
    devices.append(dict(id=code, name=("前排测点","中区测点","后排测点")[index%3],
                        lab=labs[room]["id"], enabled=True, limit=30))
    for i in range(61):
        x = i+index*7
        temp = round(24.7 + 1.45*math.sin(x*.26)+.66*math.sin(x*.71)+.35*math.cos(x*1.42),1)
        hum = round(62.8+2.55*math.cos(x*.26)+.76*math.sin(x*.68)-.56*math.sin(x*1.43),1)
        if index == 0 and i>=54:
            temp = [25.1,31.2,30.,31.4,32.1,29.5,26.][i-54]
            hum = [65.2,65.,65.1,64.8,64.2,64.7,65.1][i-54]
        points.append(dict(device=code, t=end-(60-i)*60000, temp=temp, hum=hum))
events = [
    dict(id=1, device="D001", t=end-300000, value=31.2, limit=30, recovered=end-240000,
         confirmed=end-300000, closed=end-240000, note="单次超限，现场已复核，继续观察。",confirmedBy="管理员",closedBy="管理员"),
    dict(id=2, device="D001", t=end-180000, value=31.4, limit=30, recovered=end-60000,
         confirmed=None, closed=None, note="",confirmedBy=None,closedBy=None),
]
Path(__file__).with_name("sample.json").write_text(json.dumps(dict(
    labs=labs,devices=devices,points=points,events=events),ensure_ascii=False,indent=1)+"\n")
