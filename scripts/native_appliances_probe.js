// Nexora v1.0.0-alpha.2 — read-only appliances scene verification.
(async()=>{
 const hass=document.querySelector('home-assistant')?.hass;
 if(!hass)throw Error('找不到 HA 前端');
 if(window.__nexoraAppliancesRunning)throw Error('验收已运行');
 window.__nexoraAppliancesRunning=true;
 const report=window.__nexoraAppliancesReport={version_expected:'1.0.0-alpha.2',mode_label:window.__nexoraAppliancesMode||'unspecified',rows:[],natural:[],errors:[],requests:0,passed:false,backend_diagnostics_required:true,manual_value_review_required:true};
 const footer='回复数字选择，help 返回主菜单，exit 退出菜单。';
 const menu=s=>s.trimEnd().endsWith(footer);
 const choices=s=>[...s.matchAll(/^([1-9]|1[0-9]|20)\.\s+(.+)$/gm)].map(m=>({n:m[1],label:m[2].trim()}));
 let agent,cid;
 async function ask(text,cleanup=false){
  if(!cleanup&&++report.requests>300)throw Error('请求上限');
  const start=performance.now(),r=await hass.callWS({type:'conversation/process',text,conversation_id:cid,agent_id:agent.id,language:'zh-CN'});
  if(r.conversation_id!==cid)throw Error('会话 ID 不一致');
  return {speech:r.response?.speech?.plain?.speech||'',type:r.response?.response_type,elapsed_ms:Math.round(performance.now()-start)};
 }
 function requireMenu(r){if(r.type!=='action_done'||!menu(r.speech))throw Error('菜单导航失败：'+r.speech);return r.speech;}
 function usable(r){return r.type==='action_done'&&!!r.speech&&!menu(r.speech)&&!/^请输入|^输入无效|^无效|^当前没有有效菜单|^该查询|^本地查询|^内置家电(?:映射不可用|查询暂时失败|查询不可用|查询超时)/.test(r.speech)&&!/查询未完成|部分查询失败|查询失败|查询超时|AI.{0,12}(?:失败|超时|不可用)/.test(r.speech);}
 async function walk(s,path,depth=0){
  if(depth>10)throw Error('菜单深度异常');
  let page=0;const seen=new Set();
  while(true){
   if(seen.has(s)||page>=20)throw Error('分页循环');
   seen.add(s);
   for(const x of choices(s)){
    const p=[...path,x.label],r=await ask(x.n);
    if(menu(r.speech)){
     await walk(requireMenu(r),p,depth+1);
     let back=requireMenu(await ask('0'));
     for(let i=0;i<page;i++)back=requireMenu(await ask('99'));
     if(back!==s)throw Error('菜单路径变化：'+p.join(' / '));
    }else{
     report.rows.push({path:p.join(' / '),passed:usable(r),...r});
     if(!usable(r))throw Error('家电场景失败：'+p.join(' / '));
    }
   }
   if(!/^99\. 下一页$/m.test(s))break;
   s=requireMenu(await ask('99'));page++;
  }
 }
 try{
  const list=await hass.callWS({type:'conversation/agent/list'}),agents=(list.agents||[]).filter(a=>a.name==='Nexora');
  if(agents.length!==1)throw Error('未找到唯一 Nexora Agent');
  agent=agents[0];cid='nexora-v100-appliances:'+crypto.randomUUID();
  const root=requireMenu(await ask('help')),appliance=choices(root).filter(x=>x.label==='家电'||x.label.endsWith(' 家电'));
  if(appliance.length!==1)throw Error('未找到家电菜单');
  await walk(requireMenu(await ask(appliance[0].n)),['家电']);
  for(const text of ["洗衣机现在状态如何","洗衣机累计用电量","主卧空调设定温度是多少","浴霸现在状态如何","晾衣机当前位置是多少","餐厅风扇现在状态如何","净水器滤芯还剩多少"]){
   await ask('exit');const r=await ask(text);report.natural.push({text,passed:usable(r),...r});
  }
  report.unique_paths=new Set(report.rows.map(r=>r.path)).size;
  report.passed=report.rows.length===24&&report.unique_paths===24&&report.rows.every(r=>r.passed)&&report.natural.length===7&&report.natural.every(r=>r.passed);
 }catch(e){report.errors.push(e.message||String(e));}
 finally{
  if(agent&&cid)try{await ask('exit',true);}catch(e){report.errors.push(e.message||String(e));}
  if(report.errors.length)report.passed=false;
  window.__nexoraAppliancesRunning=false;
  console.log('========== Nexora Alpha 家电专项验收 ==========');console.log(JSON.stringify(report,null,2));
 }
})();
