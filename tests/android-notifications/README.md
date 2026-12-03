# Android shared status notification regression

This standalone, disposable Android app compiles the actual production
`AppBackgroundNotification.java` directly from its source. Three small foreground
owners stand in for the messaging and call services; one runs in a separate
process. They test Android notification replacement and ownership without starting
Python, making calls, accessing location, pairing radios, or changing regular apps.
The app has no network, Bluetooth, microphone, or location permissions. The location
flag is synthetic display state; this does not qualify real background GPS delivery.

From this directory with the Android SDK configured, run Gradle 8.13
`assembleDebug assembleDebugAndroidTest`. Install both APKs on a test device, open
**Family Notification Test**, and allow its notification permission through Android.
Then run:

```
adb shell am instrument -w org.meshchat.family.notificationproof.test/org.meshchat.family.preview.FamilyNotificationInstrumentation
```

The runner refuses any other package. It verifies one shared card, fresh status
across processes, legacy-card removal, teardown in different orders, independent
message/call alerts, and no stale location label after the owner stops. Android’s
exact `ranker_group` system summary is a container and is excluded from the child
card count; every app-created notification is still checked. Remove both
disposable packages afterward. Actual production service wiring is separately
compiled by the full Family Android build.
