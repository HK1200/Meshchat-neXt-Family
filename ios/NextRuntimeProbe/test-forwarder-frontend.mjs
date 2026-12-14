import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {dirname,join} from 'node:path';
import {test} from 'node:test';

const source=readFileSync(process.env.NEXT_FORWARDER_PAGE,'utf8');
const start=source.indexOf('methods:{')+'methods:{'.length;
const finish=source.indexOf('}},[["render"',start);
assert.ok(start>8 && finish>start);
function fixture(api={},origin='http://127.0.0.1:12345') {
  const events=[];
  const window={location:{origin},api};
  const d={success:value=>events.push(['success',value]),error:value=>events.push(['error',value])};
  const methods=vm.runInNewContext('({'+source.slice(start,finish)+'})',{window,n:d,t:{confirm:async()=>true}});
  return {events,component:Object.assign({rules:[],forwarderBusy:false,newRule:{name:'Private',forward_to_hash:'a'.repeat(32),source_filter_hash:'b'.repeat(32),is_active:true},$t:key=>key},methods)};
}

test('Saving succeeds only after the actual HTTP response commits a rule',async()=>{
  let resolve,submitted,calls=0;
  const {component,events}=fixture({post:(url,body)=>{calls++;submitted=body;assert.equal(url,'/api/v1/message-forwarder/rules');return new Promise(done=>{resolve=done})}});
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


test('The shipped request client authenticates real HTTP saves, toggles and deletion',async()=>{
  // Run the unchanged released request factory. Its CSRF handling depends on
  // a relative /api/ path; a stubbed post() cannot exercise that contract.
  const app=readFileSync(join(dirname(process.env.NEXT_FORWARDER_PAGE),'app-DWUkG3eJ.js'),'utf8');
  const marker='window.api=function(e={}){';
  assert.equal(app.split(marker).length,2);
  const begin=app.indexOf(marker)+'window.api='.length;
  const end=app.indexOf('isCancel:Ia}}',begin)+'isCancel:Ia}}'.length;
  const factory=app.slice(begin,end);
  assert.equal(createHash('sha256').update(factory).digest('hex'),'7aceba4e440f6ae7a7070066cdb60206dae1b77f4a534916a759deab3aaad34d');
  const token='private-fixture-csrf';let rules=[],rejected=0;const accepted=[];
  const server=createServer(async(request,response)=>{
    const json=(status,value)=>{response.writeHead(status,{'Content-Type':'application/json'});response.end(JSON.stringify(value))};
    try {
      if(request.method!=='GET'&&request.headers['x-csrf-token']!==token){rejected++;json(403,{message:'403: Forbidden'});return}
      let text='';for await(const chunk of request){text+=chunk;assert.ok(text.length<=4096)}
      const body=text?JSON.parse(text):null;accepted.push(request.method);
      if(request.method==='POST'){assert.equal(request.url,'/api/v1/message-forwarder/rules');rules=[{id:1,...body}]}
      else if(request.method==='PATCH'){assert.equal(request.url,'/api/v1/message-forwarder/rules/1');rules[0].is_active=!rules[0].is_active}
      else if(request.method==='DELETE'){assert.equal(request.url,'/api/v1/message-forwarder/rules/1');rules=[]}
      else assert.equal(request.method,'GET');
      json(200,{rules});
    } catch {json(500,{message:'Private HTTP fixture rejected the request'})}
  });
  await new Promise(done=>server.listen(0,'127.0.0.1',done));
  const origin='http://127.0.0.1:'+server.address().port;
  try {
    const client=vm.runInNewContext('('+factory+')',{
      window:{location:{origin}},Headers,FormData,Blob,ArrayBuffer,URL,setTimeout,clearTimeout,
      fetch:(path,options)=>{const url=new URL(path,origin);assert.equal(url.origin,origin);return fetch(url,options)},
      he:()=>token,nt:path=>'/api/v1'+path,Ia:()=>false,Ta:()=>false,le:()=>false,
      oe:()=>({demoMode:false}),T:operation=>operation()
    })({});
    const {component,events}=fixture(client,origin);
    await component.fetchRules();assert.equal(component.rules.length,0);
    await component.addRule();
    assert.equal(events.at(-1)?.[0],'success',JSON.stringify(events));
    assert.equal(component.rules.length,1);assert.equal(rules[0].name,'Private');
    await component.toggleRule(1);assert.equal(component.rules[0].is_active,false);
    await component.deleteRule(1);assert.equal(component.rules.length,0);assert.equal(rules.length,0);
    assert.equal(JSON.stringify(accepted),JSON.stringify(['GET','POST','PATCH','DELETE']));
    assert.equal(rejected,0);
    // Preserve the negative control: absolute URLs omit the token in this
    // released client and must still be refused. Do not weaken the server.
    await assert.rejects(client.post(origin+'/api/v1/message-forwarder/rules',{}),error=>error.response?.status===403);
    assert.equal(rejected,1);
  } finally {server.closeAllConnections();await new Promise(done=>server.close(done))}
});
