"""Connect only the reviewed, checksum-pinned chat timer to native GPS sessions."""
import hashlib
from pathlib import Path

CHUNK = 'assets/shared-async-DJUgA1qC.js'
# The prior SIP compatibility step verifies this upstream source without rewriting it.
SHA256 = 'a6d5472eff68f07f0815bdb784d2dd9ddeca98627bd7c218b2aead5c7f79be5a'


def rewrite(source, client):
    start = 'function po(e,t,a){'
    end = 'function ho('
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError('The pinned location controls changed; review the native binding')
    left = source.index(start)
    right = source.index(end, left)
    legacy = source[left:right]
    if not legacy.endswith('}'):
        raise ValueError('Unexpected location function boundary')
    legacy = legacy.replace(start, 'function __nextLegacyLocation(e,t,a){', 1)
    if client.count('export function createNativeLocationClient') != 1:
        raise ValueError('Missing native location client')
    factory = client.replace('export function createNativeLocationClient', 'function __nextCreateNativeLocationClient', 1)
    bridge = '''
const __nextNativeLocations=__nextCreateNativeLocationClient({sessions:mo,
 request:async(method,body)=>{const path="/api/v1/preview/location-sessions"+(method==="GET"?"?summary=1":"");const response=await window.api[method.toLowerCase()](path,body);return response.data;},
 report:(message,type)=>nn.emit(Xt.TOAST,{message,type})});
function po(e,t,a){if(__nextNativeLocations.handles(e,a)){__nextNativeLocations.start(e,t,a);return;}return __nextLegacyLocation(e,t,a);}
'''
    return source[:left] + legacy + factory + bridge + source[right:]


def stage(frontend):
    target = Path(frontend) / CHUNK
    raw = target.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError('The pinned location frontend checksum changed')
    client = Path(__file__).with_name('native-location-client.mjs').read_text()
    target.write_text(rewrite(raw.decode(), client))


if __name__ == '__main__':
    import sys
    stage(sys.argv[1])
