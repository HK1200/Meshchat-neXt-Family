package org.meshchat.family.preview;

import android.app.ActivityManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.util.AtomicFile;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;

/** All idle foreground services and location sharing use one system notification. */
public final class AppBackgroundNotification {
    public static final int ID = 6411;
    private static final int LEGACY_LOCATION_ID = 41;
    private static final String CHANNEL = "family_connection_status";
    private static final String LOCATION_STATUS = "background-location-active";
    private static final Object STATUS_LOCK = new Object();
    private static final String[] SERVICES = {
        "org.meshchat.family.preview.FamilyService",
        "org.meshchat.family.preview.FamilyVoiceService",
        "com.meshchatnext.sip.SipService"
    };

    private AppBackgroundNotification() {}

    public static Notification build(Context context) {
        return build(context, isLocationSharing(context));
    }

    static Notification build(Context context, boolean sharingLocation) {
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL, "Connection status",
                NotificationManager.IMPORTANCE_LOW));
        PendingIntent open = PendingIntent.getActivity(context, ID,
                new Intent(context, MainActivity.class),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder builder = new Notification.Builder(context, CHANNEL)
                .setSmallIcon(R.drawable.ic_family)
                .setContentTitle("neXt Family")
                .setContentText(sharingLocation ? "Location sharing active"
                        : "Open Family to see connection status")
                .setOnlyAlertOnce(true)
                .setOngoing(true)
                .setContentIntent(open);
        // The ongoing location indicator must not wait for Android's optional FGS deferral.
        if (Build.VERSION.SDK_INT >= 31)
            builder.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        return builder.build();
    }

    /** Only FamilyService writes this non-secret flag; SIP reads it in its own process. */
    static void setLocationSharing(Context context, boolean active) {
        synchronized (STATUS_LOCK) {
            AtomicFile file = new AtomicFile(new File(context.getFilesDir(), LOCATION_STATUS));
            FileOutputStream stream = null;
            try {
                stream = file.startWrite();
                stream.write(active ? 1 : 0);
                file.finishWrite(stream);
            } catch (java.io.IOException ignored) {
                if (stream != null) file.failWrite(stream);
            }
        }
    }

    private static boolean isLocationSharing(Context context) {
        // A saved flag is meaningful only while its owner is actually in the foreground.
        // It has no time-based expiry: Doze can delay a heartbeat during active sharing.
        if (!isForeground(context, SERVICES[0])) return false;
        try (FileInputStream in = new FileInputStream(new File(context.getFilesDir(), LOCATION_STATUS))) {
            return in.read() == 1 && in.read() == -1;
        } catch (java.io.IOException ignored) {
            return false;
        }
    }

    static void removeLegacyLocation(Context context) {
        context.getSystemService(NotificationManager.class).cancel(LEGACY_LOCATION_ID);
    }

    /** Stopping one owner must not remove the card required by another service. */
    public static void leaveForeground(Service service, int callNotificationId) {
        service.stopForeground(Service.STOP_FOREGROUND_DETACH);
        NotificationManager manager = service.getSystemService(NotificationManager.class);
        if (callNotificationId != ID) manager.cancel(callNotificationId);
        for (String name : SERVICES) {
            if (isForeground(service, name)) {
                manager.notify(ID, build(service));
                return;
            }
        }
        manager.cancel(ID);
    }

    @SuppressWarnings("deprecation")
    private static boolean isForeground(Context context, String className) {
        try {
            ActivityManager manager = context.getSystemService(ActivityManager.class);
            if (manager == null) return false;
            // Android exposes only this app's services; do not inspect other apps.
            for (ActivityManager.RunningServiceInfo service : manager.getRunningServices(100)) {
                if (service.foreground && context.getPackageName().equals(service.service.getPackageName())
                        && className.equals(service.service.getClassName())) return true;
            }
        } catch (RuntimeException ignored) { }
        return false;
    }
}
