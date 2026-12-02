"""Localized count-only history verification display; no audit semantics change."""
STATUS={
    "source_ready":("数据源可用","Source ready"),
    "source_error":("数据源读取失败","Source read failed"),
    "source_invalid":("存在无效记录","Invalid source records"),
    "source_duplicates":("存在重复账期","Duplicate source periods"),
    "source_empty_or_partial":("数据为空或不完整","Source empty or partial"),
    "source_unconfigured":("未配置数据源","Source not configured"),
    "cache_unavailable":("旧缓存不可用，无法比较","Old cache unavailable for comparison"),
    "cache_changed_during_read":("读取期间旧缓存发生变化","Old cache changed during read"),
    "invalid_snapshot":("旧缓存或数据源格式异常","Invalid snapshot"),
    "cache_only_records":("旧缓存存在独有记录","Cache-only records"),
    "changed_records":("相同账期的记录存在差异","Records differ for matching periods"),
    "source_extended":("数据源包含新增记录","Source has additional records"),
    "equal_with_invalid_rows":("记录一致但含无效值","Equal with invalid records"),
    "equal_with_duplicates":("记录一致但含重复账期","Equal with duplicate periods"),
    "empty_or_partial":("记录为空或不完整","Empty or partial records"),
    "equal":("新旧记录一致","Old and direct records match"),
}
CACHE={"ready":("可用","Ready"),"stale":("过期","Stale"),"missing":("不存在","Missing"),
       "unavailable":("不可用","Unavailable"),"unknown":("未知","Unknown"),"error":("错误","Error")}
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
        cache=CACHE.get(r.cache_state,("未知","Unknown"))[i]
        lines.append(names.get(r.role,"未知账户" if zh else "Unknown account")+" · "+status)
        lines.append(("旧缓存：" if zh else "Old cache: ")+cache)
        direct=r.status in ("source_ready","source_invalid","source_duplicates","source_empty_or_partial")
        for p in r.parts:
            name=PART.get(p.part,("记录","Records"))[i]
            if direct:
                lines.append(f"{name}：{p.source_rows} 条；重复账期 {p.source_duplicate_periods}；无效记录 {p.source_invalid_rows}" if zh else
                             f"{name}: {p.source_rows} records; duplicate periods {p.source_duplicate_periods}; invalid rows {p.source_invalid_rows}")
            else:
                lines.append(f"{name}：旧 {p.cache_rows} 条 / 新 {p.source_rows} 条；旧独有 {p.cache_only_rows}；新独有 {p.source_only_rows}；变化账期 {p.changed_periods}；重复账期 {p.cache_duplicate_periods}/{p.source_duplicate_periods}；无效记录 {p.cache_invalid_rows}/{p.source_invalid_rows}" if zh else
                             f"{name}: old {p.cache_rows} / direct {p.source_rows}; old-only {p.cache_only_rows}; direct-only {p.source_only_rows}; changed periods {p.changed_periods}; duplicate periods {p.cache_duplicate_periods}/{p.source_duplicate_periods}; invalid rows {p.cache_invalid_rows}/{p.source_invalid_rows}")
        if r.status=="source_ready":
            lines.append("仅核验数据源，未证明新旧记录一致或历史覆盖完整。" if zh else "Source health only; not proof of cache parity or complete historical coverage.")
        lines.append("")
    return "\n".join(lines).rstrip()
