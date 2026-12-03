package org.meshchat.family.preview;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.IBinder;
/** A display-only stand-in for the messaging owner; it never requests a GPS fix. */
public final class FamilyService extends Service {
    @Override public void onCreate() { super.onCreate(); show(false); }
    private void show(boolean active) {
        AppBackgroundNotification.setLocationSharing(this, active);
        startForeground(AppBackgroundNotification.ID, AppBackgroundNotification.build(this, active), ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING);
        AppBackgroundNotification.removeLegacyLocation(this);
    }
    @Override public int onStartCommand(Intent intent, int flags, int id) { if (intent != null) show(intent.getBooleanExtra("active", false)); return START_NOT_STICKY; }
    @Override public IBinder onBind(Intent intent) { return null; }
    @Override public void onDestroy() { AppBackgroundNotification.setLocationSharing(this, false); AppBackgroundNotification.leaveForeground(this, AppBackgroundNotification.ID); super.onDestroy(); }
}
