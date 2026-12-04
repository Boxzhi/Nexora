const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'full_probe.js'),'utf8');
const BETA2_VERSION='1.0.0-beta.2';
const marker=' let agent,cid;';
assert.ok(source.includes(marker));
// Execute the classifier from the exact browser script, stopping before I/O.
const ctx={document:{querySelector:()=>({hass:{}})},window:{}};
vm.createContext(ctx);
vm.runInContext(source.replace(marker,' globalThis.classifyForTest=classify;globalThis.verifyRouteForTest=verifyRoute;globalThis.sameCapsForTest=sameCaps;globalThis.scenePhraseForTest=scenePhrase;return;'),ctx);
const classify=(speech,type='action_done')=>ctx.classifyForTest({speech,type});
test('washer shutdown is a state limitation',()=>{
 for(const s of ['海尔洗衣机已关机，无法确认当前数据。','海尔洗衣机 · 洗涤参数\n\n已关机，无法确认当前数据。','海尔洗衣机 · 洗涤剂余量\n\n已关机，无法确认当前数据。'])assert.equal(classify(s),'state_limit');
});
test('independent missing data and execution failure retain priority',()=>{
 assert.equal(classify('海尔洗衣机 · 筒门及锁状态\n\n已关机，无法确认当前数据。\n筒门：数据不可用。'),'data_gap');
 assert.equal(classify('已关机，无法确认当前数据。','error'),'error');
 assert.equal(classify('AI 对话暂时不可用，请稍后重试。'),'error');
 assert.equal(classify('入户门锁：状态无法确认。洗衣机关机时不判断故障。'),'data_gap');
});
test('normal negatives and unsupported metrics remain distinct',()=>{
 assert.equal(classify('离线检查：暂未检测到不可用灯具。'),'normal_negative');
 assert.equal(classify('亮度调节：不支持。'),'capability_limit');
 assert.equal(classify('当前无欠费'),'normal_negative');
});

test('mixed washer shutdown plus verified lifetime counters is partial state limitation',()=>{
 const valid='海尔洗衣机 · 用水用电统计\n\n已关机，无法确认当前数据。\n设备报告累计用水：12345升。\n设备报告累计用电：72.34度。\n设备报告累计洗涤周期：234次。';
 assert.equal(classify(valid),'partial_state_limit');
 assert.equal(classify(valid.replace('72.34度','数据不可用')),'data_gap');
 assert.equal(classify(valid+'\n另有数据不可用。'),'data_gap');
 assert.equal(classify(valid.replace('设备报告累计洗涤周期：234次。','')),'data_gap');
 assert.equal(classify(valid,'error'),'error');
});

const utilitySource=fs.readFileSync(path.join(__dirname,'native_utilities_probe.js'),'utf8');
const utilityCtx={document:{querySelector:()=>({hass:{}})},window:{}};
vm.createContext(utilityCtx);
vm.runInContext(utilitySource.replace(marker,' globalThis.classifyForTest=classify;return;'),utilityCtx);
test('nested native failure takes priority over successful or missing data',()=>{
 for(const suffix of ['内置水电气查询暂时失败，请检查映射及数据源。','内置水电气映射不可用，请保留原有意图库。','内置水电气映射已更新，请重新发送。','内置水电气查询超时。']){
  for(const prefix of ['', '账单\n\n余额：83.05元。\n用量：', '账单\n\n数据不可用。\n用量：']){
   const speech=prefix+suffix;
   assert.equal(classify(speech),'error');
   assert.equal(utilityCtx.classifyForTest({speech,response_type:'action_done'}),'error');
  }
 }
 assert.equal(utilityCtx.classifyForTest({speech:'暂无该月正式账单。',response_type:'action_done'}),'data_gap');
});

const homeSource=fs.readFileSync(path.join(__dirname,'native_home_probe.js'),'utf8');
const homeCtx={document:{querySelector:()=>({hass:{}})},window:{}};
vm.createContext(homeCtx);
vm.runInContext(homeSource.replace(marker,' globalThis.classifyForTest=classify;return;'),homeCtx);
test('Home native errors cannot be hidden within scene replies',()=>{
 for(const suffix of ['内置全屋状态查询暂时失败，请检查映射及数据源。','内置全屋状态映射不可用，请保留原有全屋意图库。','内置全屋状态映射已更新，请重新发送。','内置全屋状态查询超时。','查询会话已更新。']){
  for(const prefix of ['', '全屋概况\n\n家庭Wi-Fi：2位成员。\n门锁：','全屋概况\n\n数据不可用。\n门锁：']){
   const speech=prefix+suffix;
   assert.equal(classify(speech),'error');
   assert.equal(homeCtx.classifyForTest({speech,response_type:'action_done'}),'error');
  }
 }
 assert.equal(homeCtx.classifyForTest({speech:'入户门锁：状态无法确认。',response_type:'action_done'}),'data_gap');
});

