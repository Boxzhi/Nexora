const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'v110_stable_openings_probe.js'),'utf8');
const marker=' const hass=document.querySelector';
const helper={window:{}};
vm.runInNewContext(source.replace(marker,' globalThis.rows=rows;return;'+marker),helper);
test('dynamic reply shape, endpoints, unknown and exact configured names',()=>{
 assert.ok(helper.rows('全屋窗帘状态\n\nA：已打开\nB：已打开（65%）','全屋窗帘状态',['A','B']));
 assert.ok(helper.rows('A：已打开（100%）',null,['A'],true));
 assert.ok(helper.rows('A：状态未知',null,['A'],true));
 assert.ok(helper.rows('A：已打开（位置0%，状态与位置不一致）',null,['A']));
 assert.ok(helper.rows('马桶盖：已合上',null,['马桶盖']));
 for(const s of ['A：已打开（100%）','A：已关闭（0%）','A：已打开（101%）','A：已打开。','A：已打开\n（位置为设备上报值）','B：已打开','A：已打开\nA：已打开'])assert.equal(helper.rows(s,null,['A']),false,s);
 assert.equal(helper.rows('A：已打开',null,['A'],true),false);
});
async function run(fault){
 let queries=0;
 const hass={async callWS(q){
  if(q.type==='manifest/get')return {version:fault==='old'?'1.0.0':'1.1.0'};
  if(q.type==='conversation/agent/list')return {agents:[{id:'n',name:'Nexora'}]};
  queries++;
  let speech,route='local_reply',ids=[];
  switch(q.text){
   case 'help':speech='主菜单\n\n4. 🏠 全屋状态';break;
   case '4':speech='全屋状态\n\n5. 门锁及开合设备';break;
   case '5':speech='门锁及开合设备\n\n1. 全屋窗帘\n2. 单个设备查询';break;
   case '1':case '全屋窗帘状态':speech=fault==='format'?'全屋窗帘状态\n\nA：已打开（100%）':'全屋窗帘状态\n\nA：已打开';route='native';ids=['home.access.curtains.curtains_all'];break;
   case 'A状态':speech='A：已打开';route='native';ids=['home.opening.state'];break;
   case '百分比呢':case 'A开合百分比':speech='A：已打开（100%）';route='native';ids=['home.opening.position'];break;
   case '全屋概况':speech='全屋概况\n\n🪟 开合状态\nA：已打开';route='native';ids=['home.overview.overview_all','home.overview.apps_on_all'];break;
   case 'exit':speech=fault==='cleanup'?'未清理':'已退出';break;
   default:throw Error(q.text);
  }
  if(fault==='route'&&route==='native')route='ai';
  return {conversation_id:q.conversation_id,response:{response_type:'action_done',speech:{plain:{speech,extra_data:{nexora_execution:{schema:1,mode:'independent_native',route,capabilities:ids.map(id=>({id,status:'completed'}))}}}}}};
 }};
 const sandbox={window:{__nexoraV110StableOpeningOptions:{curtains:['A'],windows:[],doors:[],other:[],overview:['A']}},document:{querySelector:()=>({hass})},crypto:{randomUUID:()=>'test'},performance:{now:()=>0},console:{log:()=>{}}};
 await vm.runInNewContext(source,sandbox);
 return {r:sandbox.window.__nexoraV110StableOpeningReport,queries};
}
test('live probe numeric/natural/position/followup/overview and version gates',async()=>{
 const {r}=await run('');assert.equal(r.passed,true,JSON.stringify(r.errors));assert.equal(r.rows.length,6);assert.equal(r.skipped.length,3);
 const old=await run('old');assert.equal(old.r.passed,false);assert.equal(old.queries,0);
 for(const fault of ['format','route','cleanup'])assert.equal((await run(fault)).r.passed,false,fault);
});
