package pl.ytaudio;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.view.Gravity;
import android.webkit.CookieManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import org.json.JSONObject;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Ten sam interfejs co na komputerze, podany przez serwer działający w aplikacji. */
public class MainActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private WebView web;
    private String base, token, shared;
    private boolean ready, started;
    private TextView waiting;
    private static final int PERMISSIONS = 2;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        waiting = new TextView(this);
        waiting.setText("Uruchamiam…");
        waiting.setGravity(Gravity.CENTER);
        setContentView(waiting);
        take(getIntent());
        String[] missing = missingPermissions();
        if (missing.length > 0) requestPermissions(missing, PERMISSIONS);
        else launch(waiting);
    }

    /** Zapis (Android 9 i 10) oraz odczyt utworów zapisanych przed ponowną instalacją. */
    private String[] missingPermissions() {
        List<String> wanted = new ArrayList<>();
        if (Build.VERSION.SDK_INT <= 29) wanted.add(Manifest.permission.WRITE_EXTERNAL_STORAGE);
        wanted.add(Build.VERSION.SDK_INT >= 33 ? Manifest.permission.READ_MEDIA_AUDIO
                : Manifest.permission.READ_EXTERNAL_STORAGE);
        wanted.removeIf(p -> checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED);
        return wanted.toArray(new String[0]);
    }

    @Override
    public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        if (request == PERMISSIONS && web == null) launch(waiting);
    }

    /** Muzyka/yt-audio; bez zgody na zapis (starsze Androidy) zostaje folder aplikacji. */
    private File musicFolder(File own) {
        if (Build.VERSION.SDK_INT <= 29
                && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE)
                != PackageManager.PERMISSION_GRANTED) return own;
        return new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MUSIC), "yt-audio");
    }

    private void launch(TextView waiting) {
        if (started) return;
        started = true;
        worker.execute(() -> {
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                Python python = Python.getInstance();
                python.getModule("phone").callAttr("prepare", getApplicationInfo().nativeLibraryDir,
                        getFilesDir().getPath());
                File own = getExternalFilesDir(Environment.DIRECTORY_MUSIC);
                List<PyObject> server = python.getModule("server").callAttr("start", getFilesDir().getPath(),
                        musicFolder(own).getPath(), own.getPath()).asList();
                base = "http://127.0.0.1:" + server.get(0);
                token = server.get(1).toString();
                runOnUiThread(this::show);
            } catch (Throwable e) {
                runOnUiThread(() -> waiting.setText("Nie udało się uruchomić: " + e.getMessage()));
            }
        });
    }

    private void show() {
        if (isDestroyed()) return;
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setMediaPlaybackRequiresUserGesture(false);  // następny utwór gra sam
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                if (!url.toString().startsWith(base + "/")) return true;  // w aplikacji tylko nasza strona
                if ("/zaloguj".equals(url.getPath())) {
                    startActivityForResult(new Intent(MainActivity.this, LoginActivity.class), 1);
                    return true;
                }
                if ("/wyloguj".equals(url.getPath())) {
                    logout();
                    return true;
                }
                return false;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                ready = true;
                paste();
            }
        });
        FrameLayout frame = new FrameLayout(this);  // odstęp od pasków systemowych i klawiatury
        frame.setFitsSystemWindows(true);
        frame.setBackgroundColor(0xff22172f);
        frame.addView(web);
        setContentView(frame);
        open();
    }

    /** Token w ciasteczku: bez niego serwer nie odpowie innym aplikacjom. */
    private void open() {
        CookieManager.getInstance().setCookie(base, "yt_token=" + token + "; Path=/; SameSite=Strict",
                done -> web.loadUrl(base + "/"));
    }

    private void logout() {
        Python.getInstance().getModule("phone").callAttr("logout");
        CookieManager.getInstance().removeAllCookies(done -> open());
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        if (result == RESULT_OK && web != null) web.reload();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        take(intent);
        paste();
    }

    /** "Udostępnij" z aplikacji YouTube: link trafia do pola na górze. */
    private void take(Intent intent) {
        String text = intent.getStringExtra(Intent.EXTRA_TEXT);
        if (text != null) shared = text;
    }

    private void paste() {
        if (!ready || shared == null) return;
        web.evaluateJavascript("document.getElementById('urls').value = " + JSONObject.quote(shared), null);
        shared = null;
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else moveTaskToBack(true);  // pobieranie i muzyka lecą dalej
    }

    @Override
    protected void onDestroy() {
        if (web != null) web.destroy();
        worker.shutdown();
        super.onDestroy();
    }
}
