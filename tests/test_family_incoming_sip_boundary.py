"""Cross-platform guards while the SIP providers lack verified incoming identity."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_android_rejects_incoming_before_contact_lookup_and_keeps_approved_dial():
    source = (ROOT / "app/src/main/java/com/meshchatnext/sip/SipService.java").read_text()
    reject = source.split('case "incoming":', 1)[1].split('case "calling":', 1)[0]
    assert 'SipEngine.command(3, "");' in reject
    assert 'break;' in reject
    assert all(marker not in reject for marker in (
        "approvedIncomingName(", "FamilySipContacts.", "prepareAudio(", "callState =",
        "Notification.Builder", "FamilyCallGate.acquire", "FamilyIncomingCallActivity",
    ))
    assert "SipEngine.command(2," not in source
    dial = source.split('case "call":', 1)[1].split('case "answer":', 1)[0]
    assert dial.index("outgoing.begin(address)") < dial.index("SipEngine.command(1, target)")
    assert "target -> FamilySipContacts.name(this, target)" in source
    progress = source.split('case "calling":', 1)[1].split('case "ended":', 1)[0]
    assert progress.index("outgoing.approvedName()") < progress.index("callState = value")
    assert "qualityTarget" not in progress


def test_ios_rejects_specific_unverified_call_and_keeps_approved_dial():
    source = (ROOT / "ios/FamilyLive/FamilySIP.swift").read_text()
    reject = source.split('case "incoming":', 1)[1].split('case "calling",', 1)[0]
    assert "nativeID.withCString" in reject and "family_sip_call_command(3, nil, $0)" in reject
    assert all(marker not in reject for marker in (
        "approvedName(", "callID =", ".track(", "prepareAudio(", "caller =",
    ))
    assert "command(2," not in source
    assert "answer: { false }" in source
    assert "let approved = contacts.first" in source
    assert 'let raw = approved.addresses["sip"]' in source
    assert "startDirect(id, destination: destination.uri)" in source


def test_android_rechecks_the_dialed_contact_on_edits_and_reconnect():
    source = (ROOT / "app/src/main/java/com/meshchatnext/sip/SipService.java").read_text()
    reconcile = source.split('case "reconcile_contacts":', 1)[1].split('case "status":', 1)[0]
    assert "peer" not in reconcile
    assert "outgoing.approvedName()" in reconcile
    assert "approvedIncomingName" not in source
    stop = source.split("private void stopEngine()", 1)[1].split("private boolean prepareAudio", 1)[0]
    assert "outgoing.clear();" in stop
    assert "outgoing.clear();" in source.split('case "ended":', 1)[1].split('case "audio_error":', 1)[0]


def test_android_outgoing_approval_lifetime(tmp_path):
    policy = ROOT / "app/src/main/java/com/meshchatnext/sip/OutgoingSipCall.java"
    fixture = tmp_path / "CallTest.java"
    fixture.write_text("""
package com.meshchatnext.sip;
import java.util.HashMap;
public class CallTest {
    public static void main(String[] args) {
        String dialed = "sip:1@provider.invalid:5160";
        String other = "sip:2@provider.invalid:5160";
        HashMap<String, String> contacts = new HashMap<>();
        contacts.put(other, "Other");
        OutgoingSipCall call = new OutgoingSipCall(contacts::get);
        if (call.approvedName() != null) throw new AssertionError();
        try { call.begin(dialed); throw new AssertionError(); }
        catch (IllegalArgumentException expected) {}
        contacts.put(dialed, "Original");
        call.begin(dialed);
        try { call.begin(other); throw new AssertionError(); }
        catch (IllegalStateException expected) {}
        contacts.put(dialed, "Renamed");
        if (!"Renamed".equals(call.approvedName())) throw new AssertionError();
        contacts.remove(dialed);
        if (call.approvedName() != null) throw new AssertionError();
        contacts.put(dialed, "Restored");
        if (call.approvedName() != null) throw new AssertionError();
        call.clear();
        if (call.active() || call.approvedName() != null) throw new AssertionError();
        call.begin(other);
        if (!"Other".equals(call.approvedName())) throw new AssertionError();
    }
}
""")
    subprocess.run(["javac", "-d", str(tmp_path), str(policy), str(fixture)], check=True)
    subprocess.run(["java", "-cp", str(tmp_path), "com.meshchatnext.sip.CallTest"], check=True)


def test_android_sip_account_explains_outgoing_only_for_new_and_saved_accounts():
    page = (ROOT / "app/src/main/assets/index.html").read_text()
    start = page.index("function renderSipSettings()")
    renderer = page[start:page.index("function renderLiveDial()", start)]
    script = """
const assert = require("node:assert/strict");
const screen = {}, liveState = {}, $ = () => ({});
const escape = String, sipStatus = () => "Idle";
let account;
function sipAccount() { return account; }
""" + renderer + """
for (account of [{}, {id: "empty"}, {id: "saved", has_password: true}]) {
    renderSipSettings();
    const text = screen.innerHTML.replace(/<[^>]*>/g, " ");
    assert.match(text, /Outgoing SIP calls are available for approved contacts/);
    assert.match(text, /Incoming SIP calls are blocked/);
    assert.doesNotMatch(text, /incoming and outgoing calls/i);
    assert.equal(screen.innerHTML.includes('id="sip-connect"'), Boolean(account.id));
    assert.equal(text.includes('Leave blank to keep the saved password.'), Boolean(account.has_password));
    assert.equal(screen.innerHTML.includes('aria-describedby="sip-password-help"'), Boolean(account.has_password));
}
"""
    subprocess.run(["node", "-e", script], check=True, timeout=15)
