const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const read=p=>fs.readFileSync(path.join(__dirname,p),'utf8');
const full=read('v100_full_probe.js'),follow=read('v100_followup_probe.js');
const manifest=JSON.parse(read('../custom_components/nexora/manifest.json'));
const VERSION='1.0.0';
const opts={primary:'测试东宅',secondary:'测试西宅',firstMonth:'2026-10',secondMonth:'2026-11'};
const marker=' let agent,ids={};';
const helpers={document:{querySelector:()=>({hass:{}})},window:{__nexoraV100ProbeOptions:opts}};
assert.ok(follow.includes(marker));
vm.runInNewContext(follow.replace(marker,' globalThis.helpers={cases,options,verified};return;'),helpers);
const suite=helpers.helpers.cases(helpers.helpers.options());
function response(q,speech,route='local_reply',capabilities=[]){
 return {conversation_id:q.conversation_id,response:{response_type:'action_done',speech:{plain:{speech,extra_data:{nexora_execution:{schema:1,mode:'independent_native',route,capabilities}}}}}};
}
async function runFull(version=VERSION,fault=''){
 const calls=[];let selected=null;
 const footer='回复数字选择，help 返回主菜单，exit 退出菜单。';
 const roots=['⚡ 水电气','💡 灯光','🤖 家电','🏠 全屋状态'];
 const names=['水电气','灯光','家电','全屋状态'];
 const leaves=['账户余额','全屋照明概况','当前运行状态','全屋概况'];
 const families=['utility','lights','appliance','home'];
 const root='主菜单\n\n'+roots.map((x,i)=>(i+1)+'. '+x).join('\n')+'\n\n'+footer;
 const hass={config:{time_zone:'Asia/Shanghai'},async callWS(q){
  calls.push(q.type);
  if(q.type==='manifest/get')return {version};
  if(q.type==='conversation/agent/list')return {agents:[{name:'Nexora',id:'test'}]};
  const answer=(i,natural)=>{
   const caps=[{id:families[i]+'.test.one',status:'completed'},{id:families[i]+'.test.two',status:'completed'}];
   if(fault==='order'&&natural)caps.reverse();
   if(fault==='wrong_id'&&natural)caps[0].id='home.wrong';
   const r=response(q,fault==='gap'?'数据不可用。':'查询结果：1。',fault==='wrong_route'?'ai':'native',caps);
   if(fault==='missing_evidence')delete r.response.speech.plain.extra_data;
   if(fault==='session')r.conversation_id='other';
   return r;
  };
  if(q.text==='help'||q.text==='0'){selected=null;return response(q,root,fault==='menu_route'?'ai':'local_reply');}
  if(q.text==='exit'){selected=null;return response(q,'已退出查询菜单。',fault==='cleanup'?'ai':'local_reply');}
  if(selected===null&&/^[1-4]$/.test(q.text)){selected=Number(q.text)-1;return response(q,roots[selected]+'\n\n1. '+leaves[selected]+'\n\n'+footer);}
  if(selected!==null&&q.text==='1')return answer(selected,false);
  const i=names.findIndex((n,i)=>q.text===n+' · '+leaves[i]);if(i<0)throw Error('unexpected query '+q.text);
  return answer(i,true);
 }};
 const sandbox={document:{querySelector:()=>({hass})},window:{},crypto:{randomUUID:()=>'test'},performance:{now:()=>0},console:{log:()=>{}}};
 await vm.runInNewContext(full,sandbox);
 return {r:sandbox.window.__nexoraV100Report,calls,running:sandbox.window.__nexoraV100Running};
}
async function runFollow(version=VERSION,fault='',options=opts){
 const calls=[];let i=0,uid=0;
 const hass={async callWS(q){
  calls.push(q.type);
  if(q.type==='manifest/get')return {version};
  if(q.type==='conversation/agent/list')return {agents:[{name:'Nexora',id:'test'}]};
  if(i>=suite.length){assert.equal(q.text,'exit');return response(q,'已退出查询菜单。',fault==='cleanup'?'ai':'local_reply');}
  const c=suite[i++];assert.equal(q.text,c.q);
  const r=response(q,c.contains.join(' ')||'本地提示',c.routes[0],c.cap?[{id:c.cap,status:'completed'}]:[]);
  if(c.key==='second_cost_j'){
   if(fault==='route')r.response.speech.plain.extra_data.nexora_execution.route='ai';
   if(fault==='id')r.response.speech.plain.extra_data.nexora_execution.capabilities[0].id='utility.electric.l.basic.balance';
   if(fault==='session')r.conversation_id='other';
   if(fault==='missing')delete r.response.speech.plain.extra_data;
  }
  return r;
 }};
 const sandbox={window:{__nexoraV100ProbeOptions:options},document:{querySelector:()=>({hass})},crypto:{randomUUID:()=>String(++uid)},performance:{now:()=>0},console:{log:()=>{}}};
 await vm.runInNewContext(follow,sandbox);
 return {r:sandbox.window.__nexoraV100FollowupReport,calls,running:sandbox.window.__nexoraV100FollowupRunning};
}
test('v1.0.0 both probes require exact current manifest and reject old, future, or absent versions before conversation',async()=>{
 assert.equal(manifest.version,VERSION);
 for(const v of ['1.0.0-beta.2','1.0.1','1.0.0-rc.1','1.0.0-rc.2','1.0.0-rc.3','1.0.0-rc.4','1.0.0-rc.5','1.0.0-rc.6','1.0.0-rc.7',null]){
  for(const run of [runFull,runFollow]){
   const x=await run(v);assert.deepEqual(x.calls,['manifest/get']);assert.equal(x.r.version_expected,VERSION);assert.equal(x.r.version_verified,false);assert.equal(x.r.execution_passed??x.r.passed,false);assert.equal(x.running,false);
  }
 }
});
test('v1.0.0 full probe verifies all four decorated module roots, ordered IDs, version and cleanup',async()=>{
 const {r,running}=await runFull();assert.equal(r.version_actual,manifest.version);assert.equal(r.version_verified,true);assert.equal(r.execution_passed,true,JSON.stringify(r.errors));assert.equal(r.visible,4);assert.equal(r.natural.length,4);assert.equal(r.natural_route_verified,true);assert.equal(r.visibility_review_required,true);assert.equal(r.manual_value_review_required,true);assert.equal(r.full_alias_coverage,false);assert.equal(running,false);
});
test('v1.0.0 full probe rejects missing evidence, wrong route, wrong ordered IDs, foreign session and local navigation or cleanup failure',async()=>{
 for(const f of ['missing_evidence','wrong_route','order','wrong_id','session','menu_route','cleanup']){
  const {r,running}=await runFull(VERSION,f);assert.equal(r.execution_passed,false,f);assert.ok(r.errors.length>0,f);assert.equal(running,false);
 }
});
test('v1.0.0 full probe keeps source gaps distinct from route success and requires manual value review',async()=>{
 const {r}=await runFull(VERSION,'gap');assert.equal(r.execution_passed,true);assert.equal(r.status_counts.data_gap,4);assert.equal(r.manual_value_review_required,true);
});
test('v1.0.0 follow-up probe preserves 29 exact cases and verified cleanup',async()=>{
 const {r,running}=await runFollow();assert.equal(r.version_actual,manifest.version);assert.equal(r.summary.total,29);assert.equal(r.summary.passed_count,29);assert.equal(r.passed,true,JSON.stringify(r.errors));assert.equal(r.ai_opt_in,false);assert.equal(r.manual_value_review_required,true);assert.equal(running,false);
});
test('v1.0.0 follow-up probe fails on wrong route, capability, session, missing evidence or cleanup',async()=>{
 for(const f of ['route','id','session','missing','cleanup']){
  const {r,running}=await runFollow(VERSION,f);assert.equal(r.passed,false,f);if(f==='cleanup')assert.ok(r.errors.length>0);else assert.equal(r.summary.failed.join(','),'second_cost_j',f);assert.equal(running,false);
 }
});
test('v1.0.0 follow-up probe fails when an independently supplied expected value differs',async()=>{
 const {r}=await runFollow(VERSION,'',{...opts,expected:{second_cost_j:'999.99元'}});
 assert.equal(r.passed,false);assert.equal(r.summary.failed.join(','),'second_cost_j');assert.equal(r.rows.find(x=>x.key==='second_cost_j').value_verified,false);
});
