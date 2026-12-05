"""Execute the exact native readiness script against the observed empty-router shape."""
import json
from pathlib import Path
import re
import subprocess


def test_empty_mounted_router_is_not_ready_but_real_composer_is(tmp_path):
    source=(Path(__file__).resolve().parents[1]/'ios/NextRuntimeProbe/App/NextWebLoadState.swift').read_text()
    script=re.search(r'static let pageReadyScript = """\n(.*?)\n        """',source,re.S)[1]
    path=tmp_path/'readiness.cjs'
    path.write_text('''const vm=require('node:vm'),assert=require('node:assert/strict');
const root={hidden:false,parentElement:null,style:{display:'block',visibility:'visible',opacity:'1'}};
const app={childElementCount:1};
let nodes=[];
function element(kind, text='') {return {hidden:false,parentElement:root,
 style:{display:'block',visibility:'visible',opacity:'1'},
 getClientRects:()=>[{width:400,height:500}],matches:selector=>kind==='textarea',
 childNodes:text?[{nodeType:3,nodeValue:text}]:[]};}
const context=vm.createContext({Node:{TEXT_NODE:3},NodeFilter:{SHOW_ELEMENT:1},
 getComputedStyle:element=>element.style,
 document:{readyState:'complete',getElementById:id=>id==='app'?app:null,
 createTreeWalker:()=>{let index=0;return{nextNode:()=>nodes[index++]??null}}}});
const check=()=>vm.runInContext('(function(){'+''' + json.dumps(script) + '''+'})()',context);
nodes=[element('router')];assert.equal(check(),false,'A mounted but empty router was accepted');
nodes=[element('textarea')];assert.equal(check(),true,'The real visible composer was rejected');
root.inert=true;root.ariaHidden=true;assert.equal(check(),true,'Native loading suppression must not deadlock readiness');
nodes=[element('paragraph','Synthetic content')];assert.equal(check(),true,'Visible text is valid content');
root.style.opacity='0';assert.equal(check(),false,'Invisible content was accepted');
console.log('Actual native readiness rejects the empty-router regression and accepts visible content');
''')
    result=subprocess.run(['node',str(path)],capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stdout+result.stderr
