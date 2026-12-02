"""Localized count-only direct history source health report."""
STATUS={
    "source_ready":("数据源可用","Source ready"),
    "source_error":("数据源读取失败","Source read failed"),
    "source_invalid":("存在无效记录","Invalid source records"),
    "source_duplicates":("存在重复账期","Duplicate source periods"),
    "source_empty_or_partial":("数据为空或不完整","Source empty or partial"),
    "source_unconfigured":("未配置数据源","Source not configured"),
}
PART={"daily":("每日用电","Daily electricity"),"monthly":("月度账单","Monthly bills"),
      "usage":("月度用气","Monthly gas usage"),"charge":("月度费用","Monthly gas charges")}

def format_reports(reports,settings,zh,*,failed=False):
    i=0 if zh else 1
    if failed:
        return "核验失败，请检查数据源后重试。" if zh else "Verification failed. Check sources and try again."
    if not reports:
        return "未配置历史数据源。" if zh else "No historical sources configured."
    names={"h.j":settings.get("primary_label") or ("主账户" if zh else "Primary account"),
           "h.l":settings.get("secondary_label") or ("第二账户" if zh else "Second account"),
           "h.g":"华润燃气" if zh else "CRC Gas"}
    lines=[]
    for r in reports:
        status=STATUS.get(r.status,("核验结果未知","Unknown verification result"))[i]
        lines.append(names.get(r.role,"未知账户" if zh else "Unknown account")+" · "+status)
        for p in r.parts:
            name=PART.get(p.part,("记录","Records"))[i]
            lines.append(f"{name}：{p.source_rows} 条；重复账期 {p.source_duplicate_periods}；无效记录 {p.source_invalid_rows}" if zh else
                         f"{name}: {p.source_rows} records; duplicate periods {p.source_duplicate_periods}; invalid rows {p.source_invalid_rows}")
        if r.status=="source_ready":
            lines.append("仅核验数据源可用性及记录质量，不代表历史覆盖完整。" if zh else "Source health and record quality only; not proof of complete historical coverage.")
        lines.append("")
    return "\n".join(lines).rstrip()
