const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'beta2_followup_probe.js'),'utf8');
const marker=' let agent,ids={};';
assert.ok(source.includes(marker));
const BETA2_VERSION='1.0.0-beta.2';
const manifest=JSON.parse(fs.readFileSync(path.join(__dirname,'../custom_components/nexora/manifest.json'),'utf8'));
const opts={primary:'测试东宅',secondary:'测试西宅',firstMonth:'2026-10',secondMonth:'2026-11'};
const ctx={document:{querySelector:()=>({hass:{}})},window:{__nexoraBeta2ProbeOptions:opts}};
vm.runInNewContext(source.replace(marker,' globalThis.helpers={cases,options,verified};return;'),ctx);
const {cases,options,verified}=ctx.helpers;
const suite=cases(options());
function reply(c,cid){
 return {conversation_id:cid,response:{response_type:'action_done',speech:{plain:{speech:c.contains.join(' ')||'本地提示',extra_data:{nexora_execution:{schema:1,mode:'independent_native',route:c.routes[0],capabilities:c.cap?[{id:c.cap,status:'completed'}]:[]}}}}}};
}
test('Beta.2 probe requires exact native capability and local guard evidence',()=>{
 const c=suite.find(x=>x.key==='second_cost_j');
 assert.equal(c.cap,'utility.electric.j.history.h_month_cost.h_month_cost_explicit');
 const r=reply(c,'a');
 assert.equal(verified(c,r,'a').route_verified,true);
 assert.equal(verified(c,r,'other').route_verified,false);
 r.response.speech.plain.extra_data.nexora_execution.capabilities[0].id='utility.electric.l.history.h_month_cost.h_month_cost_explicit';
 assert.equal(verified(c,r,'a').route_verified,false);
 r.response.speech.plain.extra_data.nexora_execution.route='ai';
 assert.equal(verified(c,r,'a').route_verified,false);
 const g=suite.find(x=>x.key==='guard_unknown_period'),gr=reply(g,'a');
 assert.equal(verified(g,gr,'a').route_verified,true);
 gr.response.speech.plain.extra_data.nexora_execution.route='ai';
 assert.equal(verified(g,gr,'a').route_verified,false);
});
async function run(version,breakKey){
 let i=0,uid=0,calls=0;
 const hass={async callWS(q){
  if(q.type==='manifest/get')return {version};
  if(q.type==='conversation/agent/list')return {agents:[{name:'Nexora',id:'test'}]};
  calls++;
  if(i>=suite.length){assert.equal(q.text,'exit');return {};}
  const c=suite[i++];assert.equal(q.text,c.q);
  const r=reply(c,q.conversation_id);
  if(c.key===breakKey)r.response.speech.plain.extra_data.nexora_execution.route='ai';
  return r;
 }};
 const sandbox={window:{__nexoraBeta2ProbeOptions:opts},document:{querySelector:()=>({hass})},crypto:{randomUUID:()=>String(++uid)},performance:{now:()=>0},console:{log:()=>{}}};
 await vm.runInNewContext(source,sandbox);
 return {report:sandbox.window.__nexoraBeta2FollowupReport,calls,running:sandbox.window.__nexoraBeta2FollowupRunning};
}
test('Beta.2 live script rejects old manifest and catches wrong routes',async()=>{
 const old=await run('1.0.0-beta.1');
 assert.equal(old.report.passed,false);assert.equal(old.calls,0);
 const good=await run(BETA2_VERSION);
 assert.equal(good.report.version_expected,BETA2_VERSION);
 assert.equal(good.report.version_actual,BETA2_VERSION);
 assert.equal(good.report.version_verified,true);
 assert.equal(good.report.summary.total,29);assert.equal(good.report.passed,true);assert.equal(good.running,false);
 const bad=await run(BETA2_VERSION,'year_cost_l');
 assert.equal(bad.report.passed,false);assert.equal(bad.report.summary.failed.join(','),'year_cost_l');
});

test('Historical Beta.2 follow-up probe rejects the current release manifest before any conversation',async()=>{
 assert.notEqual(manifest.version,BETA2_VERSION);
 const result=await run(manifest.version);
 assert.equal(result.report.version_expected,BETA2_VERSION);
 assert.equal(result.report.version_actual,manifest.version);
 assert.equal(result.report.version_verified,false);
 assert.equal(result.report.passed,false);
 assert.equal(result.calls,0);
 assert.equal(result.running,false);
});
