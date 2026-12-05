# SPDX-License-Identifier: 0BSD
"""Adapt the exact released RNCP page to iOS-selected files and native exports."""
import hashlib
from pathlib import Path

CHUNK = 'assets/RNCPPage-BoNc1rMZ.js'
SHA256 = '4c1a1a8de9390bb586563d2d5c8c5d4431b8825ac3d8431db90c9cb3c43341f0'
UPLOAD_BEFORE = 'async onWebSendFilePicked(e){const s=e.target.files?.[0];if(e.target.value="",!s||this.importInProgress||this.sendInProgress)return;if(!s.size||s.size>this.importLimit)return void(this.importError=this.$t("rncp.import_size_limit",{mib:Math.floor(this.importLimit/1048576)}));const t=new AbortController;this.importController=t,this.importInProgress=!0,this.importError=null;try{const e=new FormData;e.append("file",s);const i=await function(e,...s){return window.api.post(o("/rncp/upload"),e,...s)}(e,{signal:t.signal,timeout:0});if(this.importsDisposed)return;this.sendFilePath=i.data.file_path}catch(i){this.importsDisposed||t.signal.aborted||(this.importError=i.response?.data?.message||this.$t("rncp.import_failed"))}finally{this.importsDisposed||(this.importInProgress=!1,this.importController=null,await this.loadImportedFiles())}}'
UPLOAD_AFTER = UPLOAD_BEFORE.replace('this.importController=t', 'this.sendFilePath="",this.importController=t')
FILES_BEFORE = 'async openReceiveDirectory(){this.receiveDirectory||await this.syncListenerStatusFromServer(),this.receiveDirectory&&(await r.openDirectoryOrCopy(this.receiveDirectory,()=>d.success(this.$t("common.copied")))||s.alert(this.receiveDirectory))}'
FILES_AFTER = 'async openReceiveDirectory(){try{await __nextShowRNCPFiles()}catch(e){await s.alert(e.response?.data?.message||e.message||"Could not load received files.")}}'
SAVE_BEFORE = 'async pickFetchSaveDirectory(){const e=await r.pickDirectory();if(e)return void(this.fetchSavePath=e);if(r.isElectron())return;const t=await s.prompt(this.$t("rncp.web_save_path_prompt"));null!=t&&String(t).trim()&&(this.fetchSavePath=String(t).trim())}'
SAVE_AFTER = 'async pickFetchSaveDirectory(){await this.syncListenerStatusFromServer();this.fetchSavePath=this.receiveDirectory||null;await s.alert("Fetched files are saved in Received files. Open that folder to share or save a copy.")}'

SEND_AFTER = 'timeout:this.sendTimeout,no_compress:this.sendNoCompress},{timeout:0})'
FETCH_AFTER = 'save_path:this.fetchSavePath||null,allow_overwrite:this.fetchAllowOverwrite},{timeout:0})'


def rewrite(source):
    for marker in (SEND_AFTER, FETCH_AFTER):
        if source.count(marker) != 1: raise ValueError("The released RNCP transfer-lifetime protection changed")
    for before, after in ((UPLOAD_BEFORE, UPLOAD_AFTER), (FILES_BEFORE, FILES_AFTER), (SAVE_BEFORE, SAVE_AFTER)):
        if source.count(before) != 1: raise ValueError('The pinned RNCP file controls changed; review native file handling')
        source = source.replace(before, after)
    return source + '\n' + Path(__file__).with_name('native-rncp-files.mjs').read_text()


def stage(folder):
    path = Path(folder) / CHUNK
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256: raise ValueError('The pinned RNCP frontend checksum changed')
    path.write_text(rewrite(data.decode()))


if __name__ == '__main__':
    import sys
    stage(sys.argv[1])
