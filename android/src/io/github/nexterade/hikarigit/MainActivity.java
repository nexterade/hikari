package io.github.nexterade.hikarigit;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.DialogInterface;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.os.Vibrator;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Shell around "hikari gui". The engine runs with Termux's python/git/gh, started through su as the
 * Termux user so repository files keep their normal owner. The code is read straight from this APK.
 */
public class MainActivity extends Activity {
    private static final String TERMUX = "/data/data/com.termux/files";
    private static final int GREEN = Color.rgb(57, 255, 106);
    private Process engine;
    private WebView web;
    private long lastBack;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setStatusBarColor(Color.BLACK);
        getWindow().setNavigationBarColor(Color.BLACK);
        start();
    }

    private void start() {
        stopEngine();
        showMessage("> starting HIKARI ./GIT\n> asking for root…", false);
        new Thread(new Runnable() {
            @Override
            public void run() {
                launch();
            }
        }).start();
    }

    /** Runs off the UI thread and stays there to drain the engine's output. */
    private void launch() {
        final StringBuilder log = new StringBuilder();
        try {
            // -M: global mount namespace. An app's own namespace hides other apps' /data/data (Termux).
            String uid = null;
            String flag = null;
            String said = "";
            for (String option : new String[] {"-M", null}) {
                String reply = output(su(option, "-c", "id -u; stat -c %u " + TERMUX + "/home"));
                Matcher found = Pattern.compile("(?m)^0\\s*\\n(\\d+)\\s*$").matcher(reply);
                if (found.find()) {
                    uid = found.group(1);
                    flag = option;
                    break;
                }
                said += "su " + (option == null ? "" : option) + ": " + reply + "\n";
            }
            if (uid == null) {
                fail("Root OK but Termux is not reachable, or root was denied.\n\n"
                        + "1. In SukiSU, allow root for HikariGit.\n"
                        + "2. Still failing: App Profile > Custom > Mount namespace: Global.\n\n" + said);
                return;
            }
            // 3003 = inet and 9997 = everybody: without inet, git and gh cannot reach the network.
            // The user goes BEFORE -c: KernelSU/SukiSU joins everything after -c into the command.
            engine = new ProcessBuilder(su(flag, "-g", uid, "-G", "3003", "-G", "9997", uid, "-c", command()))
                    .redirectErrorStream(true).start();
            BufferedReader out = new BufferedReader(new InputStreamReader(engine.getInputStream(), "UTF-8"));
            String line;
            boolean ready = false;
            while ((line = out.readLine()) != null) {
                if (!ready && line.startsWith("HIKARI_GUI ")) {
                    ready = true;
                    open(line.substring(11).split("&path=")[0]);
                } else if (!ready && log.length() < 4000) {
                    log.append(line).append('\n');
                }
            }
            if (!ready) {
                fail("The engine stopped.\n\nIn Termux run: pkg install python git gh\n\n" + log);
            }
        } catch (IOException error) {
            fail("Cannot run su: " + error.getMessage()
                    + "\n\nAllow root for HikariGit in SukiSU, then retry. Or use 'connect manually'.");
        }
    }

    private String command() {
        String prefix = TERMUX + "/usr";
        String code = getApplicationInfo().sourceDir + "/assets/py";
        return "export HOME=" + TERMUX + "/home PREFIX=" + prefix + " TMPDIR=" + prefix + "/tmp"
                + " PATH=" + prefix + "/bin:/system/bin LD_LIBRARY_PATH=" + prefix + "/lib"
                + " SSL_CERT_FILE=" + prefix + "/etc/tls/cert.pem LANG=C.UTF-8 TERMUX_VERSION=apk"
                + " PYTHONDONTWRITEBYTECODE=1 PYTHONPATH='" + code + "';"
                + " [ -f $PREFIX/lib/libtermux-exec.so ] && export LD_PRELOAD=$PREFIX/lib/libtermux-exec.so;"
                + " cd $HOME && exec $PREFIX/bin/python -m hikari gui --stop-on-stdin-close";
    }

    private static List<String> su(String option, String... rest) {
        List<String> argv = new ArrayList<String>();
        argv.add("su");
        if (option != null) {
            argv.add(option);
        }
        argv.addAll(Arrays.asList(rest));
        return argv;
    }

    private static String output(List<String> argv) throws IOException {
        Process process = new ProcessBuilder(argv).redirectErrorStream(true).start();
        BufferedReader out = new BufferedReader(new InputStreamReader(process.getInputStream(), "UTF-8"));
        StringBuilder all = new StringBuilder();
        String line;
        while ((line = out.readLine()) != null && all.length() < 2000) {
            all.append(line.trim()).append('\n');
        }
        process.destroy();
        return all.toString();
    }

    private static boolean isLocal(Uri uri) {
        return "http".equals(uri.getScheme()) && "127.0.0.1".equals(uri.getHost());
    }

    private void open(final String url) {
        runOnUiThread(new Runnable() {
            @Override
            public void run() {
                web = new WebView(MainActivity.this);
                web.setBackgroundColor(Color.BLACK);
                web.getSettings().setJavaScriptEnabled(true);
                web.getSettings().setDomStorageEnabled(true);
                web.getSettings().setAllowFileAccess(false);
                web.addJavascriptInterface(new Haptics(), "hikariHaptics");
                web.setWebViewClient(new WebViewClient() {
                    @Override
                    public boolean shouldOverrideUrlLoading(WebView view, String url) {
                        return !isLocal(Uri.parse(url)); // never leave this device
                    }
                });
                web.loadUrl(url);
                setContentView(web);
            }
        });
    }

    private void fail(final String text) {
        runOnUiThread(new Runnable() {
            @Override
            public void run() {
                showMessage(text, true);
            }
        });
    }

    private Button button(String label, final View.OnClickListener action) {
        Button item = new Button(this);
        item.setText(label);
        item.setTextColor(GREEN);
        item.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                vibrate(25);
                action.onClick(v);
            }
        });
        return item;
    }

    /** WebView's navigator.vibrate is unreliable, so the page asks the app. */
    private class Haptics {
        @JavascriptInterface
        public void pulse(int ms) {
            vibrate(ms);
        }
    }

    @SuppressWarnings("deprecation")
    private void vibrate(int ms) {
        Vibrator vibrator = (Vibrator) getSystemService(VIBRATOR_SERVICE);
        if (vibrator != null && vibrator.hasVibrator() && ms > 0) {
            vibrator.vibrate(Math.min(ms, 80));
        }
    }

    private void showMessage(String text, boolean withButtons) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(36, 80, 36, 36);
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextColor(GREEN);
        view.setTypeface(Typeface.MONOSPACE);
        view.setTextIsSelectable(true);
        box.addView(view);
        if (withButtons) {
            box.addView(button("retry", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    start();
                }
            }));
            box.addView(button("connect manually", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    askAddress();
                }
            }));
        }
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.BLACK);
        scroll.addView(box);
        setContentView(scroll);
    }

    private void askAddress() {
        final EditText input = new EditText(this);
        input.setHint("http://127.0.0.1:8737/?t=…");
        new AlertDialog.Builder(this)
                .setTitle("Paste the address printed by: hikari gui")
                .setView(input)
                .setPositiveButton("open", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        String url = input.getText().toString().trim().replace("HIKARI_GUI ", "");
                        if (isLocal(Uri.parse(url))) {
                            open(url);
                        } else {
                            fail("Only http://127.0.0.1 addresses are accepted.");
                        }
                    }
                })
                .setNegativeButton("cancel", null)
                .show();
    }

    @Override
    public void onBackPressed() {
        if (System.currentTimeMillis() - lastBack < 2000) {
            finish();
            return;
        }
        lastBack = System.currentTimeMillis();
        android.widget.Toast.makeText(this, "Back again to exit", android.widget.Toast.LENGTH_SHORT).show();
    }

    private void stopEngine() {
        if (engine != null) {
            try {
                engine.getOutputStream().close(); // the engine exits when its stdin closes
            } catch (IOException ignored) {
                // already gone
            }
            engine.destroy();
            engine = null;
        }
    }

    @Override
    protected void onDestroy() {
        stopEngine();
        super.onDestroy();
    }
}
