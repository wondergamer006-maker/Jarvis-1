import os
FILES = {}

FILES["settings.gradle"] = r"""pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = 'Jarvis'
include ':app'
"""

FILES["build.gradle"] = r"""plugins { id 'com.android.application' version '8.5.2' apply false }
"""

FILES["gradle.properties"] = r"""org.gradle.jvmargs=-Xmx2g
android.useAndroidX=false
"""

FILES["app/build.gradle"] = r"""plugins { id 'com.android.application' }
android {
    namespace 'com.jarvis.app'
    compileSdk 34
    defaultConfig {
        applicationId 'com.jarvis.app'
        minSdk 26
        targetSdk 34
        versionCode 1
        versionName '1.0'
    }
    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
    lint { abortOnError false }
}
"""

FILES["app/src/main/AndroidManifest.xml"] = r"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET"/>
    <uses-permission android:name="android.permission.RECORD_AUDIO"/>
    <uses-permission android:name="android.permission.READ_CONTACTS"/>
    <uses-permission android:name="android.permission.CALL_PHONE"/>
    <uses-permission android:name="com.android.alarm.permission.SET_ALARM"/>
    <queries>
        <intent><action android:name="android.speech.RecognitionService"/></intent>
        <intent><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent>
    </queries>
    <application android:label="Jarvis" android:allowBackup="false"
        android:theme="@android:style/Theme.Material.NoActionBar">
        <activity android:name=".MainActivity" android:exported="true"
            android:screenOrientation="portrait">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>
</manifest>
"""

FILES["app/src/main/java/com/jarvis/app/MainActivity.java"] = r"""package com.jarvis.app;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.database.Cursor;
import android.graphics.Canvas;
import android.graphics.DashPathEffect;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.hardware.camera2.CameraManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.AlarmClock;
import android.provider.ContactsContract;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Date;
import java.util.List;
import java.util.Locale;

public class MainActivity extends Activity implements RecognitionListener {
    static final String MODEL = "claude-sonnet-5-5";
    static final int CY = 0xFF19F0FF;

    Hud hud;
    TextView caption;
    Button wakeBtn;
    SpeechRecognizer sr;
    TextToSpeech tts;
    boolean ttsReady = false;
    final Handler ui = new Handler(Looper.getMainLooper());
    String state = "idle", pendingUser = "", lastErr = "";
    boolean wake = false, wakeMode = false, listenAfterSpeak = false;
    JSONArray hist = new JSONArray();
    SharedPreferences prefs;
    float dens;

    int dp(int v) { return Math.round(v * dens); }

    Button btn(String t) {
        Button b = new Button(this);
        b.setText(t);
        b.setTextColor(CY);
        b.setTextSize(13);
        b.setAllCaps(true);
        GradientDrawable g = new GradientDrawable();
        g.setColor(0x2219F0FF);
        g.setStroke(dp(1), CY);
        b.setBackground(g);
        return b;
    }

