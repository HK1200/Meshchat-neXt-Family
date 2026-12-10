# SPDX-License-Identifier: 0BSD
"""Adapt the exact released FileSync page to the app-private iOS folder."""
import hashlib
from pathlib import Path

CHUNK = "assets/RnsFilesyncPage--40SL4SY.js"
SHA256 = "03ea945f4c4bcfc13bda5b4b0fa49f70ac2d2764bae8782e2f2f5ec48e49bfe4"
DOWNLOAD = 'async downloadEntry(e){const s=e?.path;if(s){this.busy=!0;try{const t=await function(...e){return window.api.get(l("/filesync/content"),...e)}({params:{path:s},responseType:"blob"});await n.downloadFromApiResponse(t,e.name||"download"),d.success(this.$t("rns_filesync.download_local_done"))}catch(t){d.error(t?.response?.data?.message||t?.message||this.$t("rns_filesync.error"))}finally{this.busy=!1}}}'
DOWNLOAD_AFTER = 'async downloadEntry(e){const path=e?.path;if(!path)return;this.busy=!0;try{createNativeFilesyncExport(path)}catch(t){d.error(t?.response?.data?.message||t?.message||this.$t("rns_filesync.error"))}finally{this.busy=!1}}'
OPEN = 'async openSyncFolder(){const e=String(this.syncDirectory||"").trim();e&&(await a.openDirectoryOrCopy(e,()=>d.success(this.$t("rns_filesync.path_copied")))||d.info(e))}'

def rewrite(source):
    original='description:e.$t("rns_filesync.description")'
    for before,after in [(DOWNLOAD,DOWNLOAD_AFTER),(OPEN,'async openSyncFolder(){this.activeTab="files",await this.$nextTick(),await this.refreshFileManager()}'),(original,'description:"Sync this app’s chosen folder over Reticulum while neXt is running."')]:
        if source.count(before)!=1: raise ValueError("The pinned FileSync folder controls changed")
        source=source.replace(before,after)
    return source + "\n" + Path(__file__).with_name("native-filesync-export.mjs").read_text()

def stage(folder):
    path=Path(folder)/CHUNK
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=SHA256: raise ValueError("The pinned FileSync frontend changed")
    changed=rewrite(data.decode()).encode();path.write_bytes(changed)
    return dict(source_sha256=SHA256,staged_sha256=hashlib.sha256(changed).hexdigest(),native_file_selection=True,app_private_sync_only=True)

if __name__=="__main__":
    import json,sys
    print(json.dumps(stage(sys.argv[1])))
