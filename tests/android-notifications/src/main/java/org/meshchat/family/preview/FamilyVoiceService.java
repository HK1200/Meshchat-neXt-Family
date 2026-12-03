package org.meshchat.family.preview;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.IBinder;
/** Idle foreground-owner stand-in, without an audio engine. */
public final class FamilyVoiceService extends Service {
    @Override public int onStartCommand(Intent intent, int flags, int id) { startForeground(AppBackgroundNotification.ID, AppBackgroundNotification.build(this), ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING); return START_NOT_STICKY; }
    @Override public IBinder onBind(Intent intent) { return null; }
    @Override public void onDestroy() { AppBackgroundNotification.leaveForeground(this, 6510); super.onDestroy(); }
}
