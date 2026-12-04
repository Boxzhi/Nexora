const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'v100_overview_probe.js'),'utf8');
const marker=' const hass=document.querySelector';
const helper={};
assert.ok(source.includes(marker));
vm.runInNewContext(source.replace(marker,' globalThis.verifyOverview=verifyOverview;globalThis.verifyFamily=verifyFamily;globalThis.verifyMember=verifyMember;return;'+marker),helper);
const normal='全屋概况\n\n👨‍👩‍👧‍👦 家庭成员（Wi-Fi）\n爸爸：已连接（今日 10:23）\n妈妈：未连接（昨日 21:31）\n爷爷：未配置\n奶奶：状态未知\n\n🔒 入户门锁\n入户门状态：已上锁\n\n🪟 开合状态\n主卧窗帘：已关闭\n次卧窗帘：已打开（50%）\n客餐厅窗帘：正在关闭\n马桶盖：已合上\n\n💡 灯光\n15组灯具均已关闭\n\n🌡️ 室内环境\n平均温度：20℃\n平均湿度：55%';
const unknown=normal.replace('入户门状态：已上锁','入户门状态：未知\n最近记录：上锁')+'\n\n🛡️ 安全及异常\n无法确认：入户门锁';
test('v1.0.0 overview shape accepts normal, active and attributed unknown states',()=>{
 assert.equal(helper.verifyOverview(normal),true);
 assert.equal(helper.verifyOverview(unknown),true);
 assert.equal(helper.verifyOverview(normal.replace('🌡️ 室内环境','🤖 家电\n洗衣机：洗涤中（剩余35分钟）\n\n🌡️ 室内环境')),true);
 for(const bad of [normal.replace('入户门状态：已上锁','入户门状态：未知'),normal.replace('马桶盖：已合上',''),normal.replace('🌡️ 室内环境','🤖 家电\n燃气热水器：已开启\n\n🌡️ 室内环境'),normal+'\n\n🛡️ 安全及异常\n暂未确认到异常',normal.replace('爸爸：已连接','爸爸：已连接（1人）'),normal.replace('爷爷：未配置','爷爷：未配置（今日 10:00）'),normal.replace('奶奶：状态未知','奶奶：状态未知\n部分状态来自历史记录'),normal.replace('爸爸：','妈妈：')])assert.equal(helper.verifyOverview(bad),false);
});
async function run(fault=''){
 let selected=0,queries=0;
 const version='1.0.0';
 const caps=['home.overview.overview_all','home.overview.apps_on_all'].map(id=>({id,status:'completed'}));
 const family='家庭成员（Wi-Fi）\n\n爸爸：已连接（今日 10:23）\n妈妈：未连接（昨日 21:31）\n爷爷：未配置\n奶奶：状态未知';
 const persons={'爸爸在家吗':['father','爸爸：已连接家庭 Wi-Fi（今日 10:23）'],'妈妈在家吗':['mother','妈妈：未连接家庭 Wi-Fi（昨日 21:31）'],'奶奶在家吗':['grandmother','奶奶：状态未知']};
 const hass={async callWS(q){
  if(q.type==='manifest/get')return {version:fault==='old'?'1.0.0-rc.6':version};
  if(q.type==='conversation/agent/list')return {agents:[{id:'test',name:'Nexora'}]};
  queries++;
  let speech,route='local_reply',capabilities=[];
  if(q.text==='help'){selected=0;speech='主菜单\n\n4. 🏠 全屋状态';}
  else if(q.text==='4'&&selected===0){selected=1;speech='全屋状态\n\n1. 全屋概况';}
  else if(q.text==='exit'){selected=0;speech='已退出查询菜单。';if(fault==='cleanup')route='guard';}
  else if(q.text==='马桶盖状态'){speech=fault==='lid'?'马桶盖：关闭。':'马桶盖：已合上';route='native';capabilities=[{id:'home.devices.lid_all',status:'completed'}];}
  else if(q.text==='家庭成员'){speech=fault==='family'?family+'\n部分状态来自历史记录':family;route='native';capabilities=[{id:'home.family.family_all',status:'completed'}];}
  else if(persons[q.text]){const [key,value]=persons[q.text];speech=fault==='person'?value+'\n部分状态来自历史记录':value;route='native';capabilities=[{id:'home.family.person_'+key,status:'completed'}];}
  else {speech=fault==='shape'?normal.replace('马桶盖：已合上',''):unknown;route=fault==='route'?'ai':'native';capabilities=fault==='order'?[...caps].reverse():caps;}
  return {conversation_id:q.conversation_id,response:{response_type:'action_done',speech:{plain:{speech,extra_data:{nexora_execution:{schema:1,mode:'independent_native',route,capabilities}}}}}};
 }};
 const sandbox={document:{querySelector:()=>({hass})},window:{},crypto:{randomUUID:()=>'test'},performance:{now:()=>0},console:{log:()=>{}}};
 await vm.runInNewContext(source,sandbox);
 return {r:sandbox.window.__nexoraV100OverviewReport,queries,running:sandbox.window.__nexoraV100OverviewRunning};
}
test('v1.0.0 overview probe checks all three routes and cleanup',async()=>{
 const {r,running}=await run();assert.equal(r.passed,true,JSON.stringify(r.errors));assert.equal(r.rows.length,3);assert.equal(r.lid.shape_verified,true);assert.equal(r.lid.samples_equal,true);assert.equal(r.family.shape_verified,true);assert.equal(r.members.length,3);assert.equal(r.skipped_members.join(','),'爷爷');assert.equal(r.cleanup_passed,true);assert.equal(running,false);
});
test('v1.0.0 overview probe rejects old version before conversation',async()=>{
 const {r,queries}=await run('old');assert.equal(r.passed,false);assert.equal(queries,0);
});
test('v1.0.0 overview probe rejects wrong route, ordered IDs, shape and cleanup',async()=>{
 for(const f of ['route','order','shape','family','person','cleanup','lid']){const {r,running}=await run(f);assert.equal(r.passed,false,f);assert.ok(r.errors.length);assert.equal(running,false);}
});

test('v1.0.0 overview accepts configured curtain names and rejects stale labels',()=>{
 const custom=normal.replace('客餐厅窗帘：','客厅窗帘：').replace('主卧窗帘：','主卧遮光帘：');
 assert.equal(helper.verifyOverview(custom,['主卧遮光帘','次卧窗帘','客厅窗帘']),true);
 assert.equal(helper.verifyOverview(custom),false);
 assert.equal(helper.verifyOverview(normal.replace('马桶盖：已合上','马桶盖：已关闭')),false);
 assert.equal(helper.verifyOverview(normal.replace('入户门状态：','门锁状态：')),false);
});

test('v1.0.0 rejects obsolete sections and idle appliance blocks; accepts unknown attribution',()=>{
 const insert=t=>normal.replace('🌡️ 室内环境','🤖 家电\n'+t+'\n\n🌡️ 室内环境');
 for(const bad of [insert('暂无家电运行'),insert('暂未确认有家电运行\n无法确认：次卧空调'),insert('无法确认：次卧空调'),normal.replace('🔒 入户门锁','🔒 门锁及开合状态'),normal.replace('🪟 开合状态','🔒 入户门锁'),normal.replace('入户门状态：已上锁','入户门状态：已上锁\n马桶盖：已合上')])assert.equal(helper.verifyOverview(bad),false);
 assert.equal(helper.verifyOverview(normal+'\n\n🛡️ 安全及异常\n无法确认：次卧空调'),true);
 assert.equal(helper.verifyOverview(insert('洗衣机：预约等待中\n无法确认：次卧空调')),true);
});
