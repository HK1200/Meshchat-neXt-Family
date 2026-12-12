"""Cross-platform guards while the SIP providers lack verified incoming identity."""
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
    assert dial.index("FamilySipContacts.name(") < dial.index("SipEngine.command(1, target)")
    assert "if (qualityTarget.isEmpty())" in source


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
