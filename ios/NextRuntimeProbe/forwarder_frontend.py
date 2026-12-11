# SPDX-License-Identifier: 0BSD
"""Use committed HTTP results in the checksum-pinned forwarding interface."""

import hashlib
import json
from pathlib import Path

CHUNK = "assets/ForwarderPage-Ddc-0EjJ.js"
SHA256 = "c3e90e6a3e3b6bce1e3116dddb39dbada9759d9751f78f7b86868425837a836e"
DESCRIPTION = "Forward private messages while neXt is running. Pending forwards resume when you reopen the app. Location updates are never forwarded."
METHODS = """onWebsocketReconnected(){this.fetchRules()},
endpoint(){return window.location.origin+"/api/v1/message-forwarder/rules"},
onForwardingRules(e){if(!Array.isArray(e?.rules))throw Error("The forwarding rules could not be read");this.rules=e.rules;this.forwarderStatus=e.runtime?.last_error||""},
async fetchRules(){try{this.onForwardingRules((await window.api.get(this.endpoint())).data)}catch(e){d.error(e?.response?.data?.message||e?.message||this.$t("forwarder.send_failed"))}},
async addRule(){if(this.forwarderBusy)return;const draft={...this.newRule};this.forwarderBusy=true;try{const response=await window.api.post(this.endpoint(),draft);this.onForwardingRules(response.data);if(JSON.stringify(this.newRule)===JSON.stringify(draft)){this.newRule.name="";this.newRule.forward_to_hash="";this.newRule.source_filter_hash=""}d.success(this.$t("forwarder.rule_added"))}catch(e){d.error(e?.response?.data?.message||e?.message||this.$t("forwarder.send_failed"))}finally{this.forwarderBusy=false}},
async deleteRule(id){if(this.forwarderBusy||!await s.confirm(this.$t("forwarder.delete_confirm")))return;this.forwarderBusy=true;try{this.onForwardingRules((await window.api.delete(this.endpoint()+"/"+id)).data);d.success(this.$t("forwarder.rule_deleted"))}catch(e){d.error(e?.response?.data?.message||e?.message||this.$t("forwarder.send_failed"))}finally{this.forwarderBusy=false}},
async toggleRule(id){if(this.forwarderBusy)return;this.forwarderBusy=true;try{this.onForwardingRules((await window.api.patch(this.endpoint()+"/"+id)).data)}catch(e){d.error(e?.response?.data?.message||e?.message||this.$t("forwarder.send_failed"))}finally{this.forwarderBusy=false}}"""


def transform(raw):
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("The pinned forwarding interface changed")
    source = raw.decode()
    start = source.index("methods:{") + len("methods:{")
    end = source.index('}},[["render"', start)
    source = source[:start] + METHODS + source[end:]
    replacements = {
        'ee=["title","onClick"]': 'ee=["title","onClick","aria-label","disabled"]',
        'se=["title","onClick"]': 'se=["title","onClick","aria-label","disabled"]',
        'b(" "+h(e.$t("forwarder.add_button")),1)])': 'b(" "+h(e.$t("forwarder.add_button")),1)],8,["disabled"])',
        "data:()=>({rules:[],": 'data:()=>({rules:[],forwarderBusy:false,forwarderStatus:"",',
        'description:e.$t("tools.forwarder.description")': "description:"
        + json.dumps(DESCRIPTION),
        'type:"text",placeholder:e.$t("forwarder.name_placeholder")': '"aria-label":"Forwarding rule name",type:"text",placeholder:e.$t("forwarder.name_placeholder")',
        'type:"text",placeholder:e.$t("forwarder.destination_placeholder")': '"aria-label":"Forwarding destination",type:"text",placeholder:e.$t("forwarder.destination_placeholder")',
        'type:"text",placeholder:e.$t("forwarder.source_filter_placeholder")': '"aria-label":"Only from sender",type:"text",placeholder:e.$t("forwarder.source_filter_placeholder")',
        "onClick:s[3]||(s[3]=": '"aria-label":"Add forwarding rule",disabled:a.forwarderBusy,onClick:s[3]||(s[3]=',
        "onClick:e=>o.toggleRule(s.id)": '"aria-label":"Toggle forwarding rule "+s.id,disabled:a.forwarderBusy,onClick:e=>o.toggleRule(s.id)',
        "onClick:e=>o.deleteRule(s.id)": '"aria-label":"Delete forwarding rule "+s.id,disabled:a.forwarderBusy,onClick:e=>o.deleteRule(s.id)',
        'x("div",M,h(e.$t("forwarder.active_rules")),1),': 'x("div",M,h(e.$t("forwarder.active_rules")),1),x("p",{role:"status"},h(a.forwarderStatus),1),',
    }
    for before, after in replacements.items():
        if source.count(before) != 1:
            raise ValueError("The pinned forwarding control changed: " + before[:70])
        source = source.replace(before, after)
    return source


def stage(folder):
    path = Path(folder) / CHUNK
    source = transform(path.read_bytes())
    path.write_text(source)
    return dict(
        source_sha256=SHA256,
        staged_sha256=hashlib.sha256(source.encode()).hexdigest(),
        committed_HTTP_results_required=True,
    )


if __name__ == "__main__":
    import sys

    print(json.dumps(stage(sys.argv[1])))
