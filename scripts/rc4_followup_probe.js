// Nexora v1.0.0-rc.4 — read-only live regression probe.
// Set window.__nexoraRC4ProbeOptions before pasting. See release acceptance.
(async()=>{
 const hass=document.querySelector('home-assistant')?.hass;
 if(!hass)throw Error('找不到 HA 前端');
 if(window.__nexoraRC4FollowupRunning)throw Error('专项验收正在运行');
 const opts=window.__nexoraRC4ProbeOptions||{};
 const version='1.0.0-rc.4';
 const report=window.__nexoraRC4FollowupReport={version_expected:version,version_actual:null,version_verified:false,rows:[],errors:[],complete:false,passed:false,manual_value_review_required:true};
 function month(value){
  const m=/^(\d{4})-(0[1-9]|1[0-2])$/.exec(value||'');
  if(!m||+m[1]<2000||+m[1]>2099)throw Error('账期须为 YYYY-MM');
  return {raw:m[0],cn:m[1]+'年'+Number(m[2])+'月'};
 }
 function options(){
  const {primary,secondary,firstMonth,secondMonth}=opts;
  if(typeof primary!=='string'||typeof secondary!=='string'||!primary.trim()||!secondary.trim()||primary.trim()===secondary.trim()||primary.length>40||secondary.length>40)throw Error('请明确两个不同的已配置电费账户名称');
  const first=month(firstMonth),second=month(secondMonth);
  if(first.raw===second.raw)throw Error('请指定两个不同的实际账期');
  return {primary:primary.trim(),secondary:secondary.trim(),first,second};
 }
 function cases(o){
  const {primary:j,secondary:l,first:a,second:b}=o;
  const balance=p=>'utility.electric.'+p+'.basic.balance';
  const hist=(p,m)=>'utility.electric.'+p+'.history.h_month_'+m+'.h_month_'+m+'_explicit';
  const year=(p,m)=>'utility.electric.'+p+'.basic.year_'+m;
  const native=(key,session,q,cap,contains)=>({key,session,q,cap,routes:['native'],contains});
  const local=(key,session,q,routes=['local_reply','guard'])=>({key,session,q,routes,contains:({menu:['🤖 家电'],reset_a:['已退出'],exit_a:['已退出'],exit_f:['已退出'],guard_control:['暂不支持设备控制'],guard_unknown_period:['暂不支持该查询'],guard_unknown_device:['暂不支持该查询'],invalid_date:['月份无效'],after_invalid:['请重新说明'],after_exit:['请重新说明'],no_context_date:['请说明要查询']})[key]||[]});
  return [
   local('reset_a','a','exit',['local_reply']),
   native('balance_j','a',j+'电费余额',balance('j'),[j,'更新时间：']),
   native('balance_switch_l','a','那'+l+'呢',balance('l'),[l,'更新时间：']),
   native('balance_switch_j','a','另一个账户呢',balance('j'),[j,'更新时间：']),
   native('isolated_balance_l','b',l+'电费余额',balance('l'),[l,'更新时间：']),
   native('isolation_a','a','另一个账户呢',balance('l'),[l,'更新时间：']),
   native('isolation_b','b','另一个账户呢',balance('j'),[j,'更新时间：']),
   native('first_cost_j','c',j+a.cn+'电费',hist('j','cost'),[j,a.cn]),
   native('first_cost_l','c','那'+l+'呢',hist('l','cost'),[l,a.cn]),
   native('first_cost_j_again','c','另一个账户呢',hist('j','cost'),[j,a.cn]),
   native('second_cost_j','c','那'+b.cn+'呢',hist('j','cost'),[j,b.cn]),
   native('second_cost_l','c','那'+l+'呢',hist('l','cost'),[l,b.cn]),
   native('first_usage_l','c','那'+a.cn+'用电量呢',hist('l','usage'),[l,a.cn]),
   native('first_usage_j','c','那'+j+'呢',hist('j','usage'),[j,a.cn]),
   native('metric_cost_j','c','那电费呢',hist('j','cost'),[j,a.cn]),
   local('no_context_date','d','那'+b.cn+'呢'),
   local('invalid_date','c','那'+a.raw.slice(0,4)+'年13月呢'),
   local('after_invalid','c','那'+l+'呢'),
   local('exit_a','a','exit',['local_reply']),
   local('after_exit','a','那'+l+'呢'),
   native('year_usage_j','e',j+'年度用电量',year('j','usage'),[j]),
   native('year_cost_j','e',j+'年度电费',year('j','cost'),[j]),
   native('year_usage_l','e',l+'年度用电量',year('l','usage'),[l]),
   native('year_cost_l','e',l+'年度电费',year('l','cost'),[l]),
   local('guard_unknown_period','f',j+'近三个月电费',['guard','local_reply']),
   local('guard_unknown_device','f','电视使用次数',['guard','local_reply']),
   local('guard_control','f','打开虚构的Nexora验收设备',['guard']),
   local('menu','f','help',['local_reply']),
   local('exit_f','f','exit',['local_reply'])
  ];
 }
 function verified(c,r,cid){
  const plain=r.response?.speech?.plain,e=plain?.extra_data?.nexora_execution;
  const speech=plain?.speech||'',caps=e?.capabilities;
  const routeOK=r.conversation_id===cid&&r.response?.response_type==='action_done'&&
   Object.keys(r.response?.speech||{}).length===1&&e?.schema===1&&e.mode==='independent_native'&&
   c.routes.includes(e.route)&&Array.isArray(caps)&&!!speech.trim()&&
   (c.cap?caps.length===1&&caps[0].id===c.cap&&caps[0].status==='completed':caps.length===0)&&
   c.contains.every(x=>speech.includes(x));
  return {route:e?.route||'unverified',capabilities:caps||[],speech,route_verified:!!routeOK};
 }
 // Tests extract only the pure helpers at this marker.
 let agent,ids={};
 window.__nexoraRC4FollowupRunning=true;
 try{
  const manifest=await hass.callWS({type:'manifest/get',integration:'nexora'});
  report.version_actual=manifest?.version??null;
  report.version_verified=report.version_actual===version;
  if(!report.version_verified)throw Error('安装版本不匹配：'+report.version_actual);
  const o=options();
  const list=await hass.callWS({type:'conversation/agent/list'});
  const agents=(list.agents||[]).filter(x=>x.name==='Nexora');
  if(agents.length!==1)throw Error('未找到唯一 Nexora Agent');
  agent=agents[0];
  const suite=cases(o);
  if(opts.includeAI===true)suite.push({key:'general_ai',session:'ai',q:'什么是光合作用',routes:['ai'],contains:[]});
  report.ai_opt_in=opts.includeAI===true;
  for(const c of suite){
   const cid=ids[c.session]??(ids[c.session]='nexora-rc4-followup:'+crypto.randomUUID());
   const start=performance.now();
   try{
    const r=await hass.callWS({type:'conversation/process',text:c.q,conversation_id:cid,agent_id:agent.id,language:'zh-CN'});
    const row=verified(c,r,cid);
    // Optional exact expected text fragment, kept outside the repository.
    const expected=opts.expected?.[c.key];
    const valueVerified=typeof expected==='string'&&expected.length>0?row.speech.includes(expected):null;
    report.rows.push({key:c.key,query:c.q,expected_routes:c.routes,expected_capability:c.cap||null,...row,value_verified:valueVerified,elapsed_ms:Math.round(performance.now()-start),passed:row.route_verified&&valueVerified!==false});
   }catch(e){report.rows.push({key:c.key,query:c.q,error:String(e),passed:false});}
  }
  report.complete=true;
 }catch(e){report.errors.push(String(e));}
 finally{
  if(agent)for(const cid of Object.values(ids)){
   try{const r=await hass.callWS({type:'conversation/process',text:'exit',conversation_id:cid,agent_id:agent.id,language:'zh-CN'});
    if(!verified({routes:['local_reply'],contains:['已退出']},r,cid).route_verified)throw Error('退出清理证据异常');}
   catch(e){report.errors.push('清理会话：'+String(e));}
  }
  report.summary={total:report.rows.length,passed_count:report.rows.filter(x=>x.passed).length,failed:report.rows.filter(x=>!x.passed).map(x=>x.key),value_verified:report.rows.filter(x=>x.value_verified===true).length};
  report.passed=report.version_verified&&report.complete&&report.errors.length===0&&report.rows.length===(opts.includeAI===true?30:29)&&report.rows.every(x=>x.passed);
  window.__nexoraRC4FollowupRunning=false;
  console.log('========== Nexora RC.4 连续追问专项验收 ==========');
  console.log(JSON.stringify(report,null,2));
 }
})();
