import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {test} from 'node:test';

const source=readFileSync(process.env.NEXT_FORWARDER_PAGE,'utf8');
const start=source.indexOf('methods:{')+'methods:{'.length;
const finish=source.indexOf('}},[["render"',start);
assert.ok(start>8 && finish>start);
function fixture(api={}) {
  const events=[];
  const window={location:{origin:'http://127.0.0.1:12345'},api};
  const d={success:value=>events.push(['success',value]),error:value=>events.push(['error',value])};
  const methods=vm.runInNewContext('({'+source.slice(start,finish)+'})',{window,d,s:{confirm:async()=>true}});
  return {events,component:Object.assign({rules:[],forwarderBusy:false,newRule:{name:'Private',forward_to_hash:'a'.repeat(32),source_filter_hash:'b'.repeat(32),is_active:true},$t:key=>key},methods)};
}

test('Saving succeeds only after the actual HTTP response commits a rule',async()=>{
  let resolve,submitted,calls=0;
  const {component,events}=fixture({post:(url,body)=>{calls++;submitted=body;assert.equal(url,'http://127.0.0.1:12345/api/v1/message-forwarder/rules');return new Promise(done=>{resolve=done})}});
  const original={...component.newRule};const task=component.addRule();
  assert.deepEqual(component.newRule,original);assert.deepEqual(events,[]);
  await component.addRule();assert.equal(calls,1);
  const rules=[{id:1,...submitted}];resolve({data:{rules}});await task;
  assert.deepEqual(component.rules,rules);assert.equal(component.newRule.name,'');assert.equal(component.forwarderBusy,false);
  assert.deepEqual(events,[['success','forwarder.rule_added']]);
});
test('A failed save preserves the typed rule and shows the server error',async()=>{
  const {component,events}=fixture({post:async()=>{throw{response:{data:{message:'That destination is blocked'}}}}});
  const draft={...component.newRule};await component.addRule();
  assert.deepEqual(component.newRule,draft);assert.deepEqual(component.rules,[]);
  assert.deepEqual(events,[['error','That destination is blocked']]);assert.equal(component.forwarderBusy,false);
});
test('Edits typed during a pending request are retained',async()=>{
  let resolve;const {component}=fixture({post:()=>new Promise(done=>{resolve=done})});
  const task=component.addRule();component.newRule.name='New draft';resolve({data:{rules:[{id:1}]}});await task;
  assert.equal(component.newRule.name,'New draft');assert.equal(component.newRule.forward_to_hash,'a'.repeat(32));
});
test('Toggle and deletion use their committed returned list',async()=>{
  const {component,events}=fixture({patch:async url=>{assert.ok(url.endsWith('/1'));return{data:{rules:[{id:1,is_active:false}]}}},delete:async url=>{assert.ok(url.endsWith('/1'));return{data:{rules:[]}}}});
  component.rules=[{id:1,is_active:true}];await component.toggleRule(1);assert.equal(component.rules[0].is_active,false);
  await component.deleteRule(1);assert.deepEqual(component.rules,[]);assert.deepEqual(events,[['success','forwarder.rule_deleted']]);
});
test('A malformed success response cannot clear the draft or show a success',async()=>{
  const {component,events}=fixture({post:async()=>({data:{}})});const draft={...component.newRule};
  await component.addRule();assert.deepEqual(component.newRule,draft);assert.equal(events.length,1);assert.equal(events[0][0],'error');
});
test('Initial load exposes only the saved rules and current forwarding error',async()=>{
  const {component}=fixture({get:async()=>({data:{rules:[{id:2}],runtime:{last_error:'Waiting for a route'}}})});
  await component.fetchRules();assert.equal(component.rules[0].id,2);assert.equal(component.forwarderStatus,'Waiting for a route');
});
