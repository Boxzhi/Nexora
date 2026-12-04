// Nexora v1.0.0-rc.6 — read-only overview format/route acceptance.
(async()=>{
 const version='1.0.0-rc.6';
 const headings=['👨‍👩‍👧‍👦 家庭成员（Wi-Fi）','🔒 入户门锁','🪟 开合状态','💡 灯光','🤖 家电','🌡️ 室内环境','🛡️ 安全及异常'];
 const capabilities=['home.overview.overview_all','home.overview.apps_on_all'];
 const members=['爸爸','妈妈','爷爷','奶奶'];
 function verifyMember(line,name,standalone=false){
  if(typeof line!=='string'||!line.startsWith(name+'：'))return false;
  const value=line.slice(name.length+1);
  if(value==='未配置'||value==='状态未知')return true;
  const suffix=standalone?'家庭 Wi-Fi':'';
  const m=/^(已连接|未连接)(家庭 Wi-Fi)?(?:（((?:今日|昨日|(?:\d{4}-)?\d{2}-\d{2}) (?:[01]\d|2[0-3]):[0-5]\d)）)?$/.exec(value);
  return !!m&&(m[2]||'')===suffix;
 }
 function verifyMembers(lines){return lines.length===members.length&&lines.every((line,i)=>verifyMember(line,members[i]));}
 function verifyFamily(s){return typeof s==='string'&&s.startsWith('家庭成员（Wi-Fi）\n\n')&&verifyMembers(s.slice('家庭成员（Wi-Fi）\n\n'.length).split('\n'));}
 function verifyOverview(s,names=['主卧窗帘','次卧窗帘','客餐厅窗帘']){
  if(!Array.isArray(names)||names.length!==3||new Set(names).size!==3||names.some(n=>typeof n!=='string'||!n.trim()||/[:：\r\n]/.test(n)||['入户门状态','马桶盖','最近记录'].includes(n)))return false;
  if(typeof s!=='string')return false;
  const chunks=s.trim().split('\n\n');
  if(chunks[0]!=='全屋概况')return false;
  const sections=chunks.slice(1).map(c=>c.split('\n'));
  const labels=sections.map(lines=>lines[0]);
  const expected=headings.filter((h,i)=>i!==4&&i!==6||labels.includes(h));
  if(JSON.stringify(labels)!==JSON.stringify(expected)||!sections.every(lines=>lines.length>1&&lines.slice(1).every(x=>x.trim())))return false;
  const by=Object.fromEntries(sections.map(lines=>[lines[0],lines.slice(1)]));
  if(!verifyMembers(by[headings[0]]))return false;
  const lock=by[headings[1]],access=by[headings[2]],apps=by[headings[4]],safety=by[headings[6]]||[];
  if(!/^入户门状态：(已上锁|已开锁|门未关|门虚掩|未知)$/.test(lock[0])||lock.length>2||lock.length===2&&(lock[0]!=='入户门状态：未知'||!/^最近记录：(上锁|开锁)$/.test(lock[1])))return false;
  if(access.length!==names.length+1||!names.every((n,i)=>access[i].startsWith(n+'：'))||!/^马桶盖：(已打开|已合上|状态未知)$/.test(access[access.length-1]))return false;
  if(apps&&(!apps.some(l=>/^(洗衣机|主卧空调|次卧空调|浴霸|餐厅风扇|晾衣机|净水器)：/.test(l))||apps.some(l=>/燃气热水器|暂无家电运行|暂未确认有家电运行/.test(l))))return false;
  if(/以上为家庭 Wi-Fi 连接状态|仅供参考|不代表当前状态|暂未确认到异常|未监测：|洗衣机关机时不判断故障|仅反映当前可用的已绑定数据|暂无家电运行|暂未确认有家电运行/.test(s))return false;
  if(lock[0]==='入户门状态：未知'&&!safety.some(l=>l.startsWith('无法确认：')&&l.includes('入户门锁')))return false;
  return true;
 }
 // Pure helper extraction marker for regression tests.
 const hass=document.querySelector('home-assistant')?.hass;
 if(!hass)throw Error('找不到 HA 前端');
 if(window.__nexoraRC6OverviewRunning)throw Error('概况专项验收已运行');
 window.__nexoraRC6OverviewRunning=true;
 const names=window.__nexoraRC6OverviewOptions?.curtainNames??['主卧窗帘','次卧窗帘','客餐厅窗帘'];
 const report=window.__nexoraRC6OverviewReport={version_expected:version,version_actual:null,version_verified:false,rows:[],errors:[],complete:false,passed:false,manual_value_review_required:true};
 let agent,cid;
 async function call(text,route,expected){
  const start=performance.now(),r=await hass.callWS({type:'conversation/process',text,agent_id:agent.id,conversation_id:cid,language:'zh-CN'});
  const plain=r.response?.speech?.plain,e=plain?.extra_data?.nexora_execution,c=e?.capabilities;
  const valid=r.conversation_id===cid&&r.response?.response_type==='action_done'&&Object.keys(r.response?.speech||{}).length===1&&
   e?.schema===1&&e.mode==='independent_native'&&e.route===route&&Array.isArray(c)&&
   c.every(x=>x.status==='completed')&&JSON.stringify(c.map(x=>x.id))===JSON.stringify(expected)&&typeof plain?.speech==='string'&&!!plain.speech.trim();
  if(!valid)throw Error('执行证据不一致：'+text);
  return {query:text,speech:plain.speech,evidence:e,elapsed_ms:Math.round(performance.now()-start)};
 }
 async function exit(){
  const r=await call('exit','local_reply',[]);
  if(!r.speech.includes('已退出'))throw Error('会话清理失败');
 }
 function choice(s,label){
  const rows=[...s.matchAll(/^([1-9]|1[0-9]|20)\.\s+(.+)$/gm)].filter(m=>m[2].trim().replace(/\uFE0F/g,'')===label.replace(/\uFE0F/g,''));
  if(rows.length!==1)throw Error('菜单入口不唯一：'+label);
  return rows[0][1];
 }
 async function overview(text,kind){
  const r=await call(text,'native',capabilities);
  const shape_verified=verifyOverview(r.speech,names);
  report.rows.push({kind,shape_verified,...r});
  if(!shape_verified)throw Error('概况文案结构不符合规范：'+kind);
 }
 try{
  const m=await hass.callWS({type:'manifest/get',integration:'nexora'});
  report.version_actual=m?.version??null;
  report.version_verified=report.version_actual===version;
  if(!report.version_verified)throw Error('安装版本不匹配');
  const list=await hass.callWS({type:'conversation/agent/list'}),agents=(list.agents||[]).filter(a=>a.name==='Nexora');
  if(agents.length!==1)throw Error('未找到唯一 Nexora Agent');
  agent=agents[0];cid='nexora-rc6-overview:'+crypto.randomUUID();
  const root=await call('help','local_reply',[]);
  const home=await call(choice(root.speech,'🏠 全屋状态'),'local_reply',[]);
  await overview(choice(home.speech,'全屋概况'),'numeric');
  await exit();
  await overview('全屋状态 · 全屋概况','full_path');
  await exit();
  await overview('全屋概况','natural');
   await exit();
  const lid=await call('马桶盖状态','native',['home.devices.lid_all']);
  report.lid={...lid,shape_verified:/^马桶盖：(已打开|已合上|状态未知)$/.test(lid.speech)};
  if(!report.lid.shape_verified)throw Error('马桶盖独立查询文案不符合规范');
  report.lid.overview_samples=report.rows.map(r=>r.speech.split('\n').find(l=>l.startsWith('马桶盖：')));
  report.lid.samples_equal=report.lid.overview_samples.every(v=>v===lid.speech);
  // A real lid can move during sequential read-only queries. Do not misclassify
  // a live state change as a deterministic parser failure.
  await exit();
  const family=await call('家庭成员','native',['home.family.family_all']);
  report.family={...family,shape_verified:verifyFamily(family.speech)};
  if(!report.family.shape_verified)throw Error('家庭成员文案不符合规范');
  await exit();
  // Only test individual queries for configured members; an unconfigured
  // member is deliberately hidden. Do not presume physical presence.
  report.members=[];report.skipped_members=[];
  const keys=['father','mother','grandfather','grandmother'];
  for(let i=0;i<members.length;i++){
   const name=members[i],line=family.speech.split('\n').find(l=>l.startsWith(name+'：'));
   if(line===name+'：未配置'){report.skipped_members.push(name);continue;}
   const r=await call(name+'在家吗','native',['home.family.person_'+keys[i]]);
   const shape_verified=verifyMember(r.speech,name,true);
   report.members.push({name,shape_verified,...r});
   if(!shape_verified)throw Error('单成员文案不符合规范：'+name);
   await exit();
  }
  report.complete=true;
 }catch(e){report.errors.push(e.message||String(e));}
 finally{
  if(agent&&cid){try{await exit();report.cleanup_passed=true;}catch(e){report.errors.push('退出清理：'+e.message);}}
  report.passed=report.version_verified&&report.complete&&report.rows.length===3&&report.rows.every(r=>r.shape_verified)&&report.lid?.shape_verified===true&&report.family?.shape_verified===true&&report.members?.every(r=>r.shape_verified)&&report.members.length+report.skipped_members.length===members.length&&report.cleanup_passed===true&&report.errors.length===0;
  window.__nexoraRC6OverviewRunning=false;
  console.log('========== Nexora RC.6 全屋概况及家庭成员专项验收 ==========');
  console.log(JSON.stringify(report,null,2));
 }
})();
