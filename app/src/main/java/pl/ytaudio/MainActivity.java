package pl.ytaudio;

import android.app.Activity;
import android.content.Intent;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.File;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;

/** Ekran próbny: link, pobranie, radio i odsłuch. */
public class MainActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final MediaPlayer player = new MediaPlayer();
    private EditText link;
    private TextView log;
    private Button download, radio;
    private PyObject spike;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout column = new LinearLayout(this);
        column.setOrientation(LinearLayout.VERTICAL);
        column.setPadding(32, 32, 32, 32);
        column.setFitsSystemWindows(true);
        link = new EditText(this);
        link.setHint("Link do filmu z YouTube");
        column.addView(link);
        download = button(column, "Pobierz", v -> download());
        radio = button(column, "Radio od tego utworu", v -> radio());
        button(column, "Zatrzymaj", v -> player.reset());
        log = new TextView(this);
        log.setTextSize(16);
        log.setTextIsSelectable(true);
        column.addView(log);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(column);
        setContentView(scroll);
        take(getIntent());

        player.setOnPreparedListener(MediaPlayer::start);
        player.setOnErrorListener((p, what, extra) -> {
            log.append("\nBłąd odtwarzacza " + what + "/" + extra);
            return true;
        });
        run("Przygotowuję Pythona…", () -> {
            if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
            spike = Python.getInstance().getModule("spike");
            spike.callAttr("prepare", getApplicationInfo().nativeLibraryDir, getFilesDir().getPath());
            return null;
        }, none -> log.setText("Gotowe. Wklej link."));
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        take(intent);
    }

    @Override
    protected void onDestroy() {
        player.release();
        worker.shutdown();
        super.onDestroy();
    }

    private void take(Intent intent) {
        String shared = intent.getStringExtra(Intent.EXTRA_TEXT);
        if (shared != null) link.setText(shared);
    }

    private Button button(LinearLayout column, String text, View.OnClickListener action) {
        Button button = new Button(this);
        button.setText(text);
        button.setOnClickListener(action);
        column.addView(button);
        return button;
    }

    private interface Job<T> {
        T run() throws Exception;
    }

    /** Python poza wątkiem ekranu; przyciski czekają na koniec. */
    private <T> void run(String message, Job<T> job, Consumer<T> done) {
        download.setEnabled(false);
        radio.setEnabled(false);
        log.setText(message);
        worker.execute(() -> {
            T result = null;
            Throwable error = null;
            try {
                result = job.run();
            } catch (Throwable e) {
                error = e;
            }
            T value = result;
            Throwable failure = error;
            runOnUiThread(() -> {
                if (isDestroyed()) return;
                download.setEnabled(true);
                radio.setEnabled(true);
                if (failure != null) log.setText("Błąd: " + failure.getMessage());
                else done.accept(value);
            });
        });
    }

    private void download() {
        String url = link.getText().toString();
        File music = getExternalFilesDir(Environment.DIRECTORY_MUSIC);
        run("Pobieram…", () -> spike.callAttr("download", url, music.getPath()).asList(), result -> {
            log.setText(result.get(1) + "\n\nOdtwarzam pobrany plik.");
            play(Uri.fromFile(new File(result.get(0).toString())), null);
        });
    }

    private void radio() {
        String url = link.getText().toString();
        run("Układam radio…", () -> spike.callAttr("radio", url).asList(), (List<PyObject> result) -> {
            Map<String, String> headers = new HashMap<>();
            for (PyObject line : result.subList(2, result.size())) {
                String[] pair = line.toString().split(": ", 2);
                headers.put(pair[0], pair[1]);
            }
            log.setText(result.get(1).toString());
            play(Uri.parse(result.get(0).toString()), headers);
        });
    }

    private void play(Uri source, Map<String, String> headers) {
        try {
            player.reset();
            player.setDataSource(this, source, headers);
            player.prepareAsync();
        } catch (Exception e) {
            log.append("\nNie można odtworzyć: " + e.getMessage());
        }
    }
}
