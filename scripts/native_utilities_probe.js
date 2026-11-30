// Nexora 1.0.0-alpha.4 — utility read-only runtime acceptance, mode label is not a switch.
(async()=>{
 const hass=document.querySelector('home-assistant')?.hass;
 if(!hass)throw Error('找不到 HA 前端');
 if(window.__nexoraUtilitiesRunning)throw Error('验收已运行');
 window.__nexoraUtilitiesRunning=true;
 const report=window.__nexoraUtilitiesReport={version_expected:'1.0.0-alpha.4',mode_label:window.__nexoraUtilitiesMode||'unspecified',started_at:new Date().toISOString(),requests:0,rows:[],natural:[],cross_module:[],errors:[],passed:false,backend_diagnostics_required:true,manual_value_review_required:true};
 const footer='回复数字选择，help 返回主菜单，exit 退出菜单。';
 const menu=s=>s.trimEnd().endsWith(footer);
 const choices=s=>[...s.matchAll(/^([1-9]|1[0-9]|20)\.\s+(.+)$/gm)].map(m=>({n:m[1],label:m[2].trim()}));
 const parameter=s=>/^请输入/.test(s);
 let agent,cid;
 async function call(text,cleanup=false){
  if(!cleanup&&++report.requests>500)throw Error('超过请求上限');
  const start=performance.now(),r=await hass.callWS({type:'conversation/process',text,conversation_id:cid,agent_id:agent.id,language:'zh-CN'});
  if(r.conversation_id!==cid)throw Error('会话 ID 不一致');
  return {speech:r.response?.speech?.plain?.speech||'',response_type:r.response?.response_type,elapsed_ms:Math.round(performance.now()-start)};
 }
 function requireMenu(r){if(r.response_type!=='action_done'||!menu(r.speech))throw Error('菜单导航失败：'+r.speech);return r.speech;}
 function classify(r){
  const s=r.speech.trim();
  if(r.response_type!=='action_done'||!s||menu(s)||parameter(s)||/^(?:输入无效|无效|当前没有有效菜单|该查询|本地查询|本地严格识别|只读查询|该问句|查询参数|查询会话|内置(?:水电气|灯光|家电)(?:映射|查询))/.test(s)||/内置(?:水电气|灯光|家电)(?:映射不可用|映射已更新|查询暂时失败|查询超时)|查询未完成|部分查询失败|部分失败|查询失败|查询超时|执行失败|AI.{0,12}(?:失败|超时|不可用)/.test(s))return 'error';
  if(/数据不可用|暂无.{0,12}(?:账单|数据|记录)|缓存尚未就绪|缓存非最新|数据非最新|数据尚未获取|缺失|重复记录|多条记录|超出.{0,16}(?:范围|覆盖)|暂无法确认|状态无法确认/.test(s))return 'data_gap';
  if(/未配置|不支持/.test(s))return 'capability_limit';
  return 'reply_received';
 }
 try{
  const list=await hass.callWS({type:'conversation/agent/list'}),agents=(list.agents||[]).filter(a=>a.name==='Nexora');
  if(agents.length!==1)throw Error('未找到唯一 Nexora Agent');
  agent=agents[0];cid='nexora-alpha3-utilities:'+crypto.randomUUID();
  const tz=hass.config?.time_zone;if(!tz)throw Error('无法确定 HA 时区');
  const dt=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:tz,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(x=>[x.type,x.value]));
  const inputs={'日期（YYYY-MM-DD）':dt.year+'-'+dt.month+'-'+dt.day,'年月（YYYY-MM）':dt.year+'-01','月日（MM-DD）':'01-01','月份（1–12）':'1','年份（2000–2099）':String(Number(dt.year)-1)};
  report.parameters=inputs;
  const root=requireMenu(await call('help'));
  const utility=choices(root).filter(x=>x.label==='水电气'||x.label.endsWith(' 水电气'));
  if(utility.length!==1)throw Error('未找到水电气菜单');
  async function walk(initial,path,depth=0){
   if(depth>12)throw Error('菜单深度异常');
   let s=initial,page=0;const seen=new Set();
   while(true){
    if(seen.has(s)||page>=20)throw Error('分页循环');seen.add(s);
    const entries=choices(s);if(!entries.length)throw Error('空子菜单');
    for(const x of entries){
     const p=[...path,x.label];let r=await call(x.n),input=null;
     if(menu(r.speech)){
      await walk(requireMenu(r),p,depth+1);
      let back=requireMenu(await call('0'));
      for(let i=0;i<page;i++)back=requireMenu(await call('99'));
      if(back!==s)throw Error('菜单路径变化：'+p.join(' / '));continue;
     }
     if(parameter(r.speech)){
      const match=Object.entries(inputs).find(([k])=>r.speech.includes(k));
      if(!match)throw Error('未知参数提示：'+r.speech);
      input=match[1];r=await call(input);
     }
     const status=classify(r);report.rows.push({path:p.join(' / '),parameter:input,status,...r});
     if(status==='error')throw Error('水电气场景失败：'+p.join(' / '));
    }
    if(!/^99\. 下一页$/m.test(s))break;
    s=requireMenu(await call('99'));page++;
   }
  }
  await walk(requireMenu(await call(utility[0].n)),['水电气']);
  const natural=['所有账户概况','电费余额','电费欠费了吗','最近一天用了多少度电','这个月用了多少度电','上个月电费是多少','燃气费余额','燃气欠费了吗','燃气最近缴费金额','目前处于第几阶梯用气','水费余额是多少','这个月用了多少吨水','燃气历史数据覆盖范围','电历史数据覆盖范围','水历史数据覆盖范围'];
  for(const text of natural){await call('exit');const r=await call(text);report.natural.push({text,status:classify(r),...r});}
  for(const text of ['全屋照明概况','洗衣机现在状态如何','全屋概况']){await call('exit');const r=await call(text);report.cross_module.push({text,status:classify(r),...r});}
  report.unique_paths=new Set(report.rows.map(r=>r.path)).size;
  report.status_counts=Object.fromEntries([...new Set(report.rows.map(r=>r.status))].map(s=>[s,report.rows.filter(r=>r.status===s).length]));
  report.passed=report.rows.length===65&&report.unique_paths===65&&report.natural.length===15&&report.cross_module.length===3&&[...report.rows,...report.natural,...report.cross_module].every(r=>r.status!=='error');
 }catch(e){report.errors.push(e.message||String(e));}
 finally{
  if(agent&&cid)try{const r=await call('exit',true);if(r.response_type!=='action_done'||!r.speech.includes('已退出'))throw Error('退出清理失败');}catch(e){report.errors.push(e.message||String(e));}
  if(report.errors.length)report.passed=false;
  window.__nexoraUtilitiesRunning=false;
  console.log('========== Nexora Alpha.4 水电气专项验收 ==========');console.log(JSON.stringify(report,null,2));
 }
})();
