"""Wi-Fi based status; never equate a tracker to physical presence."""
def wifi(d,r,n):
    states=[r.state(e) for e in d["family"][n]]
    if not states:
        return "未配置追踪设备"
    if "home" in states:
        return "已连接家庭Wi-Fi"
    if all(s=="not_home" for s in states):
        return "未连接家庭Wi-Fi"
    return "状态无法确认"

def family(d,r):
    groups={s:[] for s in ("已连接家庭Wi-Fi","未连接家庭Wi-Fi","状态无法确认","未配置追踪设备")}
    for n in d["family"]:
        groups[wifi(d,r,n)].append(n)
    on,off,unknown,missing=groups.values()
    return (f"家庭Wi-Fi：{len(on)}位成员的设备已连接"+("："+"、".join(on) if on else "")
            +f"；{len(off)}位未连接"+("："+"、".join(off) if off else "")
            +("；状态无法确认："+"、".join(unknown) if unknown else "")
            +("；未配置："+"、".join(missing) if missing else "")+"。Wi-Fi仅供在家判断参考。")

def evaluate(req,d,r):
    if req.query=="person":
        return req.target+"："+wifi(d,r,req.target)+"。Wi-Fi仅供在家判断参考。"
    return family(d,r)