    LinearLayout.LayoutParams rowLp() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, dp(48), 1f);
        lp.setMargins(dp(4), dp(8), dp(4), 0);
        return lp;
    }

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("jarvis", MODE_PRIVATE);
        dens = getResources().getDisplayMetrics().density;
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setStatusBarColor(0xFF01060A);
        getWindow().setNavigationBarColor(0xFF01060A);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xFF01060A);
        hud = new Hud(this);
        root.addView(hud, new FrameLayout.LayoutParams(-1, -1));

        LinearLayout bottom = new LinearLayout(this);
        bottom.setOrientation(LinearLayout.VERTICAL);
        bottom.setPadding(dp(16), 0, dp(16), dp(16));
        caption = new TextView(this);
        caption.setTextColor(0xFFC9FBFF);
        caption.setTextSize(17);
        caption.setGravity(Gravity.CENTER);
        caption.setTypeface(Typeface.MONOSPACE);
        caption.setMaxLines(7);
        caption.setMinHeight(dp(110));
        caption.setText("Good evening, sir. Tap the reactor and speak to me.");
        bottom.addView(caption, new LinearLayout.LayoutParams(-1, -2));
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        wakeBtn = btn("WAKE WORD: OFF");
        Button keyBtn = btn("API KEY");
        row.addView(wakeBtn, rowLp());
        row.addView(keyBtn, rowLp());
        bottom.addView(row, new LinearLayout.LayoutParams(-1, -2));
        root.addView(bottom, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM));
        setContentView(root);

        wakeBtn.setOnClickListener(v -> toggleWake());
        keyBtn.setOnClickListener(v -> askKey());

        if (SpeechRecognizer.isRecognitionAvailable(this)) {
            sr = SpeechRecognizer.createSpeechRecognizer(this);
            sr.setRecognitionListener(this);
        }
        tts = new TextToSpeech(this, status -> {
            if (status == TextToSpeech.SUCCESS) {
                tts.setLanguage(Locale.UK);
                tts.setPitch(0.85f);
                tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                    @Override public void onStart(String id) { }
                    @Override public void onDone(String id) { ui.post(() -> spoken()); }
                    @Override public void onError(String id) { ui.post(() -> spoken()); }
                });
                ttsReady = true;
            }
        });

        List<String> need = new ArrayList<>();
        String[] perms = {Manifest.permission.RECORD_AUDIO, Manifest.permission.READ_CONTACTS, Manifest.permission.CALL_PHONE};
        for (String p : perms) if (checkSelfPermission(p) != PackageManager.PERMISSION_GRANTED) need.add(p);
        if (!need.isEmpty()) requestPermissions(need.toArray(new String[0]), 1);
        if (prefs.getString("key", "").isEmpty()) askKey();
    }

    void askKey() {
        final EditText et = new EditText(this);
        et.setHint("sk-ant-...");
        et.setText(prefs.getString("key", ""));
        new AlertDialog.Builder(this)
            .setTitle("Anthropic API key")
            .setView(et)
            .setPositiveButton("Save", (d, w) -> prefs.edit().putString("key", et.getText().toString().trim()).apply())
            .setNegativeButton("Cancel", null)
            .show();
    }

    // ---------- state ----------
    void setState(String s) { state = s; hud.invalidate(); }
    void say(String t) { caption.setText(t); }

    void toggleWake() {
        wake = !wake;
        wakeBtn.setText(wake ? "WAKE WORD: ON" : "WAKE WORD: OFF");
        if (wake) {
            say("Say \"Jarvis\" followed by your request, sir.");
            if (state.equals("idle")) startWake();
        } else {
            wakeMode = false;
            if (sr != null) sr.cancel();
            if (state.equals("waking") || state.equals("listening")) setState("idle");
        }
    }

    void backToIdle() {
        if (wake) startWake(); else setState("idle");
    }

    void startWake() { beginRecognition("waking"); }

    void restartWake() {
        ui.postDelayed(() -> {
            if (wake && wakeMode && (state.equals("waking") || state.equals("idle"))) beginRecognition("waking");
        }, 500);
    }

    void beginRecognition(String st) {
        if (sr == null) { say("Speech recognition isn't available on this phone, sir."); setState("idle"); return; }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 1);
            setState("idle");
            return;
        }
        sr.cancel();
        wakeMode = st.equals("waking");
        setState(st);
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        i.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
        i.putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, getPackageName());
        sr.startListening(i);
    }

    void onReactorTap() {
        if (state.equals("speaking")) { if (tts != null) tts.stop(); listenAfterSpeak = false; backToIdle(); return; }
        if (state.equals("thinking")) return;
        if (state.equals("listening")) { if (sr != null) sr.stopListening(); return; }
        if (state.equals("waking")) { wakeMode = false; }
        beginRecognition("listening");
    }

    // ---------- RecognitionListener ----------
    @Override public void onReadyForSpeech(Bundle p) { }
    @Override public void onBeginningOfSpeech() { }
    @Override public void onRmsChanged(float v) { }
    @Override public void onBufferReceived(byte[] b) { }
    @Override public void onEndOfSpeech() { }
    @Override public void onEvent(int t, Bundle b) { }

    @Override public void onPartialResults(Bundle b) {
        if (wakeMode) return;
        ArrayList<String> l = b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        if (l != null && !l.isEmpty()) say("\u201c" + l.get(0) + "\u201d");
    }

    @Override public void onError(int err) {
        if (wakeMode) { restartWake(); return; }
        if (!state.equals("listening")) return;
        if (err == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 1);
            say("I need microphone permission, sir.");
        } else if (err == SpeechRecognizer.ERROR_NO_MATCH || err == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) {
            say("I didn't catch that, sir.");
        } else {
            say("Speech error " + err + ", sir.");
        }
        backToIdle();
    }

    @Override public void onResults(Bundle b) {
        ArrayList<String> l = b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        String text = (l != null && !l.isEmpty()) ? l.get(0) : "";
        if (wakeMode) {
            int k = text.toLowerCase(Locale.ROOT).indexOf("jarvis");
            if (k >= 0) {
                wakeMode = false;
                String cmd = text.substring(k + 6).replaceFirst("^[\\s,.!?]+", "").trim();
                if (cmd.length() > 2) ask(cmd);
                else { say("Yes, sir?"); speak("Yes, sir?", true); }
            } else {
                restartWake();
            }
            return;
        }
        if (text.trim().isEmpty()) { say("I didn't catch that, sir."); backToIdle(); return; }
        ask(text);
    }

    // ---------- speaking ----------
    void speak(String text, boolean listenNext) {
        listenAfterSpeak = listenNext;
        if (!ttsReady) { spoken(); return; }
        if (sr != null) sr.cancel();
        setState("speaking");
        tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "j" + System.nanoTime());
    }

    void spoken() {
        if (!state.equals("speaking")) return;
        if (listenAfterSpeak) { listenAfterSpeak = false; beginRecognition("listening"); }
        else backToIdle();
    }

    // ---------- Claude ----------
    void ask(String text) {
        pendingUser = text;
        say("\u201c" + text + "\u201d");
        setState("thinking");
        new Thread(() -> {
            String reply;
            try { reply = callClaude(text); }
            catch (IllegalStateException e) { reply = "{\"say\":\"Please set your API key first, sir.\"}"; }
            catch (Exception e) {
                String m = lastErr.isEmpty() ? "I seem to have lost the connection, sir." : "Anthropic says: " + lastErr;
                reply = "{\"say\":" + JSONObject.quote(m) + "}";
            }
            final String r = reply;
            ui.post(() -> handleReply(r));
        }).start();
    }

    String systemPrompt() {
        return "You are J.A.R.V.I.S., the witty, calm, loyal British AI butler from the Iron Man films, running as an app on the user's Android phone. "
            + "Address the user as 'sir' or 'ma'am' occasionally. Be dry-humoured and capable. Your reply is spoken aloud. "
            + "The current date and time is " + new Date().toString() + ". "
            + "Reply with ONLY a JSON object: {\"say\":\"1-3 short spoken sentences, no markdown or emoji\",\"actions\":[...]}. "
            + "Use actions only when the user asks for something on the phone. Action objects: "
            + "{\"type\":\"alarm\",\"hour\":7,\"minute\":30,\"label\":\"\"} (24-hour time), "
            + "{\"type\":\"timer\",\"seconds\":300,\"label\":\"\"}, "
            + "{\"type\":\"call\",\"target\":\"contact name or number\"}, "
            + "{\"type\":\"text\",\"target\":\"contact name or number\",\"body\":\"message\"}, "
            + "{\"type\":\"navigate\",\"place\":\"\"}, {\"type\":\"youtube\",\"query\":\"\"}, {\"type\":\"spotify\",\"query\":\"\"}, "
            + "{\"type\":\"flashlight\",\"on\":true}, {\"type\":\"open_app\",\"name\":\"app name\"}, {\"type\":\"web\",\"query\":\"\"}. "
            + "For smart-home requests use open_app with Google Home. Search the web for current information. "
            + "Never claim you did something that has no action.";
    }

    String callClaude(String userText) throws Exception {
        String key = prefs.getString("key", "");
        if (key.isEmpty()) throw new IllegalStateException("nokey");
        JSONArray msgs = new JSONArray();
        for (int i = 0; i < hist.length(); i++) msgs.put(hist.get(i));
        msgs.put(new JSONObject().put("role", "user").put("content", userText));
        lastErr = "";
        String res = post(key, msgs, true);
        if (res == null) res = post(key, msgs, false);
        if (res == null) throw new java.io.IOException("api");
        JSONArray c = new JSONObject(res).getJSONArray("content");
        StringBuilder all = new StringBuilder();
        String best = null;
        for (int i = 0; i < c.length(); i++) {
            JSONObject blk = c.getJSONObject(i);
            if ("text".equals(blk.optString("type"))) {
                String t = blk.optString("text");
                all.append(t);
                if (t.contains("\"say\"")) best = t;
            }
        }
        return best != null ? best : all.toString();
    }

    String post(String key, JSONArray msgs, boolean tools) throws Exception {
        JSONObject body = new JSONObject();
        body.put("model", MODEL).put("max_tokens", 1024).put("system", systemPrompt()).put("messages", msgs);
        if (tools) {
            body.put("tools", new JSONArray().put(new JSONObject()
                .put("type", "web_search_20250305").put("name", "web_search").put("max_uses", 3)));
        }
        HttpURLConnection h = (HttpURLConnection) new URL("https://api.anthropic.com/v1/messages").openConnection();
        h.setRequestMethod("POST");
        h.setConnectTimeout(20000);
        h.setReadTimeout(60000);
        h.setDoOutput(true);
        h.setRequestProperty("content-type", "application/json");
        h.setRequestProperty("x-api-key", key);
        h.setRequestProperty("anthropic-version", "2023-06-01");
        OutputStream os = h.getOutputStream();
        os.write(body.toString().getBytes("UTF-8"));
        os.close();
        int code = h.getResponseCode();
        InputStream is = code >= 200 && code < 300 ? h.getInputStream() : h.getErrorStream();
        StringBuilder sb = new StringBuilder();
        if (is != null) {
            BufferedReader br = new BufferedReader(new InputStreamReader(is, "UTF-8"));
            String ln;
            while ((ln = br.readLine()) != null) sb.append(ln);
            br.close();
        }
        if (code == 200) return sb.toString();
        String s = sb.toString();
        lastErr = code + " " + (s.length() > 140 ? s.substring(0, 140) : s);
        return null;
    }

    void handleReply(String raw) {
        String say = raw;
        JSONArray acts = null;
        try {
            int s = raw.indexOf('{'), e = raw.lastIndexOf('}');
            JSONObject j = new JSONObject(raw.substring(s, e + 1));
            say = j.optString("say", raw);
            acts = j.optJSONArray("actions");
        } catch (Exception ex) { }
        try {
            hist.put(new JSONObject().put("role", "user").put("content", pendingUser));
            hist.put(new JSONObject().put("role", "assistant").put("content", say));
            while (hist.length() > 12) { hist.remove(0); hist.remove(0); }
        } catch (Exception ex) { }
        say(say);
        if (acts != null) {
            for (int i = 0; i < acts.length(); i++) {
                try { run(acts.getJSONObject(i)); } catch (Exception ex) { say("That didn't work, sir: " + ex.getMessage()); }
            }
        }
        speak(say, false);
    }

    // ---------- phone actions ----------
    String enc(String s) throws Exception { return URLEncoder.encode(s, "UTF-8"); }

    void go(Intent i) {
        try { startActivity(i); } catch (Exception e) { say("I couldn't open that, sir."); }
    }

    String resolveNumber(String target) {
        if (target == null) return null;
        if (target.matches("^[+0-9 ()\\-]{5,}$")) return target.replaceAll("[^+0-9]", "");
        if (checkSelfPermission(Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) return null;
        Cursor c = getContentResolver().query(ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
            new String[]{ContactsContract.CommonDataKinds.Phone.NUMBER},
            ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " LIKE ?",
            new String[]{"%" + target + "%"}, null);
        String num = null;
        if (c != null) { if (c.moveToFirst()) num = c.getString(0); c.close(); }
        return num;
    }

    void run(JSONObject a) throws Exception {
        String t = a.optString("type");
        switch (t) {
            case "alarm": {
                Intent i = new Intent(AlarmClock.ACTION_SET_ALARM)
                    .putExtra(AlarmClock.EXTRA_HOUR, a.optInt("hour"))
                    .putExtra(AlarmClock.EXTRA_MINUTES, a.optInt("minute"))
                    .putExtra(AlarmClock.EXTRA_MESSAGE, a.optString("label", "Jarvis"))
                    .putExtra(AlarmClock.EXTRA_SKIP_UI, true);
                go(i); break;
            }
            case "timer": {
                Intent i = new Intent(AlarmClock.ACTION_SET_TIMER)
                    .putExtra(AlarmClock.EXTRA_LENGTH, a.optInt("seconds", 60))
                    .putExtra(AlarmClock.EXTRA_MESSAGE, a.optString("label", "Jarvis"))
                    .putExtra(AlarmClock.EXTRA_SKIP_UI, true);
                go(i); break;
            }
            case "call": {
                String n = resolveNumber(a.optString("target"));
                if (n == null) { say("I couldn't find that number, sir."); break; }
                boolean ok = checkSelfPermission(Manifest.permission.CALL_PHONE) == PackageManager.PERMISSION_GRANTED;
                go(new Intent(ok ? Intent.ACTION_CALL : Intent.ACTION_DIAL, Uri.parse("tel:" + n)));
                break;
            }
            case "text": {
                String n = resolveNumber(a.optString("target"));
                if (n == null) { say("I couldn't find that number, sir."); break; }
                Intent i = new Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + n));
                i.putExtra("sms_body", a.optString("body"));
                go(i); break;
            }
            case "navigate": {
                Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse("google.navigation:q=" + enc(a.optString("place"))));
                i.setPackage("com.google.android.apps.maps");
                go(i); break;
            }
            case "youtube":
                go(new Intent(Intent.ACTION_VIEW, Uri.parse("https://www.youtube.com/results?search_query=" + enc(a.optString("query")))));
                break;
            case "spotify":
                go(new Intent(Intent.ACTION_VIEW, Uri.parse("https://open.spotify.com/search/" + enc(a.optString("query")))));
                break;
            case "web":
                go(new Intent(Intent.ACTION_VIEW, Uri.parse("https://www.google.com/search?q=" + enc(a.optString("query")))));
                break;
            case "flashlight": {
                CameraManager cm = (CameraManager) getSystemService(Context.CAMERA_SERVICE);
                cm.setTorchMode(cm.getCameraIdList()[0], a.optBoolean("on", true));
                break;
            }
            case "open_app": {
                String want = a.optString("name").toLowerCase(Locale.ROOT);
                PackageManager pm = getPackageManager();
                Intent main = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
                boolean done = false;
                for (ResolveInfo ri : pm.queryIntentActivities(main, 0)) {
                    String label = ri.loadLabel(pm).toString().toLowerCase(Locale.ROOT);
                    if (label.contains(want) || want.contains(label)) {
                        Intent li = pm.getLaunchIntentForPackage(ri.activityInfo.packageName);
                        if (li != null) { go(li); done = true; break; }
                    }
                }
                if (!done) say("I couldn't find that app, sir.");
                break;
            }
            default:
                break;
        }
    }

    // ---------- lifecycle ----------
    @Override protected void onPause() {
        super.onPause();
        if (sr != null) sr.cancel();
        wakeMode = false;
        if (state.equals("waking") || state.equals("listening")) setState("idle");
    }

    @Override protected void onResume() {
        super.onResume();
        if (wake && state.equals("idle")) startWake();
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        if (sr != null) sr.destroy();
        if (tts != null) tts.shutdown();
    }

    // ---------- HUD ----------
    class Hud extends View {
        final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        float ang = 0;
        long last = System.nanoTime();

        Hud(Context c) { super(c); }

        void ring(Canvas c, float cx, float cy, float r, float sw, float[] dash, float rot, int col, int alpha) {
            p.reset();
            p.setAntiAlias(true);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(sw);
            p.setColor(col);
            p.setAlpha(alpha);
            if (dash != null) p.setPathEffect(new DashPathEffect(dash, 0));
            c.save();
            c.rotate(rot, cx, cy);
            c.drawCircle(cx, cy, r, p);
            c.restore();
        }

        @Override protected void onDraw(Canvas c) {
            long now = System.nanoTime();
            float dt = (now - last) / 1e9f;
            last = now;
            float sp = state.equals("listening") ? 6f : (state.equals("thinking") || state.equals("speaking")) ? 3.5f : 1f;
            ang += dt * sp * 18f;
            if (ang > 3600) ang -= 3600;
            int w = getWidth(), h = getHeight();
            float cx = w / 2f, cy = h * 0.33f, R = Math.min(w * 0.44f, h * 0.27f);
            float u = R / 100f;
            c.drawColor(0xFF01060A);
            p.reset();
            p.setAntiAlias(true);
            p.setShader(new RadialGradient(cx, cy, R * 1.9f, 0x66087a90, 0x00000000, Shader.TileMode.CLAMP));
            c.drawCircle(cx, cy, R * 1.9f, p);
            p.setShader(null);

            ring(c, cx, cy, 97 * u, 6 * u, new float[]{1.2f * u, 4.2f * u}, ang * 0.4f, CY, 200);
            ring(c, cx, cy, 90 * u, 0.8f * u, null, 0, CY, 170);
            p.reset();
            p.setAntiAlias(true);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(3 * u);
            p.setColor(0xFFFF2A2A);
            p.setStrokeCap(Paint.Cap.ROUND);
            c.drawArc(new RectF(cx - 83 * u, cy - 83 * u, cx + 83 * u, cy + 83 * u), -ang * 0.8f, 50f, false, p);
            ring(c, cx, cy, 83 * u, 1.6f * u, new float[]{3 * u, 9 * u}, -ang * 0.8f, CY, 150);
            ring(c, cx, cy, 71 * u, 9 * u, new float[]{48 * u, 10 * u}, ang * 1.2f, CY, 210);
            ring(c, cx, cy, 58 * u, 1.4f * u, null, 0, CY, 255);
            ring(c, cx, cy, 50 * u, 5 * u, new float[]{20 * u, 6 * u, 4 * u, 6 * u}, -ang * 1.5f, CY, 230);
            ring(c, cx, cy, 38 * u, 3 * u, null, 0, 0xFF7FF6FF, 255);

            double speed = state.equals("idle") || state.equals("waking") ? 2.4 : 7.0;
            float pulse = 1f + 0.08f * (float) Math.sin(now / 1e9 * speed);
            p.reset();
            p.setAntiAlias(true);
            p.setShader(new RadialGradient(cx, cy, 30 * u * pulse,
                new int[]{0xFFFFFFFF, 0xFF7FF6FF, 0xFF0A8FD0, 0xFF05304A},
                new float[]{0f, .35f, .7f, 1f}, Shader.TileMode.CLAMP));
            c.drawCircle(cx, cy, 30 * u * pulse, p);

            p.reset();
            p.setAntiAlias(true);
            p.setTypeface(Typeface.MONOSPACE);
            p.setColor(CY);
            p.setTextAlign(Paint.Align.CENTER);
            p.setTextSize(14 * dens);
            p.setLetterSpacing(0.4f);
            c.drawText("J.A.R.V.I.S.", cx, 28 * dens, p);
            Calendar k = Calendar.getInstance();
            String tm = String.format(Locale.US, "%02d:%02d", k.get(Calendar.HOUR_OF_DAY), k.get(Calendar.MINUTE));
            p.setLetterSpacing(0f);
            p.setTextSize(30 * dens);
            c.drawText(tm, cx, 62 * dens, p);
            p.setTextSize(12 * dens);
            c.drawText(new java.text.SimpleDateFormat("EEEE, MMM d", Locale.US).format(new Date()), cx, 82 * dens, p);

            String label;
            switch (state) {
                case "listening": label = "LISTENING..."; break;
                case "thinking": label = "PROCESSING..."; break;
                case "speaking": label = "SPEAKING..."; break;
                case "waking": label = "SAY \"JARVIS\""; break;
                default: label = "ONLINE - TAP THE REACTOR"; break;
            }
            p.setTextSize(13 * dens);
            p.setLetterSpacing(0.2f);
            c.drawText(label, cx, cy + R + 34 * dens, p);
            postInvalidateOnAnimation();
        }

        @Override public boolean onTouchEvent(MotionEvent e) {
            if (e.getAction() == MotionEvent.ACTION_DOWN) return true;
            if (e.getAction() == MotionEvent.ACTION_UP) { onReactorTap(); return true; }
            return super.onTouchEvent(e);
        }
    }
}
"""

for path, content in FILES.items():
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
print("Generated", len(FILES), "files")