test('Alpha.6 independent runtime failures and direct history source gaps',()=>{
 for(const s of ['内置查询暂时失败，请检查设备绑定及数据源。','内置查询超时。','独立查询配置暂不可用。','查询会话或设备绑定已更新，请重新发送。','查询配置已更新，请重新发送。']){
  assert.equal(classify('场景\n\n余额：83.05元。\n'+s),'error');
 }
 assert.equal(classify('主账户历史数据源暂不可用。'),'data_gap');
 assert.equal(classify('主账户历史数据源尚未配置。'),'capability_limit');
});

test('Alpha.7 Native evidence is mandatory, not a plausible reply',()=>{
 const r={speech:'示例账户电费余额：75.46元。',type:'action_done'};
 const cap={id:'utility.electric.j.basic.balance',status:'completed'};
 const evidence={schema:1,mode:'independent_native',route:'native',capabilities:[cap]};
 const verify=ctx.verifyRouteForTest;
 assert.equal(classify(r.speech),'reply_received');
 assert.equal(verify(r),'unverified');
 assert.equal(verify({...r,evidence:{...evidence,route:'ai'}}),'wrong_route');
 assert.equal(verify({...r,evidence:{...evidence,route:'guard'}}),'wrong_route');
 assert.equal(verify({...r,evidence:{...evidence,capabilities:[]}}),'unverified');
 assert.equal(verify({...r,evidence:{...evidence,capabilities:[{...cap,status:'error'}]}}),'unverified');
 assert.equal(verify({...r,evidence}),'verified');
 assert.equal(ctx.sameCapsForTest({...r,evidence},{...r,evidence}),true);
 assert.equal(ctx.sameCapsForTest({...r,evidence},{...r,evidence:{...evidence,capabilities:[{...cap,id:'utility.electric.l.basic.balance'}]}}),false);
});
test('Alpha.7 gaps and coverage footer are not ordinary success',()=>{
 for(const s of ['暂无有效月度账单。','历史数据缓存尚未就绪。','存在重复记录，暂无法确认。','缓存非最新。'])assert.equal(classify(s),'data_gap');
 assert.equal(classify('当前无欠费。\n仅反映当前可用的已绑定数据；未配置或不可用的项目不代表正常。'),'normal_negative');
 assert.equal(classify('正常回复','unknown'),'error');
});

test('Alpha.8 real decorated menu labels become registered paths',()=>{
 for(const [label,root] of [['⚡ 水电气','水电气'],['⚡️ 水电气','水电气'],['💡 灯光','灯光'],['🔌 家电','家电'],['🏠 全屋状态','全屋状态']]){
  assert.equal(ctx.scenePhraseForTest(label+' / 示例账户 / 指定年月'),root+' · 示例账户 · 指定年月');
 }
 assert.equal(ctx.scenePhraseForTest('灯光 / 💡自定义灯具'),'灯光 · 💡自定义灯具');
 assert.throws(()=>ctx.scenePhraseForTest('其他 水电气 / 余额'));
});
test('Alpha.8 browser traversal replays actual decorated roots without AI',async()=>{
 const footer='回复数字选择，help 返回主菜单，exit 退出菜单。';
 const roots=['⚡ 水电气','💡 灯光','🔌 家电','🏠 全屋状态'];
 const names=['水电气','灯光','家电','全屋状态'];
 const leaves=['账户余额','全屋照明概况','当前运行状态','全屋概况'];
 const families=['utility','lights','appliance','home'];
 const root='主菜单\n\n'+roots.map((x,i)=>(i+1)+'. '+x).join('\n')+'\n\n'+footer;
 let selected=null;const sent=[];
 const hass={config:{time_zone:'Asia/Shanghai'},async callWS(q){
  if(q.type==='manifest/get')return {version:BETA2_VERSION};
  if(q.type==='conversation/agent/list')return {agents:[{name:'Nexora',id:'test'}]};
  sent.push(q.text);
  let speech='',route='local_reply',capabilities=[];
  const query=i=>{speech='查询结果：1。';route='native';capabilities=[{id:families[i]+'.test',status:'completed'}];};
  if(q.text==='help'||q.text==='0'){selected=null;speech=root;}
  else if(q.text==='exit'){selected=null;speech='已退出查询菜单。';}
  else if(selected===null&&/^[1-4]$/.test(q.text)){selected=Number(q.text)-1;speech=roots[selected]+'\n\n1. '+leaves[selected]+'\n\n'+footer;}
  else if(selected!==null&&q.text==='1')query(selected);
  else {const i=names.findIndex((n,i)=>q.text===n+' · '+leaves[i]);if(i<0)throw Error('Unexpected phrase '+q.text);query(i);}
  return {conversation_id:q.conversation_id,response:{response_type:'action_done',speech:{plain:{speech,extra_data:{nexora_execution:{schema:1,mode:'independent_native',route,capabilities}}}}}};
 }};
 const sandbox={document:{querySelector:()=>({hass})},window:{},crypto:{randomUUID:()=>'test'},performance:{now:()=>0},console:{log:()=>{}}};
 await vm.runInNewContext(source,sandbox);
 const r=sandbox.window.__nexoraBeta2Report;
 // Historical probe must remain tied to its own published version, not the current branch.
 assert.equal(r.version_expected,BETA2_VERSION);
 assert.equal(r.version_actual,BETA2_VERSION);
 assert.equal(r.version_verified,true);
 assert.equal(sandbox.window.__nexoraBeta2Running,false);
 assert.equal(r.execution_passed,true,JSON.stringify(r.errors));
 assert.equal(r.natural_route_verified,true);
 assert.equal(r.natural.length,4);
 assert.equal(r.alias_review_required,true);
 assert.equal(r.full_alias_coverage,false);
 for(let i=0;i<4;i++)assert.ok(sent.includes(names[i]+' · '+leaves[i]));
});
test('Alpha.8 history partial and empty records are distinct',()=>{
 const year='示例账户2026年账单累计电费：982.14元（9期有效账单；缺失或异常月份：3月，仅为已知账单合计；本月暂无账单）。';
 const month='示例账户2026年11月用电量：186.75度（截至2026-11-29，28天有效记录，缺失或异常1天，仅按已知记录统计）。';
 for(const s of [year,month]){
  assert.equal(classify(s),'partial_data');
  assert.equal(classify(s+'\n另一账户数据不可用。'),'data_gap');
 }
 for(const s of ['示例账户暂无有效每日记录。','示例账户暂无该日有效记录。'])assert.equal(classify(s),'data_gap');
 assert.equal(classify('示例账户2026年11月用电量：186.75度（截至2026-11-29，29天有效记录）。'),'reply_received');
});

