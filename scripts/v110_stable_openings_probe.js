// Nexora v1.1.0 Stable — read-only real HA opening acceptance.
(async()=>{
 const version='1.1.0';
 const options=window.__nexoraV110StableOpeningOptions;
 const report=window.__nexoraV110StableOpeningReport={version_expected:version,version_actual:null,version_verified:false,rows:[],errors:[],skipped:[],complete:false,passed:false,manual_value_review_required:true};
 function names(v){
  if(!Array.isArray(v)||v.some(x=>typeof x!=='string'||!x.trim()||/[\r\n：:]/.test(x))||new Set(v).size!==v.length)throw Error('设备名称列表无效');
  return v;
 }
 function rows(s,title,expected,position=false){
  if(typeof s!=='string'||s.includes('位置为设备上报值'))return false;
  const body=title?s.startsWith(title+'\n\n')?s.slice(title.length+2):null:s;
  if(body===null)return false;
  const lines=body.split('\n');
  if(lines.length!==expected.length)return false;
  const actual=[];
  for(const line of lines){
   const i=line.indexOf('：');
   if(i<1)return false;
   actual.push(line.slice(0,i));
   const v=line.slice(i+1);
   const m=/^(已打开|已关闭|已合上|正在打开|正在关闭|状态未知)(?:（(?:(\d+(?:\.\d+)?)%|位置未知|位置(\d+(?:\.\d+)?)%，状态与位置不一致)）)?$/.exec(v);
   if(!m)return false;
   if(m[2]!==undefined){
    const n=Number(m[2]);
    if(n<0||n>100||(!position&&['已打开','已关闭'].includes(m[1])&&[0,100].includes(n)))return false;
   }
   if(m[3]!==undefined&&(Number(m[3])<0||Number(m[3])>100))return false;
   if(position&&['已打开','已关闭','正在打开','正在关闭'].includes(m[1])&&!v.includes('（'))return false;
  }
  return new Set(actual).size===actual.length&&expected.every(n=>actual.includes(n));
 }
 function choice(s,label){
  const m=[...s.matchAll(/^([1-9]|1[0-9]|20)\.\s+(.+)$/gm)].filter(x=>x[2].trim().replace(/\uFE0F/g,'').endsWith(label));
  if(m.length!==1)throw Error('菜单入口不唯一或不存在：'+label);
  return m[0][1];
 }
 // Pure helper extraction marker for tests.
 const hass=document.querySelector('home-assistant')?.hass;
 if(window.__nexoraV110StableOpeningRunning)throw Error('验收正在运行');
 window.__nexoraV110StableOpeningRunning=true;
 let agent,cid;
 async function call(text,route,ids){
  const start=performance.now();
  const result=await hass.callWS({type:'conversation/process',agent_id:agent.id,conversation_id:cid,language:'zh-CN',text});
  const plain=result.response?.speech?.plain,e=plain?.extra_data?.nexora_execution;
  const valid=result.conversation_id===cid&&result.response?.response_type==='action_done'&&e?.schema===1&&e.mode==='independent_native'&&e.route===route&&Array.isArray(e.capabilities)&&e.capabilities.every(c=>c.status==='completed')&&JSON.stringify(e.capabilities.map(c=>c.id))===JSON.stringify(ids)&&typeof plain.speech==='string'&&!!plain.speech.trim();
  if(!valid)throw Error('执行证据不一致：'+text);
  return {query:text,speech:plain.speech,evidence:e,elapsed_ms:Math.round(performance.now()-start)};
 }
 async function check(text,title,expected,ids,position=false){
  const result=await call(text,'native',ids);
  const passed=rows(result.speech,title,expected,position);
  report.rows.push({...result,shape_verified:passed});
  if(!passed)throw Error('回复格式或设备名单不一致：'+text);
  return result.speech;
 }
 try{
  if(!hass)throw Error('找不到 HA 前端');
  if(!options||!Array.isArray(options.curtains)||!Array.isArray(options.windows)||!Array.isArray(options.doors)||!Array.isArray(options.other)||!Array.isArray(options.overview))throw Error('先明确填写实际绑定设备名单，包括未配置类别的空数组');
  const curtains=names(options.curtains),windows=names(options.windows),doors=names(options.doors),other=names(options.other),overview=names(options.overview);
  if(!curtains.length&&!windows.length&&!doors.length&&!other.length)throw Error('至少提供一项已确认开合绑定');
  const all=names([...curtains,...windows,...doors,...other]);
  if(!overview.every(n=>all.includes(n)))throw Error('概况设备必须属于已绑定名单');
  const manifest=await hass.callWS({type:'manifest/get',integration:'nexora'});
  report.version_actual=manifest?.version??null;
  report.version_verified=report.version_actual===version;
  if(!report.version_verified)throw Error('安装版本不匹配');
  const list=await hass.callWS({type:'conversation/agent/list'});
  const agents=(list.agents||[]).filter(a=>a.name==='Nexora');
  if(agents.length!==1)throw Error('未找到唯一 Nexora Agent');
  agent=agents[0];cid=crypto.randomUUID();
  const top=await call('help','local_reply',[]);
  const home=await call(choice(top.speech,'全屋状态'),'local_reply',[]);
  const menu=await call(choice(home.speech,'门锁及开合设备'),'local_reply',[]);
  const aggregates=[
   ['全屋窗帘','全屋窗帘状态','全屋窗帘状态',curtains,'home.access.curtains.curtains_all'],
   ['窗户状态','全屋窗户状态','已监测窗户状态',windows,'home.access.door.windows_all'],
   ['房门状态','房门状态','已监测房门状态',doors,'home.opening.doors'],
   ['其他开合设备','其他开合设备状态','其他开合设备',other,'home.opening.other']
  ];
  for(const [label,query,title,expected,id] of aggregates){
   if(!expected.length){
    if(menu.speech.split('\n').some(line=>/^\d+\.\s/.test(line)&&line.endsWith(label)))throw Error('未配置类别仍显示：'+label);
    report.skipped.push({category:label,reason:'unconfigured'});
    continue;
   }
   await check(choice(menu.speech,label),title,expected,[id]);
   await check(query,title,expected,[id]);
  }
  if(curtains.length){
   const first=curtains[0];
   await check(first+'状态',null,[first],['home.opening.state']);
   await check('百分比呢',null,[first],['home.opening.position'],true);
   await check(first+'开合百分比',null,[first],['home.opening.position'],true);
  }
  for(const name of [...windows,...doors,...other])await check(name+'状态',null,[name],['home.opening.state']);
  const over=await call('全屋概况','native',['home.overview.overview_all','home.overview.apps_on_all']);
  const section=over.speech.split('\n\n').find(s=>s.startsWith('🪟 开合状态\n'));
  const ok=overview.length?!!section&&rows(section.replace('🪟 开合状态\n',''),null,overview):!section;
  report.rows.push({...over,shape_verified:ok});
  if(!ok)throw Error('全屋概况开合名单或格式不一致');
  report.complete=true;
 }catch(e){report.errors.push(String(e.message||e));}
 finally{
  if(agent&&cid){try{const exit=await call('exit','local_reply',[]);if(!exit.speech.includes('已退出'))throw Error('会话未退出');}catch(e){report.errors.push(String(e.message||e));}}
  report.passed=report.complete&&report.errors.length===0;
  window.__nexoraV110StableOpeningRunning=false;
  console.log('========== Nexora v1.1.0 Stable 动态开合验收 ==========');
  console.log(JSON.stringify(report,null,2));
 }
})();
