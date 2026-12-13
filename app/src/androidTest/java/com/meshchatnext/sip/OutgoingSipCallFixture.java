package com.meshchatnext.sip;

import android.content.Context;
import android.content.ContextWrapper;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Exercise the packaged guardian lookup without opening a profile or contacting SIP. */
public final class OutgoingSipCallFixture {
    private static final String ADDRESS = "sip:100@family.invalid:5160";
    private static final String OTHER = "sip:200@family.invalid:5160";

    public static void verify(Context target) throws Exception {
        Path temporary = Files.createTempDirectory(target.getCacheDir().toPath(), "sip-check-");
        Context isolated = new ContextWrapper(target) {
            @Override public File getFilesDir() { return temporary.toFile(); }
        };
        Path directory = temporary.resolve("family-live");
        Path file = directory.resolve("state.json");
        try {
            Files.createDirectory(directory);
            OutgoingSipCall call = new OutgoingSipCall(address -> FamilySipContacts.name(isolated, address));
            String one = contact("One", ADDRESS);
            String other = contact("Other", OTHER);
            save(file, other);
            try {
                call.begin(ADDRESS);
                throw new AssertionError("Unapproved destination accepted");
            } catch (IllegalArgumentException expected) { }
            save(file, one, other);
            call.begin(ADDRESS);
            if (!"One".equals(call.approvedName())) throw new AssertionError("Wrong destination");
            save(file, other);
            if (call.approvedName() != null) throw new AssertionError("Revoked approval survived");
            save(file, one);
            if (call.approvedName() != null) throw new AssertionError("Late event resumed call");
            call.clear();
            call.begin(ADDRESS);
            save(file, one, contact("Duplicate", ADDRESS));
            if (call.approvedName() != null) throw new AssertionError("Ambiguous approval accepted");
            call.clear();
            if (call.active() || call.approvedName() != null) throw new AssertionError("Stale destination");
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
            Files.deleteIfExists(temporary);
        }
    }

    private static String contact(String name, String address) throws Exception {
        return new org.json.JSONObject().put("name", name)
            .put("addresses", new org.json.JSONObject().put("sip", address)).toString();
    }

    private static void save(Path file, String... rows) throws Exception {
        String state = "{\"contacts\":[" + String.join(",", rows) + "]}";
        Files.write(file, state.getBytes(StandardCharsets.UTF_8));
    }

    private OutgoingSipCallFixture() {}
}