test('Alpha.9 combined annual bill classification requires a complete matching pair',()=>{
 const rows=[
  '示例账户 · 2026年度账单累计\n\n用电量：1234度\n电费：456.78元\n\n（10期有效账单；缺失或异常月份：11月，仅为已知账单合计；本月暂无账单）',
  '燃气 · 2026年度账单累计\n\n用气量：123立方米\n燃气费：321.45元\n\n（11期有效账单；本月暂无账单）',
  '水务 · 2026年度账单累计\n\n用水量：98吨\n水费：234.56元\n\n（11期有效账单；本月暂无账单）',
 ];
 for(const s of rows){
  assert.equal(classify(s),'partial_data');
  assert.equal(classify(s+'\n另一项数据不可用。'),'data_gap');
  assert.equal(classify(s+'\n缓存非最新。'),'data_gap');
  assert.equal(classify(s.replace(/([^\n]+)费：\d+(?:\.\d+)?元/,'电费：数据不可用。')),'data_gap');
 }
 assert.equal(classify(rows[0].replace('电费：456.78元','水费：456.78元')),'data_gap');
 assert.equal(classify(rows[0].replace('用电量：1234度','用电量：1234吨')),'data_gap');
 assert.equal(classify(rows[0].replace('10期有效账单','0期有效账单')),'data_gap');
 assert.equal(classify('示例账户 · 2026年度账单累计\n\n用电量：1234度\n电费：456.78元\n\n（12期有效账单）'),'reply_received');
});

test('Beta.2 full probe refuses incorrect installed manifest before any conversation',async()=>{
 const calls=[];
 const hass={async callWS(q){calls.push(q.type);return {version:'1.0.0-beta.1'};}};
 const sandbox={document:{querySelector:()=>({hass})},window:{},console:{log:()=>{}}};
 await vm.runInNewContext(source,sandbox);
 const r=sandbox.window.__nexoraBeta2Report;
 assert.deepEqual(calls,['manifest/get']);
 assert.equal(r.version_verified,false);
 assert.equal(r.execution_passed,false);
 assert.equal(sandbox.window.__nexoraBeta2Running,false);
});

test('Historical Beta.2 full probe rejects the current release manifest before any conversation',async()=>{
 const manifest=JSON.parse(fs.readFileSync(path.join(__dirname,'../custom_components/nexora/manifest.json'),'utf8'));
 assert.notEqual(manifest.version,BETA2_VERSION);
 const calls=[];
 const hass={async callWS(q){calls.push(q.type);return {version:manifest.version};}};
 const sandbox={document:{querySelector:()=>({hass})},window:{},console:{log:()=>{}}};
 await vm.runInNewContext(source,sandbox);
 const r=sandbox.window.__nexoraBeta2Report;
 assert.deepEqual(calls,['manifest/get']);
 assert.equal(r.version_expected,BETA2_VERSION);
 assert.equal(r.version_actual,manifest.version);
 assert.equal(r.version_verified,false);
 assert.equal(r.execution_passed,false);
 assert.equal(sandbox.window.__nexoraBeta2Running,false);
});
