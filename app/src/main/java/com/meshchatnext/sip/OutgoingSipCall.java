package com.meshchatnext.sip;

import java.util.function.Function;

/** Owned by SipService's serial executor, independent of peer events and call statistics. */
final class OutgoingSipCall {
    private final Function<String, String> lookup;
    private String destination;
    private boolean revoked;

    OutgoingSipCall(Function<String, String> lookup) {
        this.lookup = lookup;
    }

    boolean active() {
        return destination != null;
    }

    void begin(String target) {
        if (active()) throw new IllegalStateException("A SIP call is already active");
        if (target == null || target.isEmpty() || lookup.apply(target) == null)
            throw new IllegalArgumentException("This SIP contact is not approved");
        destination = target;
    }

    String approvedName() {
        if (!active() || revoked) return null;
        String name = lookup.apply(destination);
        // Once revoked, a delayed event cannot revive the call while hangup is pending.
        if (name == null) revoked = true;
        return name;
    }

    void clear() {
        destination = null;
        revoked = false;
    }
}
