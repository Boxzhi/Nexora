// Nexora v1.0.0-rc.5 — independent read-only scene traversal.
(async()=>{
 const hass=document.querySelector('home-assistant')?.hass;
 if(!hass)throw Error('找不到 HA 前端');
 if(window.__nexoraRC5Running)throw Error('验收已经运行');
 window.__nexoraRC5Running=true;window.__nexoraRC5Stop=false;
 const report=window.__nexoraRC5Report={version_expected:'1.0.0-rc.5',version_actual:null,version_verified:false,requests:0,rows:[],natural:[],aliases:[],alias_skipped:[],errors:[],skipped_custom_roots:[],complete:false,execution_passed:false,visibility_review_required:true,manual_value_review_required:true};
 const modules=['水电气','灯光','家电','全屋状态'],baseline=[65,37,24,24];
 const footer='回复数字选择，help 返回主菜单，exit 退出菜单。';
 const menu=s=>s.trimEnd().endsWith(footer);
 const choices=s=>[...s.matchAll(/^([1-9]|1[0-9]|20)\.\s+(.+)$/gm)].map(m=>({n:m[1],label:m[2].trim()}));
 const rootLabels=new Map([['⚡ 水电气','水电气'],['💡 灯光','灯光'],['🤖 家电','家电'],['🏠 全屋状态','全屋状态'],...modules.map(m=>[m,m])]);
 const moduleName=s=>rootLabels.get(s.replace(/\uFE0F/g,'').trim());
 function scenePhrase(path){
  const parts=path.split(' / ');
  const root=moduleName(parts[0]);
  if(!root)throw Error('未知根菜单：'+parts[0]);
  return [root,...parts.slice(1)].join(' · ');
 }
 const parameter=s=>/^请输入/.test(s);
 function partialAnnualScene(s){
  const m=s.match(/^[^。；\n]{1,80} · \d{4}年度账单累计\n\n(用电量|用水量|用气量)：\d+(?:\.\d+)?(度|吨|立方米)\n(电费|水费|燃气费)：\d+(?:\.\d+)?元\n\n（[1-9]\d*期有效账单；(?:本月暂无账单|缺失或异常月份：[^。；（）\n]+，仅为已知账单合计(?:；本月暂无账单)?)）$/);
  if(!m)return false;
  const pair={用电量:['度','电费'],用水量:['吨','水费'],用气量:['立方米','燃气费']}[m[1]];
  return pair[0]===m[2]&&pair[1]===m[3];
 }
 function classify(r){
  const s=r.speech.trim().replace(/\n仅反映当前可用的已绑定数据；未配置或不可用的项目不代表正常。$/,'');
  if(!s||r.type!=='action_done'||menu(s)||parameter(s)||/^(?:输入无效|无效选项|无效数字路径|当前没有有效菜单|该查询(?:已|当前)?不可用|该查询目标已变化|该问句与已安装意图库不匹配|查询参数与已安装意图库不一致|本地严格识别不可用|只读查询配置不可用|本地查询暂时失败|备用对话代理配置错误|会话已更新|该分类暂无已配置)/.test(s)||/对话暂时不可用|AI.{0,12}(?:不可用|失败|超时)|内置(?:(?:水电气|灯光|家电|全屋状态)(?:映射不可用|映射已更新)|(?:水电气|灯光|家电|全屋状态)?(?:查询暂时失败|查询超时))|独立查询配置暂不可用|查询(?:配置|会话或设备绑定)已更新|查询会话已更新|查询未完成|部分查询失败|部分失败|执行失败|查询失败|查询超时/.test(s))return 'error';
  // A verified washer-off limitation is not a supplier/sensor data gap.
  // Restrict this exception to the whole reply; mixed gaps keep priority.
  if(/^(?:海尔洗衣机 · [^\n]+\n\n)?(?:海尔洗衣机)?已关机，无法确认当前数据。$/.test(s.trim()))return 'state_limit';
  // A shutdown limitation with three valid lifetime counters is not an
  // independent data gap. Require the complete, exact known reply contract.
  if(/^海尔洗衣机 · 用水用电统计\n\n已关机，无法确认当前数据。\n设备报告累计用水：\d+(?:\.\d+)?升。\n设备报告累计用电：\d+(?:\.\d+)?度。\n设备报告累计洗涤周期：\d+次。$/.test(s.trim()))return 'partial_state_limit';
  // Only a complete numeric contract may be called partial data; mixed
  // independent gaps and stale cache notices keep their gap classification.
  if(/年度(?:水费|燃气费)?账单累计\n\n(?:用电量|用水量|用气量)：[^\n]+\n(?:电费|水费|燃气费)：[^\n]+\n\n(?:已统计\d+期账单，(?:\d+月|本月)账单未出|仅合计\d+期有效账单\n缺失或异常：[^\n]+)$/.test(s)||partialAnnualScene(s)||/^[^。；\n]{1,80}\d{4}年账单累计(?:用电量|电费|用水量|水费|用气量|燃气费)：-?\d+(?:\.\d+)?(?:度|元|吨|立方米)（[1-9]\d*期有效账单；(?:本月暂无账单|缺失或异常月份：[^。；\n]+，仅为已知账单合计(?:；本月暂无账单)?)）。$/.test(s)||
     /^[^。；\n]{1,80}\d{4}年\d{1,2}月(?:日均)?用电量：\d+(?:\.\d+)?度（截至\d{4}-\d{2}-\d{2}，[1-9]\d*天有效记录，缺失或异常[1-9]\d*天，仅按已知记录统计）。$/.test(s))return 'partial_data';
  if(/^(?:海尔洗衣机：已关机\n(?:洗涤参数暂不可用|筒门及锁状态暂无法确认|洗涤剂、柔顺剂余量暂无法确认|关机时无法确认故障状态))$/.test(s))return 'state_limit';
  if(/^海尔洗衣机用水用电统计\n\n已关机，本次周期数据暂不可用\n\n设备累计用水：\d+(?:\.\d+)?升\n设备累计用电：\d+(?:\.\d+)?度\n累计洗涤周期：\d+次$/.test(s))return 'partial_state_limit';
  if(/暂无数据|账单未出|暂不可用|状态均未知|欠费情况暂无法确认|暂无有效每日记录|暂无该日有效记录|历史数据源暂不可用|数据不可用|数据尚未获取|数据不足|暂无.{0,8}(账单|数据)|缺失|超出.{0,12}(范围|覆盖)|状态未知|状态无法确认|未提供|无法确认|历史数据缓存尚未就绪|缓存非最新|重复记录/.test(s))return 'data_gap';
  if(/不支持|未配置/.test(s))return 'capability_limit';
  if(/(?:关机|已关闭).*(?:无法|不判断|无当前运行参数|可能未实时刷新)/s.test(s))return 'state_limit';
  if(/暂未检测到不可用灯具|未检测到异常|未发现异常|无欠费|未检测到浸水|未达到更换提醒阈值|未报告故障/.test(s))return 'normal_negative';
  if(/无法|不可用|尚未|异常/.test(s))return 'review';
  return 'reply_received';
 }
 // Reply quality and execution provenance are independent. Never use
 // action_done, response text or elapsed time as a Native route proof.
 function verifyRoute(r,expected='native'){
  const e=r.evidence;
  if(!e||e.schema!==1||e.mode!=='independent_native'||!Array.isArray(e.capabilities))return 'unverified';
  if(e.route!==expected)return 'wrong_route';
  if(expected==='native'&&(!e.capabilities.length||!e.capabilities.every(c=>c&&typeof c.id==='string'&&/^(?:utility|lights|appliance|home)\./.test(c.id)&&c.status==='completed')))return 'unverified';
  if(expected==='local_reply'&&e.capabilities.length!==0)return 'unverified';
  return 'verified';
 }
 const ids=r=>r.evidence.capabilities.map(c=>c.id); // Preserve execution order, not just membership.
 const sameCaps=(a,b)=>verifyRoute(a)==='verified'&&verifyRoute(b)==='verified'&&JSON.stringify(ids(a))===JSON.stringify(ids(b));
 let agent,cid;
 async function call(text,cleanup=false){
  if(!cleanup&&window.__nexoraRC5Stop)throw Error('用户停止');
  if(!cleanup&&++report.requests>3000)throw Error('超过请求上限');
  const start=performance.now(),r=await hass.callWS({type:'conversation/process',text,conversation_id:cid,agent_id:agent.id,language:'zh-CN'});
  if(r.conversation_id!==cid)throw Error('会话 ID 不一致');
  const plain=r.response?.speech?.plain;
  return {speech:plain?.speech||'',type:r.response?.response_type,
          evidence:Object.keys(r.response?.speech||{}).length===1?plain?.extra_data?.nexora_execution:null,
          elapsed_ms:Math.round(performance.now()-start)};
 }
 function requireLocal(r,where){if(r.type!=='action_done'||verifyRoute(r,'local_reply')!=='verified')throw Error('本地交互证据异常：'+where);return r;}
 function requireMenu(r,where){requireLocal(r,where);if(!menu(r.speech))throw Error('菜单导航失败：'+where);return r.speech;}
 function requireExit(r){requireLocal(r,'exit');if(!r.speech.includes('已退出'))throw Error('退出无有效回复');}
 try{
  const manifest=await hass.callWS({type:'manifest/get',integration:'nexora'});
  report.version_actual=manifest?.version??null;
  report.version_verified=report.version_actual===report.version_expected;
  if(!report.version_verified)throw Error('安装版本不匹配：'+report.version_actual);
  const list=await hass.callWS({type:'conversation/agent/list'}),agents=(list.agents||[]).filter(a=>a.name==='Nexora');
  if(agents.length!==1)throw Error('未找到唯一 Nexora Agent');
  agent=agents[0];cid='nexora-rc5:'+crypto.randomUUID();
  const root=requireMenu(await call('help'),'主菜单');
  if(root.includes('发送 detail 查看完整菜单'))throw Error('仍为旧版双菜单，请核实安装版本');
  report.menu_preflight_passed=true;
  const dt=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:hass.config?.time_zone||'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(x=>[x.type,x.value]));
  const inputs={'日期（YYYY-MM-DD）':dt.year+'-'+dt.month+'-'+dt.day,'年月（YYYY-MM）':dt.year+'-01','月日（MM-DD）':'01-01','月份（1–12）':'1','年份（2000–2099）':String(Number(dt.year)-1)};
  report.parameters=inputs;
  async function walk(initial,path=[],depth=0){
   if(depth>15)throw Error('菜单深度异常');
   let s=initial,page=0;const seen=new Set();
   while(true){
    if(seen.has(s)||page>=30)throw Error('分页循环：'+path.join(' / '));seen.add(s);
    const entries=choices(s);if(!entries.length&&depth>0)throw Error('空子菜单');
    for(const x of entries){
     if(depth===0&&!moduleName(x.label)){report.skipped_custom_roots.push(x.label);continue;}
     const p=[...path,x.label];let r=await call(x.n),input=null;
     if(r.type!=='error'&&menu(r.speech)){
      await walk(requireMenu(r,p.join(' / ')),p,depth+1);
      let restored=requireMenu(await call('0'),p.join(' / '));
      for(let i=0;i<page;i++)restored=requireMenu(await call('99'),p.join(' / '));
      if(restored!==s)throw Error('菜单数字映射变化：'+p.join(' / '));
      continue;
     }
     if(r.type!=='error'&&parameter(r.speech)){
      requireLocal(r,'参数提示');
      const entry=Object.entries(inputs).find(([k])=>r.speech.includes(k));
      if(!entry)throw Error('未知参数提示：'+r.speech);
      input=entry[1];r=await call(input);
     }
     const status=classify(r);
     report.rows.push({module:moduleName(p[0]),path:p.join(' / '),parameter:input,status,route_verification:verifyRoute(r),...r});
     if(report.rows.length%20===0)console.log('[Nexora 验收进度]',report.rows.length);
     if(status==='error'||verifyRoute(r)!=='verified')throw Error('查询路由或执行证据异常：'+p.join(' / '));
    }
    if(!/^99\. 下一页$/m.test(s))break;
    s=requireMenu(await call('99'),path.join(' / '));page++;
   }
  }
  await walk(root);
  // Reuse the exact registered scene path, and compare actual dispatch IDs.
  // Live readings may change between requests; do not require equal text.
  for(const row of report.rows){
   requireExit(await call('exit'));
   const phrase=scenePhrase(row.path);
   let r=await call(phrase),input=null;
   if(parameter(r.speech)&&row.parameter!==null){requireLocal(r,'自然语言参数提示');input=row.parameter;r=await call(input);}
   const status=classify(r),route_verification=verifyRoute(r);
   report.natural.push({path:row.path,phrase,parameter:input,status,route_verification,
    same_capabilities:sameCaps(row,r),parameter_matched:input===row.parameter,...r});
   if(status==='error'||route_verification!=='verified'||!sameCaps(row,r)||input!==row.parameter)throw Error('自然语言执行证据或参数不一致：'+row.path);
   if(report.natural.length%20===0)console.log('[Nexora 自然语言验收进度]',report.natural.length);
  }
  // Alpha.6 leak regressions: use visible capability evidence and reviewed
  // menu labels, never hard-code a household's names or account numbers.
  const period=dt.year+'年1月';
  const cases=[
   ['utility.electric.j.history.h_month_cost.h_month_cost_explicit',null],
   ['utility.electric.l.history.h_month_cost.h_month_cost_explicit',null],
   ['utility.gas.history.h_month_cost.h_month_cost_explicit',period+'燃气费'],
   ['utility.water.history.history_cost.history_cost_year',period+'水费'],
  ];
  for(const [cap,fixed] of cases){
   const source=report.rows.find(r=>verifyRoute(r)==='verified'&&ids(r).includes(cap));
   const account=source?.path.split(' / ')[2];
   if(!source||(!fixed&&!account)){report.alias_skipped.push({capability:cap,reason:'visible_route_not_verified'});continue;}
   const phrase=fixed||account+period+'电费';
   requireExit(await call('exit'));
   const r=await call(phrase),status=classify(r),route_verification=verifyRoute(r);
   report.aliases.push({phrase,expected_capability:cap,status,route_verification,
    capability_matched:route_verification==='verified'&&ids(r).length===1&&ids(r)[0]===cap,...r});
   if(status==='error'||!report.aliases[report.aliases.length-1].capability_matched)throw Error('别名执行证据不一致：'+cap);
  }
  report.complete=true;
 }catch(e){report.errors.push(e.message||String(e));}
 finally{
  if(agent&&cid){try{requireExit(await call('exit',true));}catch(e){report.errors.push('退出清理：'+e.message);}}
  report.visible=report.rows.length;report.unique_paths=new Set(report.rows.map(r=>r.path)).size;
  report.modules=Object.fromEntries(modules.map((m,i)=>[m,{baseline:baseline[i],visible:report.rows.filter(r=>r.module===m).length}]));
  report.status_counts=Object.fromEntries([...new Set(report.rows.map(r=>r.status))].map(s=>[s,report.rows.filter(r=>r.status===s).length]));
  report.reply_execution_passed=report.complete&&report.menu_preflight_passed&&!report.errors.length&&report.visible>0&&report.unique_paths===report.visible&&!report.status_counts.error&&Object.values(report.modules).every(m=>m.visible<=m.baseline);
  report.native_route_verified=report.visible>0&&report.rows.every(r=>r.route_verification==='verified');
  report.natural_route_verified=report.natural.length===report.visible&&report.natural.every(r=>r.status!=='error'&&r.same_capabilities&&r.parameter_matched);
  report.aliases_passed=report.aliases.length>0&&report.aliases.every(r=>r.status!=='error'&&r.capability_matched);
  report.alias_review_required=report.alias_skipped.length>0;
  report.execution_passed=report.version_verified&&report.reply_execution_passed&&report.native_route_verified&&report.natural_route_verified&&report.aliases.every(r=>r.status!=='error'&&r.capability_matched);
  report.full_alias_coverage=report.aliases.length===4&&report.aliases_passed;
  // Actual values and hidden/skipped capabilities remain separate manual
  // checks even when the installed manifest and route evidence pass.
  report.visibility_review_required=Object.values(report.modules).some(m=>m.visible!==m.baseline)||report.skipped_custom_roots.length>0;
  window.__nexoraRC5Running=false;
  console.log('========== Nexora v1.0.0-rc.5 全量场景只读验收 ==========');console.log(JSON.stringify(report,null,2));
 }
})();
