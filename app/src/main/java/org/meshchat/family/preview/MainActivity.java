package org.meshchat.family.preview;

import android.app.Activity;
import com.chaquo.python.Python;
import com.chaquo.python.PyObject;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
import android.view.View;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.*;

/** Native companion host with guardian-controlled radio configuration. */
public class MainActivity extends Activity {
    @Override public boolean dispatchKeyEvent(android.view.KeyEvent event) {
        int key = event.getKeyCode();
        if (key == android.view.KeyEvent.KEYCODE_VOLUME_UP
                || key == android.view.KeyEvent.KEYCODE_VOLUME_DOWN
                || key == android.view.KeyEvent.KEYCODE_VOLUME_MUTE) {
            android.media.AudioManager audio = getSystemService(android.media.AudioManager.class);
            setVolumeControlStream(audio != null && audio.getMode() == android.media.AudioManager.MODE_IN_COMMUNICATION
                    ? android.media.AudioManager.STREAM_VOICE_CALL : android.media.AudioManager.USE_DEFAULT_STREAM_TYPE);
        }
        return super.dispatchKeyEvent(event);
    }

    private static final String HOST = "appassets.androidplatform.net";
    private static final int PICK_FILE = 10;
    private static final int MAP_PICK_FILE = 15;
    private static final int SAVE_MESSAGE_ATTACHMENT = 17;
    private int attachmentContact;
    private int attachmentIndex;
    private String attachmentMessage;
    private static final int MAP_LOCATION_PERMISSION = 17;
    private WebView web;
    private String pendingVoiceAnswer;
    private PyObject runtime;
    private FamilyMapDownload mapDownload;
    private volatile String mapImportToken;
    private boolean guardianPaused;
    private PermissionRequest cameraRequest;
    private volatile String cameraToken="";
    private volatile boolean ownedPermission;
    private final PermissionCheckup permissionCheckup = new PermissionCheckup(this);
    private boolean ownedDocument;
    private final RadioAssociation radioAssociation = new RadioAssociation(this);
    private volatile String mapImportStatus="{\"busy\":false}";
    private final java.util.concurrent.ExecutorService lifecycle=java.util.concurrent.Executors.newSingleThreadExecutor();
    private final java.util.concurrent.ExecutorService statusWorker=java.util.concurrent.Executors.newSingleThreadExecutor();
    private volatile ValueCallback<Uri[]> fileCallback;

    private static final String APPEARANCE_PREFERENCES = "family-appearance";
    private static final String SAVED_THEME = "theme";

    private String savedTheme() {
        String theme = getSharedPreferences(APPEARANCE_PREFERENCES, MODE_PRIVATE)
                .getString(SAVED_THEME, "");
        return "day".equals(theme) || "night".equals(theme) ? theme : "";
    }

    private boolean initialNightMode() {
        String theme = savedTheme();
        if (!theme.isEmpty()) return "night".equals(theme);
        return (getResources().getConfiguration().uiMode & android.content.res.Configuration.UI_MODE_NIGHT_MASK)
                == android.content.res.Configuration.UI_MODE_NIGHT_YES;
    }

