# SPDX-License-Identifier: 0BSD
"""Adapt the exact released FileSync page to the app-private iOS folder."""
import hashlib
from pathlib import Path

CHUNK = "assets/RnsFilesyncPage-IkvC-AHB.js"
SHA256 = "5a682511c61f40f47317641dec72b3a586dadeb8a234579b8f803a844c66fc92"
DOWNLOAD = 'async downloadEntry(e){const s=e?.path;if(s){this.busy=!0;try{const t=await function(...e){return window.api.get(o("/filesync/content"),...e)}({params:{path:s},responseType:"blob"});await p.downloadFromApiResponse(t,e.name||"download"),d.success(this.$t("rns_filesync.download_local_done"))}catch(t){d.error(t?.response?.data?.message||t?.message||this.$t("rns_filesync.error"))}finally{this.busy=!1}}}'
DOWNLOAD_AFTER = 'async downloadEntry(e){const path=e?.path;if(!path)return;this.busy=!0;try{createNativeFilesyncExport(path)}catch(t){d.error(t?.response?.data?.message||t?.message||this.$t("rns_filesync.error"))}finally{this.busy=!1}}'
OPEN = 'async openSyncFolder(){const e=String(this.syncDirectory||"").trim();e&&(await t.openDirectoryOrCopy(e,()=>d.success(this.$t("rns_filesync.path_copied")))||d.info(e))}'

FOLDER_HELP = "Browse a folder inside neXt or choose Default to use the main sync folder."
ANDROID_PERMISSIONS = (
    'const e="undefined"!=typeof window?window.MeshchatNextAndroid:null;'
    'if(e&&"function"==typeof e.hasAllFilesAccess){let s=!1;'
    'try{s=Boolean(e.hasAllFilesAccess())}catch{s=!1}'
    'if(!s&&"function"==typeof e.requestAllFilesAccess)return e.requestAllFilesAccess(),'
    'void d.info(this.$t("rns_filesync.shared_folder_permission_needed"))}'
)


def rewrite(source):
    # The iOS shared-directory endpoint returns the private sync root. Keep
    # the existing endpoint and stopped-service requirement for this action.
    changes = (
        (DOWNLOAD, DOWNLOAD_AFTER, 1),
        (OPEN, 'async openSyncFolder(){this.activeTab="files",await this.$nextTick(),await this.refreshFileManager()}', 1),
        ('description:e.$t("rns_filesync.description")', 'description:"Sync this app’s chosen folder over Reticulum while neXt is running."', 1),
        ('googlePlayBuild:!0===window.MeshchatNextAndroid?.googlePlayBuild?.()', 'googlePlayBuild:!1', 1),
        (ANDROID_PERMISSIONS, '', 1),
        ('e.$t("rns_filesync.use_shared_folder")', '"Default"', 2),
        ('e.$t("rns_filesync.sync_directory_placeholder")', '"Folder inside neXt"', 1),
        ('e.$t("rns_filesync.sync_directory_help")', f'"{FOLDER_HELP}"', 1),
        ('this.$t("rns_filesync.shared_folder_selected")', '"Main sync folder selected."', 1),
    )
    for before, after, count in changes:
        if source.count(before) != count:
            raise ValueError("The pinned FileSync folder controls changed")
        source = source.replace(before, after)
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
