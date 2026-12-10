import test from 'node:test';
import assert from 'node:assert/strict';
import { createNativeFilesyncExport } from './native-filesync-export.mjs';

function environment() {
    const events=[];
    const anchor={ click(){ events.push(['click',this.href,this.download]); }, remove(){ events.push(['remove']); } };
    const document={ createElement(tag){ assert.equal(tag,'a');events.push(['create']);return anchor; },
        body:{ appendChild(element){ assert.equal(element,anchor);events.push(['append']); } } };
    return { base:'http://127.0.0.1:55444/#/rns-filesync',document,events,anchor };
}

test('the selected nested file opens the exact native export route once',()=>{
    const env=environment();const url=createNativeFilesyncExport('folder/chosen café.txt',env);
    assert.equal(new URL(url).pathname,'/api/v1/filesync/content');
    assert.deepEqual([...new URL(url).searchParams],[['path','folder/chosen café.txt']]);
    assert.equal(new URL(url).hash,'');
    assert.deepEqual(env.events.map(e=>e[0]),['create','append','click','remove']);
    assert.equal(env.anchor.download,'chosen café.txt');
    assert.equal(env.anchor.hidden,true);
});

test('invalid paths cannot initiate any download or expose another service',()=>{
    for(const path of [null,{},'', '/identity','../identity','folder/../identity','folder//chosen','folder/./chosen','folder\\identity','C:identity','a\0b','a'.repeat(2049),'☃'.repeat(683)]) {
        const env=environment();assert.throws(()=>createNativeFilesyncExport(path,env));assert.deepEqual(env.events,[]);
    }
});

test('a download cannot target another origin, scheme or credentialled URL',()=>{
    for(const base of ['https://127.0.0.1:55444/','http://example.invalid:55444/','http://127.0.0.1/','file:///identity','http://user@127.0.0.1:55444/']) {
        const env=environment();assert.throws(()=>createNativeFilesyncExport('chosen.txt',{...env,base}));assert.deepEqual(env.events,[]);
    }
});

test('a failed native activation removes only its own temporary anchor',()=>{
    const env=environment();env.anchor.click=()=>{throw new Error('cancelled');};
    assert.throws(()=>createNativeFilesyncExport('chosen.txt',env),/cancelled/);
    assert.deepEqual(env.events.map(e=>e[0]),['create','append','remove']);
});