    private void setNightMode(boolean night) {
        int color=night ? Color.rgb(25,37,32) : Color.rgb(251,252,247);
        getWindow().setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(color));
        WindowInsetsControllerCompat bars = WindowCompat.getInsetsController(
            getWindow(), getWindow().getDecorView());
        bars.setAppearanceLightStatusBars(!night);
        bars.setAppearanceLightNavigationBars(!night);
        if (web != null) {
            web.setBackgroundColor(color);
            if (web.getParent() instanceof View) ((View) web.getParent()).setBackgroundColor(color);
        }
    }
    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);handleReticulumAnswer(intent);if(intent.getBooleanExtra("openReticulumCall",false)&&web!=null)web.evaluateJavascript("window.familyOpenReticulumCall?.()",null);if(intent.getBooleanExtra("openCall",false)&&web!=null)web.evaluateJavascript("window.familyOpenCall?.()",null);int room=intent.getIntExtra("roomId",0);if(web!=null&&room>0)web.evaluateJavascript("window.familyOpenRoom?.("+room+")",null);int contact=intent.getIntExtra("contactId",0);if(web!=null&&contact>0)web.evaluateJavascript("window.familyOpenContact?.("+contact+")",null);}
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        WindowCompat.enableEdgeToEdge(getWindow());
        FamilyRuntime.allowCalls(this);
        getSystemService(android.app.NotificationManager.class).cancel(FamilyBootReceiver.NOTICE);
        setNightMode(initialNightMode());
        PyObject backend=FamilyRuntime.backend(this);
        runtime=backend;
        mapDownload=new FamilyMapDownload(this,backend);
        // Service startup must use initialized persisted settings, including on
        // a cold launch where no Python backend state existed beforehand.
        org.json.JSONObject startupState=null;boolean setupComplete=false;try{startupState=new org.json.JSONObject(backend.callAttr("request","{\"action\":\"status\"}").toString());setupComplete=startupState.optBoolean("setupComplete");}catch(Exception e){android.util.Log.e("FamilyStartup","Could not read initialized startup settings",e);}
        if(setupComplete)com.meshchatnext.sip.SipController.get(this);
        web = new WebView(this);
        web.addJavascriptInterface(new NativeBridge(this,backend), "FamilyNative");
        android.widget.FrameLayout content = new android.widget.FrameLayout(this);
        content.addView(web, new android.widget.FrameLayout.LayoutParams(-1, -1));
        setContentView(content);
        // Let the parent paint the transparent system-bar regions and keep the
        // actual WebView viewport clear of bars, cutouts and the soft keyboard.
        setNightMode(initialNightMode());
        ViewCompat.setOnApplyWindowInsetsListener(content, (v, insets) -> {
            androidx.core.graphics.Insets visible = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout()
                | WindowInsetsCompat.Type.ime());
            v.setPadding(visible.left, visible.top, visible.right, visible.bottom);
            return WindowInsetsCompat.CONSUMED;
        });
        ViewCompat.requestApplyInsets(content);
        WebSettings settings=web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setGeolocationEnabled(false);
        settings.setSupportMultipleWindows(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                // Keep this preview offline and inside its own asset origin.
                return !isLocal(request.getUrl());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri uri=request.getUrl();
                if(!isLocal(uri))return denied();
                String path=uri.getPath().substring(1);
                if(path.isEmpty())path="index.html";
                if(path.contains("..")||path.contains("\\"))return denied();
                if(path.startsWith("message-photo/")){
                    try {
                        String[] parts=path.split("/");
                        if(parts.length!=4)return denied();
                        PyObject photo=backend.callAttr("attachment_path",Integer.parseInt(parts[1]),
                                parts[2],Integer.parseInt(parts[3]),true);
                        String file=photo.callAttr("__getitem__",0).toString();
                        String mime=photo.callAttr("__getitem__",1).toString();
                        return new WebResourceResponse(mime,null,200,"OK",
                                Collections.singletonMap("X-Content-Type-Options","nosniff"),
                                new java.io.FileInputStream(file));
                    } catch(Exception e) { return denied(); }
                }
                if(path.startsWith("offline-tiles/")){try{String[] parts=path.split("/");if(parts.length!=5)return denied();PyObject tile=backend.callAttr("map_tile",parts[1],Integer.parseInt(parts[2]),Integer.parseInt(parts[3]),Integer.parseInt(parts[4]));if(tile==null)return denied();return new WebResourceResponse(tile.callAttr("__getitem__","mime").toString(),null,new ByteArrayInputStream(tile.callAttr("__getitem__","bytes").toJava(byte[].class)));}catch(Exception e){return denied();}}
                String mime=path.endsWith(".html")?"text/html":path.endsWith(".png")?"image/png":path.endsWith(".json")?"application/json":path.endsWith(".js")?"application/javascript":"application/octet-stream";
                try {
                    Map<String,String> headers=new HashMap<>();
                    headers.put("Content-Security-Policy","default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: blob:; media-src blob:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'");
                    headers.put("X-Content-Type-Options","nosniff");
                    return new WebResourceResponse(mime,"UTF-8",200,"OK",headers,getAssets().open(path));
                } catch(IOException e) {return denied();}
            }
        });
        web.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if(fileCallback!=null)fileCallback.onReceiveValue(null);
                fileCallback=callback;
                Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                String[] accepted=params.getAcceptTypes();
                boolean image=accepted!=null&&accepted.length>0&&accepted[0].startsWith("image/");
                intent.setType(image?"image/*":"*/*");
                intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, params.getMode()==FileChooserParams.MODE_OPEN_MULTIPLE);
                try {startActivityForResult(intent,PICK_FILE);} catch(android.content.ActivityNotFoundException e){fileCallback.onReceiveValue(null);fileCallback=null;}
                return true;
            }
            @Override public void onPermissionRequest(PermissionRequest request){runOnUiThread(()->{
                if(!isLocal(request.getOrigin())||!cameraAllowed()||!java.util.Arrays.equals(request.getResources(),new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE})){request.deny();return;}
                if(checkSelfPermission(android.Manifest.permission.CAMERA)==android.content.pm.PackageManager.PERMISSION_GRANTED)request.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
                else{if(cameraRequest!=null)cameraRequest.deny();cameraRequest=request;ownedPermission=true;requestPermissions(new String[]{android.Manifest.permission.CAMERA},13);}
            });}
            @Override public void onPermissionRequestCanceled(PermissionRequest request){if(cameraRequest==request)cameraRequest=null;}
        });
        web.loadUrl("https://"+HOST+"/index.html");
        if(setupComplete&&startupState!=null&&startupState.optBoolean("messagingEnabled"))startForegroundService(new Intent(this, FamilyService.class));
        try{if(new org.json.JSONObject(backend.callAttr("voice_state").toString()).optBoolean("enabled"))startForegroundService(new Intent(this,FamilyVoiceService.class));}catch(Exception ignored){}
        handleReticulumAnswer(getIntent());
        try{boolean active=new org.json.JSONObject(backend.callAttr("request","{\"action\":\"status\"}").toString()).getJSONObject("location").optBoolean("active");if(active)startForegroundService(new Intent(this,FamilyService.class).putExtra("locationSharing",true));}catch(Exception ignored){}
    }
    private boolean cameraAllowed(){try{return new org.json.JSONObject(runtime.callAttr("request",new org.json.JSONObject().put("action","authorize_camera").put("payload",new org.json.JSONObject().put("token",cameraToken)).toString()).toString()).optBoolean("ok");}catch(Exception e){return false;}}
    private void showCallOverLockscreen(boolean visible) {
        if (android.os.Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(visible);
            setTurnScreenOn(visible);
        } else {
            int flags = android.view.WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
                    | android.view.WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON;
            if (visible) getWindow().addFlags(flags);
            else getWindow().clearFlags(flags);
        }
    }
    private void handleReticulumAnswer(Intent intent) {
        if (!"answerReticulumCall".equals(intent.getAction())) return;
        pendingVoiceAnswer = intent.getStringExtra("callId");
        intent.setAction(null);
        answerPendingReticulumCall();
    }
    private void answerPendingReticulumCall() {
        if (pendingVoiceAnswer == null) return;
        try {
            org.json.JSONObject call = new org.json.JSONObject(runtime.callAttr("voice_state").toString());
            if (!pendingVoiceAnswer.equals(call.optString("call_id")) || !"incoming".equals(call.optString("call_state"))) {
                pendingVoiceAnswer = null;
                return;
            }
        } catch(Exception e) { pendingVoiceAnswer = null; return; }
        showCallOverLockscreen(true);
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
            ownedPermission = true;
            requestPermissions(new String[]{android.Manifest.permission.RECORD_AUDIO},16);
            return;
        }
        String callId = pendingVoiceAnswer;
        pendingVoiceAnswer = null;
        statusWorker.execute(() -> {
            try {
                runtime.callAttr("request",new org.json.JSONObject().put("action","voice_answer").put("payload",new org.json.JSONObject().put("callId",callId)).toString());
                runOnUiThread(() -> { if(web!=null)web.evaluateJavascript("window.familyOpenReticulumCall?.()",null); });
            } catch(Exception e) { android.util.Log.w("FamilyVoice", "Could not answer incoming call", e); }
        });
    }
    public static class NativeBridge {
        private final PyObject backend;
        private final MainActivity activity;
        NativeBridge(MainActivity owner,PyObject module){activity=owner;backend=module;}
        @JavascriptInterface public void saveMessageAttachment(int contact, String message, int index, String name) {
            activity.runOnUiThread(() -> activity.chooseAttachmentDestination(contact, message, index, name));
        }
        @JavascriptInterface public boolean bootRecoveryEnabled() {
            return FamilyBootReceiver.enabled(activity);
        }
        @JavascriptInterface public String savedTheme() {
            return activity.savedTheme();
        }
        @JavascriptInterface public void setNightMode(boolean night) {
            activity.getSharedPreferences(APPEARANCE_PREFERENCES, MODE_PRIVATE).edit()
                    .putString(SAVED_THEME, night ? "night" : "day").apply();
            activity.runOnUiThread(() -> activity.setNightMode(night));
        }
        @JavascriptInterface public void pollStatus(int revision) {
            activity.runOnUiThread(() -> {
                if(activity.web==null)return;
                activity.statusWorker.execute(() -> {
                    String response=org.json.JSONObject.quote(request("{\"action\":\"status\"}"));
                    activity.runOnUiThread(() -> {
                        if(activity.web!=null)activity.web.evaluateJavascript(
                                "window.familyReceiveStatus?.("+revision+","+response+")",null);
                    });
                });
            });
        }
        @JavascriptInterface public void importMap(String token) {
            try {
                org.json.JSONObject command = new org.json.JSONObject().put("action","authorize_map_import")
                        .put("payload",new org.json.JSONObject().put("token",token));
                if (!new org.json.JSONObject(backend.callAttr("request",command.toString()).toString()).optBoolean("ok")) return;
                activity.runOnUiThread(() -> activity.openMapPicker(token));
            } catch (Exception ignored) {}
        }
        @JavascriptInterface public void downloadMap(boolean useLocation) {
            activity.runOnUiThread(() -> activity.startMapDownload(useLocation));
        }
        @JavascriptInterface public String mapDownloadStatus() { return activity.mapDownload.status(); }
        @JavascriptInterface public String mapImportStatus(){return activity.mapImportStatus;}
        @JavascriptInterface public boolean guardianDialogOpen(){return activity.mapImportToken!=null||activity.ownedPermission||activity.permissionCheckup.isRequestInFlight()||activity.fileCallback!=null||activity.radioAssociation.isPending();}
        @JavascriptInterface public String tileSource(int z,int x,int y){try{return backend.callAttr("map_source",z,x,y).toString();}catch(Exception e){return "";}}
        @JavascriptInterface public boolean locationPermissionGranted(){return activity.checkSelfPermission(android.Manifest.permission.ACCESS_COARSE_LOCATION)==android.content.pm.PackageManager.PERMISSION_GRANTED;}
        @JavascriptInterface public void requestLocation(String token){try{org.json.JSONObject payload=new org.json.JSONObject().put("token",token);boolean allowed=new org.json.JSONObject(backend.callAttr("request",new org.json.JSONObject().put("action","authorize_location").put("payload",payload).toString()).toString()).optBoolean("ok");if(allowed)activity.runOnUiThread(()->{activity.ownedPermission=true;activity.requestPermissions(new String[]{android.Manifest.permission.ACCESS_FINE_LOCATION,android.Manifest.permission.ACCESS_COARSE_LOCATION},14);});}catch(Exception ignored){}}
        @JavascriptInterface public boolean authorizeCamera(String token){activity.cameraToken=token;return activity.cameraAllowed();}
        @JavascriptInterface public void requestBluetooth(){if(android.os.Build.VERSION.SDK_INT<31)return;activity.runOnUiThread(()->{activity.ownedPermission=true;activity.requestPermissions(android.os.Build.VERSION.SDK_INT>=31?new String[]{android.Manifest.permission.BLUETOOTH_CONNECT}:new String[]{},12);});}
        @JavascriptInterface public boolean chooseRadio(String token, String type) {
            if (!"meshcore".equals(type) && !"classic".equals(type) && !"ble".equals(type)) return false;
            try {
                org.json.JSONObject payload = new org.json.JSONObject().put("token", token);
                String request = new org.json.JSONObject().put("action", "authorize_radio_picker")
                    .put("payload", payload).toString();
                if (new org.json.JSONObject(backend.callAttr("request", request).toString()).optBoolean("ok")) {
                    activity.runOnUiThread(() -> activity.radioAssociation.start(type));
                    return true;
                }
            } catch (org.json.JSONException ignored) {}
            return false;
        }
        @JavascriptInterface public String radioPickerStatus() { return activity.radioAssociation.status(); }
        @JavascriptInterface public boolean microphoneGranted(){return activity.checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)==android.content.pm.PackageManager.PERMISSION_GRANTED;}
        @JavascriptInterface public void requestMicrophone(){activity.runOnUiThread(()->{activity.ownedPermission=true;activity.requestPermissions(new String[]{android.Manifest.permission.RECORD_AUDIO},16);});}
        @JavascriptInterface public boolean setReticulumSpeaker(String callId,boolean enabled){return FamilyVoiceService.setSpeaker(callId,enabled);}
        @JavascriptInterface public boolean reticulumSpeakerOn(){return FamilyVoiceService.isSpeakerOn();}
        @JavascriptInterface public boolean notificationReticulumCall(){return activity.getIntent().getBooleanExtra("openReticulumCall",false);}
        @JavascriptInterface public boolean notificationCall(){return activity.getIntent().getBooleanExtra("openCall",false);}
        @JavascriptInterface public int notificationRoom(){return activity.getIntent().getIntExtra("roomId",0);}
        @JavascriptInterface public int notificationContact(){return activity.getIntent().getIntExtra("contactId",0);}
        @JavascriptInterface public boolean notificationsEnabled(){return android.os.Build.VERSION.SDK_INT<33||activity.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)==android.content.pm.PackageManager.PERMISSION_GRANTED;}
        @JavascriptInterface public void showPermissionCheckup(String token) {
            try {
                org.json.JSONObject payload = new org.json.JSONObject().put("token", token);
                org.json.JSONObject request = new org.json.JSONObject().put("action", "authorize_permissions").put("payload", payload);
                if (new org.json.JSONObject(backend.callAttr("request", request.toString()).toString()).optBoolean("ok")) {
                    activity.runOnUiThread(activity.permissionCheckup::show);
                }
            } catch (Exception error) {
                android.util.Log.w("FamilyPermissions", "Could not open permission checkup", error);
            }
        }
        @JavascriptInterface public void requestNotifications(){activity.runOnUiThread(()->{if(android.os.Build.VERSION.SDK_INT>=33)activity.requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},11);});}
        @JavascriptInterface public String request(String request){
            try{org.json.JSONObject input=new org.json.JSONObject(request);String action=input.optString("action");
            if (BuildConfig.GOOGLE_PLAY && ("apk_share".equals(action) || "update_install".equals(action)
                    || "update_check".equals(action) || "update_config".equals(action))) {
                return new org.json.JSONObject().put("ok", false)
                        .put("error", "Google Play manages updates for this installation.").toString();
            }
            if ("apk_share".equals(action)) {
                org.json.JSONObject auth = new org.json.JSONObject(input.toString());
                auth.put("action", "authorize_apk_share");
                String response = backend.callAttr("request", auth.toString()).toString();
                if (!new org.json.JSONObject(response).optBoolean("ok")) return response;
                final Intent chooser;
                try {
                    chooser = FamilyApkShare.chooser(activity);
                } catch (java.io.FileNotFoundException unavailable) {
                    return new org.json.JSONObject().put("ok", false)
                            .put("error", "Family could not share this installation. Use the standalone APK from GitHub Releases.")
                            .toString();
                }
                activity.runOnUiThread(() -> activity.startActivity(chooser));
                return response;
            }
            if ("update_install".equals(action)) {
                Intent installer = FamilyUpdates.get(activity).installerIntent(activity);
                if (installer == null) {
                    return new org.json.JSONObject().put("ok", false).put("error", "No Family update is available.").toString();
                }
                activity.runOnUiThread(() -> activity.startActivity(installer));
                return new org.json.JSONObject().put("ok", true).toString();
            }
            if ("update_config".equals(action) || "update_check".equals(action)) {
                org.json.JSONObject payload = input.getJSONObject("payload");
                String check = new org.json.JSONObject().put("action", "authorize_update_config")
                        .put("payload", new org.json.JSONObject().put("token", payload.optString("token"))).toString();
                org.json.JSONObject auth = new org.json.JSONObject(backend.callAttr("request", check).toString());
                if (!auth.optBoolean("ok")) return auth.toString();
                FamilyUpdates updates = FamilyUpdates.get(activity);
                if ("update_check".equals(action)) updates.check(true);
                return new org.json.JSONObject().put("ok", true).put("repository", updates.repository())
                        .put("updates", updates.status()).toString();
            }
            if("call_auto".equals(action)){
                int id=input.getJSONObject("payload").getInt("contactId");
                backend.callAttr("set_network_context",FamilyRuntime.networkContext(activity));
                String sipState=com.meshchatnext.sip.SipController.get(activity).status();
                org.json.JSONArray choices=new org.json.JSONObject(backend.callAttr("call_routes",sipState).toString()).optJSONArray(String.valueOf(id));
                if(choices==null)return "{\"ok\":false,\"error\":\"Call contact is not approved\"}";
                String method="";for(int i=0;i<choices.length();i++)if(choices.getJSONObject(i).optBoolean("automatic")){method=choices.getJSONObject(i).getString("service");break;}
                if(method.isEmpty())return "{\"ok\":false,\"error\":\"No suitable calling connection is available\"}";
                String target=backend.callAttr("approved_call_target",id,method).toString();
                String response=method.equals("sip")?com.meshchatnext.sip.SipController.get(activity).send(new org.json.JSONObject().put("op","call").put("target",target).toString()):backend.callAttr("request",new org.json.JSONObject().put("action","voice_call").put("payload",new org.json.JSONObject().put("contactId",id).put("automatic",true)).toString()).toString();
                org.json.JSONObject result=new org.json.JSONObject(response);result.put("selectedMethod",method);return result.toString();
            }
            if ("boot_config".equals(action)) {
                org.json.JSONObject payload = input.getJSONObject("payload");
                org.json.JSONObject requestAuth = new org.json.JSONObject()
                        .put("action", "authorize_boot_config")
                        .put("payload", new org.json.JSONObject().put("token", payload.optString("token")));
                org.json.JSONObject authorization = new org.json.JSONObject(
                        backend.callAttr("request", requestAuth.toString()).toString());
                if (!authorization.optBoolean("ok")) return authorization.toString();
                if (!(payload.opt("enabled") instanceof Boolean))
                    return new org.json.JSONObject().put("ok", false).put("error", "Choose whether to restart connections.").toString();
                FamilyBootReceiver.setEnabled(activity, payload.getBoolean("enabled"));
                return new org.json.JSONObject().put("ok", true)
                        .put("enabled", FamilyBootReceiver.enabled(activity)).toString();
            }
            if("sip_diagnostics".equals(action)){
                org.json.JSONObject authorization=new org.json.JSONObject(backend.callAttr("request",new org.json.JSONObject().put("action","authorize_camera").put("payload",new org.json.JSONObject().put("token",input.getJSONObject("payload").optString("token"))).toString()).toString());
                if(!authorization.optBoolean("ok"))return authorization.toString();
                return new org.json.JSONObject().put("ok",true).put("sip",new org.json.JSONObject(com.meshchatnext.sip.SipController.get(activity).status())).toString();
            }
            if("sip".equals(action)){
                org.json.JSONObject payload=input.optJSONObject("payload"),command=payload.getJSONObject("command");String op=command.optString("op");
                if(java.util.Arrays.asList("save","remove","connect","disconnect").contains(op)){
                    org.json.JSONObject authorization=new org.json.JSONObject(backend.callAttr("request",new org.json.JSONObject().put("action","authorize_camera").put("payload",new org.json.JSONObject().put("token",payload.optString("token"))).toString()).toString());
                    if(!authorization.optBoolean("ok"))return authorization.toString();
                }else if(!java.util.Arrays.asList("call","answer","hangup","mute","speaker","status").contains(op))return "{\"ok\":false,\"error\":\"Unsupported calling action\"}";
                return com.meshchatnext.sip.SipController.get(activity).send(command.toString());
            }
            String result=backend.callAttr("request",request).toString();
            if("setup".equals(action)&&new org.json.JSONObject(result).optBoolean("ok")){boolean messaging=new org.json.JSONObject(result).optBoolean("messagingEnabled");activity.runOnUiThread(()->{com.meshchatnext.sip.SipController.get(activity);if(messaging)activity.startForegroundService(new Intent(activity,FamilyService.class));});}
            if(java.util.Arrays.asList("peer","rnode","meshcore_config").contains(action)&&new org.json.JSONObject(result).optBoolean("ok")){org.json.JSONObject snapshot=new org.json.JSONObject(result);boolean messaging=snapshot.optBoolean("messagingEnabled")||(snapshot.optJSONObject("location")!=null&&snapshot.getJSONObject("location").optBoolean("active"));activity.runOnUiThread(()->{if(messaging)activity.startForegroundService(new Intent(activity,FamilyService.class));else activity.stopService(new Intent(activity,FamilyService.class));});}
            if("contacts".equals(action)&&new org.json.JSONObject(result).optBoolean("ok"))com.meshchatnext.sip.SipController.get(activity).send("{\"op\":\"reconcile_contacts\"}");
            if("status".equals(action)){org.json.JSONObject state=new org.json.JSONObject(result);org.json.JSONObject voice=state.optJSONObject("voice");if(voice==null||"idle".equals(voice.optString("call_state","idle")))activity.runOnUiThread(()->{activity.showCallOverLockscreen(false);});org.json.JSONObject sip=state.optBoolean("setupComplete")?new org.json.JSONObject(com.meshchatnext.sip.SipController.get(activity).status()):new org.json.JSONObject("{\"enabled\":false,\"registered\":false,\"call_state\":\"idle\",\"accounts\":[]}");sip.remove("_blocked_peer");sip.remove("_blocked_at");backend.callAttr("set_network_context",FamilyRuntime.networkContext(activity));org.json.JSONObject ranked=new org.json.JSONObject(backend.callAttr("call_routes",sip.toString()).toString());sip.remove("route_quality");state.put("sip",sip);state.put("callRoutes",ranked);state.put("googlePlay",BuildConfig.GOOGLE_PLAY);if(!BuildConfig.GOOGLE_PLAY)state.put("updates",FamilyUpdates.get(activity).status());result=state.toString();}
            if(action.startsWith("location_")&&new org.json.JSONObject(result).optBoolean("ok")){boolean active=new org.json.JSONObject(result).getJSONObject("location").optBoolean("active");activity.runOnUiThread(()->activity.startForegroundService(new Intent(activity,FamilyService.class).putExtra("locationSharing",active)));}if(action.startsWith("voice_")&&new org.json.JSONObject(result).optBoolean("ok")&&new org.json.JSONObject(result).has("voice")&&new org.json.JSONObject(result).getJSONObject("voice").optBoolean("enabled"))activity.runOnUiThread(()->activity.startForegroundService(new Intent(activity,FamilyVoiceService.class)));return result;}
            catch(Exception e){return "{\"ok\":false,\"error\":\"Backend unavailable; check app diagnostics\"}";}
        }
    }
    @Override protected void onPause(){
        super.onPause();
        if (!ownedPermission && mapDownload != null) mapDownload.cancelLocation();
        final boolean lockGuardian=fileCallback==null&&!ownedPermission&&!ownedDocument&&!radioAssociation.isPending()&&!permissionCheckup.isRequestInFlight();
        guardianPaused=guardianPaused||lockGuardian;
        if(runtime!=null)lifecycle.execute(()->{try{runtime.callAttr("background",lockGuardian);}catch(Exception ignored){}});
        if(lockGuardian&&web!=null)web.evaluateJavascript("window.dispatchEvent(new Event('family-native-background'))",null);
    }
    @Override protected void onResume(){
        super.onResume();
        if (!BuildConfig.GOOGLE_PLAY) FamilyUpdates.get(this).check(false);
        final boolean relock=guardianPaused;guardianPaused=false;
        lifecycle.execute(()->runOnUiThread(()->{
            if(web!=null){
                if(relock)web.evaluateJavascript("window.dispatchEvent(new Event('family-native-background'))",null);
                web.evaluateJavascript("window.dispatchEvent(new Event('family-native-resume'))",null);
            }
        }));
    }
    private boolean isLocal(Uri uri){return "https".equals(uri.getScheme())&&HOST.equals(uri.getHost());}
    private WebResourceResponse denied(){return new WebResourceResponse("text/plain","UTF-8",404,"Not Found",Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));}
    private void startMapDownload(boolean useLocation) {
        if (useLocation && checkSelfPermission(android.Manifest.permission.ACCESS_COARSE_LOCATION)
                != android.content.pm.PackageManager.PERMISSION_GRANTED) {
            if (ownedPermission) return;
            ownedPermission = true;
            // Region selection needs only an approximate fix. Sharing has its own permission flow.
            requestPermissions(new String[]{android.Manifest.permission.ACCESS_COARSE_LOCATION}, MAP_LOCATION_PERMISSION);
        } else {
            mapDownload.start(useLocation);
        }
    }

    private void openMapPicker(String token) {
        if (ownedDocument || mapImportStatus.contains("\"busy\":true")) return;
        ownedDocument = true;
        mapImportToken = token;
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
        try {
            startActivityForResult(intent, MAP_PICK_FILE);
        } catch (Exception error) {
            ownedDocument = false;
            mapImportToken = null;
            mapImportStatus = "{\"busy\":false,\"error\":\"No file picker available\"}";
        }
    }

    private void importMapFile(Uri uri, String token) {
        mapImportStatus = "{\"busy\":true}";
        new Thread(() -> {
            java.io.File temp = null;
            try {
                String name = "Offline map";
                String[] columns = {android.provider.OpenableColumns.DISPLAY_NAME};
                try (android.database.Cursor cursor = getContentResolver().query(uri, columns, null, null, null)) {
                    if (cursor != null && cursor.moveToFirst()) name = cursor.getString(0);
                }
                java.io.File directory = new java.io.File(getFilesDir(), "family-live/maps");
                if (!directory.isDirectory() && !directory.mkdirs()) throw new IOException("Map storage is unavailable.");
                temp = new java.io.File(directory, "import-" + java.util.UUID.randomUUID() + ".tmp");
                try (java.io.InputStream input = getContentResolver().openInputStream(uri);
                        java.io.FileOutputStream output = new java.io.FileOutputStream(temp)) {
                    byte[] buffer = new byte[65_536];
                    long copied = 0;
                    int count;
                    while ((count = input.read(buffer)) != -1) {
                        copied += count;
                        if (copied > 2L * 1024 * 1024 * 1024) throw new IOException("Choose a map smaller than 2 GB.");
                        output.write(buffer, 0, count);
                    }
                }
                org.json.JSONObject result = new org.json.JSONObject(
                        runtime.callAttr("install_map", temp.getAbsolutePath(), name, token).toString());
                mapImportStatus = result.put("busy", false).toString();
            } catch (Exception error) {
                try {
                    mapImportStatus = new org.json.JSONObject().put("busy", false)
                            .put("error", error.getMessage() == null ? "Map import failed." : error.getMessage()).toString();
                } catch (Exception ignored) {}
            } finally {
                if (temp != null) temp.delete();
            }
        }, "Family-map-import").start();
    }

    private void chooseAttachmentDestination(int contact, String message, int index, String name) {
        if (ownedDocument || message == null || !message.matches("[0-9a-f]{32}")) return;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        String extension = android.webkit.MimeTypeMap.getFileExtensionFromUrl(name);
        String type = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(
                extension.toLowerCase(java.util.Locale.ROOT));
        intent.setType(type == null ? "application/octet-stream" : type);
        intent.putExtra(Intent.EXTRA_TITLE, name);
        attachmentContact = contact;
        attachmentIndex = index;
        attachmentMessage = message;
        ownedDocument = true;
        try {
            startActivityForResult(intent, SAVE_MESSAGE_ATTACHMENT);
        } catch (android.content.ActivityNotFoundException e) {
            ownedDocument = false;
            attachmentMessage = null;
            android.widget.Toast.makeText(this, "No file picker available", android.widget.Toast.LENGTH_SHORT).show();
        }
    }

    private void saveAttachment(Uri uri, int contact, String message, int index) {
        new Thread(() -> {
            String status = "Attachment saved";
            try {
                String path = runtime.callAttr("attachment_path", contact, message, index).toString();
                try (java.io.InputStream input = new java.io.FileInputStream(path);
                     java.io.OutputStream output = getContentResolver().openOutputStream(uri, "w")) {
                    if (output == null) throw new IOException("Could not open the selected file");
                    byte[] buffer = new byte[65536];
                    for (int size; (size = input.read(buffer)) != -1;) output.write(buffer, 0, size);
                }
            } catch (Exception e) {
                status = "Could not save attachment";
            }
            final String result = status;
            runOnUiThread(() -> android.widget.Toast.makeText(this, result, android.widget.Toast.LENGTH_SHORT).show());
        }, "Family-attachment-save").start();
    }

    @Override protected void onActivityResult(int requestCode,int resultCode,Intent data){
        super.onActivityResult(requestCode,resultCode,data);
        if (requestCode == RadioAssociation.REQUEST) {
            radioAssociation.onResult(resultCode, data);
            return;
        }
        if(permissionCheckup.onResult(requestCode))return;
        if (requestCode == SAVE_MESSAGE_ATTACHMENT) {
            ownedDocument = false;
            String message = attachmentMessage;
            attachmentMessage = null;
            if (message != null && resultCode == RESULT_OK && data != null && data.getData() != null) {
                saveAttachment(data.getData(), attachmentContact, message, attachmentIndex);
            }
            return;
        }
        if (requestCode == MAP_PICK_FILE) {
            ownedDocument = false;
            String token = mapImportToken;
            mapImportToken = null;
            if (token != null && resultCode == RESULT_OK && data != null && data.getData() != null) {
                importMapFile(data.getData(), token);
            }
        }
        if(requestCode==PICK_FILE&&fileCallback!=null){
            Uri[] uris=null;
            if(resultCode==RESULT_OK&&data!=null){
                android.content.ClipData clip=data.getClipData();
                if(clip!=null){
                    uris=new Uri[Math.min(clip.getItemCount(),32)];
                    for(int i=0;i<uris.length;i++)uris[i]=clip.getItemAt(i).getUri();
                }else if(data.getData()!=null)uris=new Uri[]{data.getData()};
            }
            fileCallback.onReceiveValue(uris);fileCallback=null;
        }
    }
    @Override public void onRequestPermissionsResult(int requestCode,String[] permissions,int[] grantResults){
        super.onRequestPermissionsResult(requestCode,permissions,grantResults);
        if(permissionCheckup.onResult(requestCode))return;
        if (requestCode == MAP_LOCATION_PERMISSION) {
            ownedPermission = false;
            if (checkSelfPermission(android.Manifest.permission.ACCESS_COARSE_LOCATION)
                    == android.content.pm.PackageManager.PERMISSION_GRANTED) mapDownload.start(true);
            else mapDownload.unavailable();
        }
        if(requestCode==14||requestCode==12||requestCode==16)ownedPermission=false;
        if(requestCode==16&&pendingVoiceAnswer!=null){
            if(grantResults.length>0&&grantResults[0]==android.content.pm.PackageManager.PERMISSION_GRANTED)answerPendingReticulumCall();
            else pendingVoiceAnswer=null;
        }
        if(requestCode==13){ownedPermission=false;PermissionRequest pending=cameraRequest;cameraRequest=null;if(pending!=null){if(grantResults.length>0&&grantResults[0]==android.content.pm.PackageManager.PERMISSION_GRANTED&&cameraAllowed())pending.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});else pending.deny();}}
        if(requestCode==11&&grantResults.length>0&&grantResults[0]==android.content.pm.PackageManager.PERMISSION_GRANTED&&web!=null)web.evaluateJavascript("document.getElementById('notification-permission')?.remove();document.getElementById('home-notifications')?.remove()",null);
    }
    @Override public void onBackPressed(){web.evaluateJavascript("(()=>{const gate=document.getElementById('gate');if(gate.open){gate.close();return true;}const back=document.querySelector('#map-back,#offline-back,#connection-back,#back,#discovery-back,#done');if(back){back.click();return true;}return false;})()",result->{if("false".equals(result))moveTaskToBack(true);});}
    @Override protected void onDestroy(){permissionCheckup.finish();if(cameraRequest!=null){cameraRequest.deny();cameraRequest=null;}if(fileCallback!=null){fileCallback.onReceiveValue(null);fileCallback=null;}if(web!=null){web.loadUrl("about:blank");web.destroy();web=null;}statusWorker.shutdown();lifecycle.shutdown();super.onDestroy();}
}
