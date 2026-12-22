package pl.ytaudio;

import android.app.Activity;
import android.os.Bundle;
import android.webkit.CookieManager;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.Toast;

import com.chaquo.python.Python;

/** Logowanie Google we własnym oknie; z niego bierzemy tylko ciasteczka youtube.com. */
public class LoginActivity extends Activity {
    // przez youtube.com/signin, bo dopiero tam YouTube wystawia ciasteczko LOGIN_INFO
    private static final String LOGIN_URL = "https://accounts.google.com/ServiceLogin?service=youtube&continue="
            + android.net.Uri.encode("https://www.youtube.com/signin?action_handle_signin=true&app=desktop&next=%2F");
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout column = new LinearLayout(this);
        column.setOrientation(LinearLayout.VERTICAL);
        column.setFitsSystemWindows(true);
        Button done = new Button(this);
        done.setText("Gotowe, zalogowałem się");
        done.setOnClickListener(v -> {
            if (!save()) Toast.makeText(this, "Nie widzę jeszcze zalogowanej sesji", Toast.LENGTH_LONG).show();
        });
        column.addView(done);
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                String host = android.net.Uri.parse(url).getHost();
                if (host != null && host.endsWith("youtube.com")) save();
            }
        });
        column.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(column);
        web.loadUrl(LOGIN_URL);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    private boolean save() {
        if (isFinishing()) return true;
        String header = CookieManager.getInstance().getCookie("https://www.youtube.com");
        if (!Python.getInstance().getModule("phone").callAttr("save_session", header).toBoolean()) return false;
        setResult(RESULT_OK);
        finish();
        return true;
    }
}
