// Nexora v1.0.0-rc.3 — read-only overview format/route acceptance.
(async()=>{
 const version='1.0.0-rc.3';
 const headings=['👨‍👩‍👧‍👦 家庭成员（Wi-Fi）','🔒 门锁及开合状态','💡 灯光','🤖 家电','🌡️ 室内环境','🛡️ 安全及异常'];
 const capabilities=['home.overview.overview_all','home.overview.apps_on_all'];
 function verifyOverview(s){
  if(typeof s!=='string')return false;
  const chunks=s.trim().split('\n\n');
  if(chunks[0]!=='全屋概况'||![6,7].includes(chunks.length))return false;
  const sections=chunks.slice(1).map(c=>c.split('\n'));
  if(!sections.every((lines,i)=>lines[0]===headings[i]&&lines.length>1&&lines.slice(1).every(x=>x.trim())))return false;
  const family=sections[0].slice(1);
  if(!family.every(x=>/^(已连接|未连接|状态未知|未配置)：.+$/.test(x)))return false;
  const access=sections[1].slice(1);
  if(!['门锁状态：','主卧窗帘：','次卧窗帘：','客餐厅窗帘：','马桶盖：'].every(p=>access.filter(l=>l.startsWith(p)).length===1))return false;
  if(sections[3].join('\n').includes('燃气热水器'))return false;
  if(/以上为家庭 Wi-Fi 连接状态|仅供参考|不代表当前状态|暂未确认到异常|未监测：|洗衣机关机时不判断故障|仅反映当前可用的已绑定数据/.test(s))return false;
  if(access.includes('门锁状态：未知')&&!(sections[5]||[]).some(l=>l.startsWith('无法确认：')&&l.includes('入户门锁')))return false;
  return true;
 }
 // Pure helper extraction marker for regression tests.
 const hass=document.querySelector('home-assistant')?.hass;
 if(!hass)throw Error('找不到 HA 前端');
 if(window.__nexoraRC3OverviewRunning)throw Error('概况专项验收已运行');
 window.__nexoraRC3OverviewRunning=true;
 const report=window.__nexoraRC3OverviewReport={version_expected:version,version_actual:null,version_verified:false,rows:[],errors:[],complete:false,passed:false,manual_value_review_required:true};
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
  const shape_verified=verifyOverview(r.speech);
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
  agent=agents[0];cid='nexora-rc3-overview:'+crypto.randomUUID();
  const root=await call('help','local_reply',[]);
  const home=await call(choice(root.speech,'🏠 全屋状态'),'local_reply',[]);
  await overview(choice(home.speech,'全屋概况'),'numeric');
  await exit();
  await overview('全屋状态 · 全屋概况','full_path');
  await exit();
  await overview('全屋概况','natural');
  report.complete=true;
 }catch(e){report.errors.push(e.message||String(e));}
 finally{
  if(agent&&cid){try{await exit();report.cleanup_passed=true;}catch(e){report.errors.push('退出清理：'+e.message);}}
  report.passed=report.version_verified&&report.complete&&report.rows.length===3&&report.rows.every(r=>r.shape_verified)&&report.cleanup_passed===true&&report.errors.length===0;
  window.__nexoraRC3OverviewRunning=false;
  console.log('========== Nexora RC.3 全屋概况专项验收 ==========');
  console.log(JSON.stringify(report,null,2));
 }
})();
