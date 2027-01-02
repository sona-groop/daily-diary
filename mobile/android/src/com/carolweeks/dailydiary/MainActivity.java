// SPDX-License-Identifier: AGPL-3.0-or-later
// Keeper Keyring for Android. Copyright (C) 2026 Carol and Josh (jhdrummer3).
// Shows the pages (assets/www) and gives them the phone's files, reminder and calendar. It never uses the internet; shared notes are handed to the email app.
package com.carolweeks.dailydiary;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PersistableBundle;
import android.provider.CalendarContract;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Calendar;
import java.util.TimeZone;
import org.json.JSONException;
import org.json.JSONObject;

public class MainActivity extends Activity {
    // A made-up https address, served from inside the app, so the browser's locking functions work.
    private static final String HOST = "appassets.dailydiary.local";
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(Math.round(getResources().getConfiguration().fontScale * 100));
        web.setWebViewClient(new Pages());
        web.addJavascriptInterface(new Bridge(), "Native");
        setContentView(web);
        web.loadUrl("https://" + HOST + "/www/index.html");
        Reminder.schedule(this);
    }

    @Override
    protected void onPause() {
        web.evaluateJavascript("window.appPause && void appPause()", null);     // save what is being written
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        web.evaluateJavascript("window.appBack ? appBack() : false", v -> { if (!"true".equals(v)) moveTaskToBack(true); });
    }

    private static final int BACKUP = 2, RESTORE = 3;

    /** The person chose where a backup copy goes, or which one to bring in. */
    @Override
    protected void onActivityResult(int what, int result, Intent data) {
        super.onActivityResult(what, result, data);
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        if (what == BACKUP) {
            boolean ok = false;
            String diary = Files.read(this, "diary.json");
            try (OutputStream out = getContentResolver().openOutputStream(data.getData(), "wt")) {
                if (diary != null && out != null) { out.write(diary.getBytes(StandardCharsets.UTF_8)); ok = true; }
            } catch (IOException | RuntimeException e) { ok = false; }
            web.evaluateJavascript("appBackup('" + (ok ? "done" : "error") + "')", null);
        } else if (what == RESTORE) {
            String text = "?";
            try (InputStream in = getContentResolver().openInputStream(data.getData())) {
                ByteArrayOutputStream all = new ByteArrayOutputStream();
                byte[] part = new byte[8192];
                for (int n; (n = in.read(part)) > 0 && all.size() < 50000000; ) all.write(part, 0, n);
                text = new String(all.toByteArray(), StandardCharsets.UTF_8);
            } catch (IOException | RuntimeException e) { text = "?"; }
            web.evaluateJavascript("appRestore(" + JSONObject.quote(text) + ")", null);
        }
    }

    private String choose(String action, int what, String name) {
        Intent i = new Intent(action).addCategory(Intent.CATEGORY_OPENABLE).setType(what == BACKUP ? "application/json" : "*/*");
        if (name != null) i.putExtra(Intent.EXTRA_TITLE, name);
        try {
            startActivityForResult(i, what);
            return "wait";
        } catch (ActivityNotFoundException e) {
            return what == BACKUP ? "error" : "?";
        }
    }

    /** Serves the pages from inside the app, and nothing else. */
    private class Pages extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            String path = req.getUrl().getPath();
            if (!HOST.equals(req.getUrl().getHost()) || path == null || path.contains(".."))
                return new WebResourceResponse("text/plain", "utf-8", 403, "Blocked", null, null);
            try {
                return new WebResourceResponse(mime(path), "utf-8", getAssets().open(path.substring(1)));
            } catch (IOException e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not found", null, null);
            }
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
            return !HOST.equals(req.getUrl().getHost());
        }

        private String mime(String p) {
            return p.endsWith(".html") ? "text/html" : p.endsWith(".js") ? "application/javascript"
                    : p.endsWith(".css") ? "text/css" : p.endsWith(".wav") ? "audio/wav" : "application/octet-stream";
        }
    }

    private void askForNotifications() {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[] {Manifest.permission.POST_NOTIFICATIONS}, 1);
    }

    /** What the pages can call as window.Native. */
    private class Bridge {
        @JavascriptInterface public String platform() { return "android"; }
        @JavascriptInterface public String load() { return Files.read(MainActivity.this, "diary.json"); }
        @JavascriptInterface public boolean save(String text) { return Files.write(MainActivity.this, "diary.json", text); }
        @JavascriptInterface public String loadSettings() { return Files.read(MainActivity.this, "settings.json"); }

        @JavascriptInterface
        public boolean saveSettings(String text) {
            boolean ok = Files.write(MainActivity.this, "settings.json", text);
            Reminder.schedule(MainActivity.this);
            if (Files.settings(MainActivity.this).optBoolean("reminder")) runOnUiThread(MainActivity.this::askForNotifications);
            return ok;
        }

        @JavascriptInterface
        public boolean remindNow() {
            runOnUiThread(MainActivity.this::askForNotifications);
            Reminder.show(MainActivity.this);
            return true;
        }

        @JavascriptInterface
        public boolean copyText(String text) {
            try {
                getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Keeper Keyring", text));
                return true;
            } catch (RuntimeException e) {      // too long for the phone's clipboard
                return false;
            }
        }

        @JavascriptInterface public String backup(String name) { return choose(Intent.ACTION_CREATE_DOCUMENT, BACKUP, name); }
        @JavascriptInterface public String restore() { return choose(Intent.ACTION_OPEN_DOCUMENT, RESTORE, null); }

        /** Copies a password. Newer phones then do not show it on the screen. */
        @JavascriptInterface
        public boolean copySecret(String text) {
            ClipData clip = ClipData.newPlainText("Keeper Keyring", text);
            PersistableBundle hide = new PersistableBundle();
            hide.putBoolean(Build.VERSION.SDK_INT >= 33 ? ClipDescription.EXTRA_IS_SENSITIVE : "android.content.extra.IS_SENSITIVE", true);
            clip.getDescription().setExtras(hide);
            getSystemService(ClipboardManager.class).setPrimaryClip(clip);
            return true;
        }

        @JavascriptInterface
        public String clipboard() {
            ClipData c = getSystemService(ClipboardManager.class).getPrimaryClip();
            return c == null || c.getItemCount() == 0 ? "" : String.valueOf(c.getItemAt(0).coerceToText(MainActivity.this));
        }

        @JavascriptInterface
        public boolean openMail(String link) {
            if (!link.startsWith("mailto:")) return false;
            try {
                startActivity(new Intent(Intent.ACTION_SENDTO, Uri.parse(link)));
                return true;
            } catch (ActivityNotFoundException e) {
                return false;
            }
        }

        /** Opens the phone's calendar with a yearly birthday filled in. */
        @JavascriptInterface
        public boolean phoneCalendar(String entry) {
            try {
                JSONObject b = new JSONObject(entry);
                String[] d = b.getString("date").split("-");
                Calendar day = Calendar.getInstance(TimeZone.getTimeZone("UTC"));
                day.clear();
                day.set(Integer.parseInt(d[0]), Integer.parseInt(d[1]) - 1, Integer.parseInt(d[2]));
                startActivity(new Intent(Intent.ACTION_INSERT).setData(CalendarContract.Events.CONTENT_URI)
                        .putExtra(CalendarContract.Events.TITLE, b.getString("words"))
                        .putExtra(CalendarContract.EXTRA_EVENT_ALL_DAY, true)
                        .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, day.getTimeInMillis())
                        .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, day.getTimeInMillis() + 86400000L)
                        .putExtra(CalendarContract.Events.RRULE, "FREQ=YEARLY"));
                return true;
            } catch (JSONException | ActivityNotFoundException e) {
                return false;
            }
        }
    }
}
