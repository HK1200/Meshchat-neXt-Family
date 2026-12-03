package com.meshchatnext.sip;
import android.app.Notification;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.IBinder;
import org.meshchat.family.preview.AppBackgroundNotification;
import org.meshchat.family.preview.R;
/** Different-process foreground owner. No SIP engine or registration is started. */
public final class SipService extends Service {
    @Override public int onStartCommand(Intent intent, int flags, int id) {
        Notification status = AppBackgroundNotification.build(this);
        boolean call = intent != null && intent.getBooleanExtra("call", false);
        if (call) status = new Notification.Builder(this, "family_connection_status").setSmallIcon(R.drawable.ic_family).setContentTitle("Private call display test").setOngoing(true).setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE).build();
        startForeground(call ? 6400 : AppBackgroundNotification.ID, status, ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING);
        return START_NOT_STICKY;
    }
    @Override public IBinder onBind(Intent intent) { return null; }
    @Override public void onDestroy() { AppBackgroundNotification.leaveForeground(this, 6400); super.onDestroy(); }
}
