package org.meshchat.family.preview;

import android.app.Activity;
import android.app.Instrumentation;
import android.app.Notification;
import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.os.Bundle;
import android.os.SystemClock;
import android.service.notification.StatusBarNotification;
import java.io.File;
import java.io.FileOutputStream;
import java.util.HashSet;
import java.util.Set;
import org.json.JSONObject;

/** Tests real Android bookkeeping in an isolated package with synthetic display state. */
public final class FamilyNotificationInstrumentation extends Instrumentation {
    private Context context;
    private NotificationManager manager;
    private int checks;
    @Override public void onCreate(Bundle arguments) { super.onCreate(arguments); start(); }
    private void require(boolean condition, String message) { if (!condition) throw new AssertionError(message); checks++; }
    private void startOwner(Class<?> owner, String key, boolean value) {
        runOnMainSync(() -> context.startForegroundService(new Intent(context, owner).putExtra(key, value)));
    }
    private void stopOwner(Class<?> owner) {
        runOnMainSync(() -> context.stopService(new Intent(context, owner)));
    }
    private Set<Integer> ids() {
        Set<Integer> result = new HashSet<>();
        for (StatusBarNotification entry : manager.getActiveNotifications()) {
            // OxygenOS/Android may add its own expandable container around our alerts.
            // Ignore only that exact system card, never any app notification or duplicate.
            if (entry.getId() == Integer.MAX_VALUE && "ranker_group".equals(entry.getTag()) &&
                    (entry.getNotification().flags & Notification.FLAG_GROUP_SUMMARY) != 0) continue;
            result.add(entry.getId());
        }
        return result;
    }
    private void await(String label, Set<Integer> expected, boolean sharing) {
        long deadline = SystemClock.elapsedRealtime() + 10000;
        do {
            Set<Integer> actual = ids();
            boolean matches = actual.equals(expected);
            if (matches && expected.contains(AppBackgroundNotification.ID)) {
                for (StatusBarNotification entry : manager.getActiveNotifications()) {
                    if (entry.getId() == AppBackgroundNotification.ID) {
                        String text = String.valueOf(entry.getNotification().extras.getCharSequence(Notification.EXTRA_TEXT));
                        matches = text.equals(sharing ? "Location sharing active" : "Open Family to see connection status");
                    }
                }
            }
            if (matches) { checks++; return; }
            SystemClock.sleep(50);
        } while (SystemClock.elapsedRealtime() < deadline);
        StringBuilder details = new StringBuilder();
        for (StatusBarNotification entry : manager.getActiveNotifications()) {
            details.append(entry.getId()).append(":text=").append(entry.getNotification().extras.getCharSequence(Notification.EXTRA_TEXT))
                    .append(":title=").append(entry.getNotification().extras.getCharSequence(Notification.EXTRA_TITLE))
                    .append(":keys=").append(entry.getNotification().extras.keySet()).append("; ");
        }
        throw new AssertionError(label + ": observed " + details);
    }
    @Override public void onStart() {
        Bundle result = new Bundle();
        Activity activity = null;
        try {
            context = getTargetContext();
            require("org.meshchat.family.notificationproof".equals(context.getPackageName()) &&
                    (context.getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0,
                    "Refusing to target a regular app");
            activity = startActivitySync(new Intent(context, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            context = activity.getApplicationContext();
            manager = context.getSystemService(NotificationManager.class);
            require(manager.areNotificationsEnabled(), "Allow this disposable app's notification permission first");
            manager.cancelAll();
            AppBackgroundNotification.setLocationSharing(context, true);
            require(!String.valueOf(AppBackgroundNotification.build(context).extras.getCharSequence(Notification.EXTRA_TEXT)).contains("active"),
                    "A stale flag without its owner must not claim active sharing");
            manager.notify(41, AppBackgroundNotification.build(context));
            startOwner(FamilyService.class, "active", false);
            await("Messaging replaces the legacy card", Set.of(6411), false);
            startOwner(FamilyService.class, "active", true);
            await("Location uses the same card", Set.of(6411), true);
            startOwner(FamilyVoiceService.class, "idle", true);
            await("Idle Reticulum preserves location display", Set.of(6411), true);
            startOwner(com.meshchatnext.sip.SipService.class, "call", false);
            await("Separate SIP process reads the fresh flag", Set.of(6411), true);
            stopOwner(FamilyVoiceService.class);
            await("Stopping voice preserves the shared card", Set.of(6411), true);
            manager.notify(7600, AppBackgroundNotification.build(context, false));
            manager.notify(6401, AppBackgroundNotification.build(context, false));
            startOwner(com.meshchatnext.sip.SipService.class, "call", true);
            await("Active call and private alerts remain distinct", Set.of(6411, 6400, 7600, 6401), true);
            startOwner(FamilyVoiceService.class, "idle", true);
            await("Another idle owner preserves distinct call", Set.of(6411, 6400, 7600, 6401), true);
            stopOwner(FamilyService.class);
            await("Stopping sharing clears the label and preserves alerts", Set.of(6411, 6400, 7600, 6401), false);
            stopOwner(FamilyVoiceService.class);
            await("SIP retains foreground ownership", Set.of(6411, 6400, 7600, 6401), false);
            startOwner(com.meshchatnext.sip.SipService.class, "call", false);
            await("Call ends into the same idle card", Set.of(6411, 7600, 6401), false);
            startOwner(FamilyService.class, "active", true);
            await("Location restarts on the same card", Set.of(6411, 7600, 6401), true);
            stopOwner(com.meshchatnext.sip.SipService.class);
            await("Stopping SIP cannot remove the sharing card", Set.of(6411, 7600, 6401), true);
            // A malformed display file is rejected with bounded reads, without cancelling service state.
            try (FileOutputStream stream = new FileOutputStream(new File(context.getFilesDir(), "background-location-active"))) {
                stream.write(new byte[]{1, 1});
            }
            require(!String.valueOf(AppBackgroundNotification.build(context).extras.getCharSequence(Notification.EXTRA_TEXT)).contains("active"),
                    "Malformed status must not be interpreted as active");
            stopOwner(FamilyService.class);
            await("Final owner removes only the status card", Set.of(7600, 6401), false);
            JSONObject proof = new JSONObject().put("ok", true).put("checks", checks)
                    .put("actual_production_helper", true).put("cross_process_status", true)
                    .put("single_idle_and_location_card", true).put("independent_alerts_preserved", true)
                    .put("different_teardown_orders", true).put("real_calls_or_gps_started", false);
            result.putString("family_notification_proof", proof.toString());
            finish(Activity.RESULT_OK, result);
        } catch (Throwable error) {
            result.putString("failure", error.getClass().getName() + ": " + error.getMessage());
            finish(Activity.RESULT_CANCELED, result);
        } finally {
            if (context != null) {
                stopOwner(FamilyService.class);
                stopOwner(FamilyVoiceService.class);
                stopOwner(com.meshchatnext.sip.SipService.class);
            }
            if (manager != null) manager.cancelAll();
            if (activity != null) { Activity opened = activity; runOnMainSync(opened::finish); }
        }
    }
}
