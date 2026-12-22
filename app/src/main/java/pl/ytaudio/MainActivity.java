package pl.ytaudio;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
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

import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Ten sam interfejs co na komputerze, podany przez serwer działający w aplikacji. */
public class MainActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private WebView web;
    private String base, token, shared;
    private boolean ready;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        TextView waiting = new TextView(this);
        waiting.setText("Uruchamiam…");
        waiting.setGravity(Gravity.CENTER);
        setContentView(waiting);
        take(getIntent());
        worker.execute(() -> {
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                Python python = Python.getInstance();
                python.getModule("phone").callAttr("prepare", getApplicationInfo().nativeLibraryDir,
                        getFilesDir().getPath());
                List<PyObject> server = python.getModule("server").callAttr("start", getFilesDir().getPath(),
                        getExternalFilesDir(Environment.DIRECTORY_MUSIC).getPath()).asList();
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
