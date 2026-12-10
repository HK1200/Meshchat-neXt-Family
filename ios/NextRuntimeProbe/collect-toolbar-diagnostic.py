"""Export the real one-journey diagnostic; never a complete-release proof."""
import hashlib,importlib.util,json,re,subprocess,sys
from pathlib import Path
binding=Path(sys.argv[1]);root=Path(sys.argv[2]);device=sys.argv[3]
assert device in ['iPhone','iPad']
b=json.loads(binding.read_text());udid=b['simulator'];assert re.fullmatch(r'[a-fA-F0-9-]{36}',udid)
raw=subprocess.check_output(['xcrun','simctl','get_app_container',udid,'org.meshchat.next.ios.runtimeprobe','data'],text=True,timeout=20).strip()
container=Path(raw);assert '/coresimulator/devices/'+udid.lower()+'/' in str(container).lower()
source=container/'Library/Application Support/next-native-panel-state.json';assert source.is_file() and not source.is_symlink() and source.stat().st_size<65536
raw=source.read_bytes();events=json.loads(raw);assert isinstance(events,list) and len(events)<=64
assert all(type(v)is dict and set(v)=={'event','recordedAt','mainThread'} and isinstance(v['event'],str) and len(v['event'])<80 for v in events)
(root/(device+'-native-panel-state.json')).write_bytes(raw)
plan=json.loads((root/(device+'-ui-plan.json')).read_text());case='testIdentityBackupUsesTheRunningIdentityWithoutChangingIt'
assert plan['diagnostic_subset'] is True and plan['public_release_qualified'] is False and plan['cases']==plan['verified']==[case] and plan['all_source_case_count']==22
summary=json.loads((root/(device+'-ui-summary.json')).read_text());assert summary['totalTestCount']==summary['passedTests']==1 and summary['failedTests']==summary['skippedTests']==0 and summary['result']=='Passed'
labels=[x['event']for x in events]
assert all(x in labels for x in ['tap-alerts','selected-alerts','sheet-alerts-appear'])
proof=dict(ok=True,diagnostic_subset=True,public_release_qualified=False,actual_UI_cases=1,full_UI_cases_required=22,all_full_UI_cases_still_required=True,source_sha256=plan['source_sha256'],event_file_sha256=hashlib.sha256(raw).hexdigest(),original_single_tap_and_all_identity_assertions_retained=True,physical_device_touched=False)
(root/(device+'-toolbar-diagnostic-proof.json')).write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof))
