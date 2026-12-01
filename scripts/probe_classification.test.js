const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'full_probe.js'),'utf8');
const marker=' let agent,cid;';
assert.ok(source.includes(marker));
// Execute the classifier from the exact browser script, stopping before I/O.
const ctx={document:{querySelector:()=>({hass:{}})},window:{}};
vm.createContext(ctx);
vm.runInContext(source.replace(marker,' globalThis.classifyForTest=classify;globalThis.verifyRouteForTest=verifyRoute;globalThis.sameCapsForTest=sameCaps;return;'),ctx);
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
