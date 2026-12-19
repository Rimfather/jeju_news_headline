package com.rimfather.chinamenu;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.res.AssetFileDescriptor;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

/**
 * 100% 오프라인 WebView 앱.
 * assets/index.html 을 열고, assets/audio/&lt;id&gt;.mp4 중국어 음성을
 * MediaPlayer 로 재생하는 자바스크립트 브리지(window.AndroidAudio)를 제공한다.
 * (안드로이드 음성합성 엔진 미사용 — 미리 만든 mp4 음성 파일을 재생)
 */
public class MainActivity extends Activity {

    private static final String HOME_URL = "file:///android_asset/index.html";
    private static final String ASSET_PREFIX = "file:///android_asset/";

    private WebView webView;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    private MediaPlayer mediaPlayer;
    private final List<String> queue = new ArrayList<String>();
    private int queueIndex = 0;
    private boolean queueMode = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);
        webView = findViewById(R.id.web_view);
        configureWebView();
        webView.loadUrl(HOME_URL);
    }

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    private void configureWebView() {
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setMediaPlaybackRequiresUserGesture(false);
        // 파일 시스템 접근은 막되 assets(file:///android_asset)는 그대로 허용된다.
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        // 인터넷 권한 자체가 없고, 네트워크 로드도 차단해 100% 오프라인으로 동작한다.
        settings.setBlockNetworkLoads(true);

        webView.setBackgroundColor(0xFFFFF8F0);
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (request == null || request.getUrl() == null) {
                    return true;
                }
                String url = request.getUrl().toString();
                return !url.startsWith(ASSET_PREFIX);
            }
        });
        webView.addJavascriptInterface(new AudioBridge(), "AndroidAudio");
    }

    /* ---------------- JavaScript bridge ---------------- */

    private class AudioBridge {

        @JavascriptInterface
        public void play(final String id) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    playSingle(id);
                }
            });
        }

        @JavascriptInterface
        public void playQueue(final String idsCsv) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    playQueueInternal(idsCsv);
                }
            });
        }

        @JavascriptInterface
        public void stop() {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    stopPlayback();
                }
            });
        }

        @JavascriptInterface
        public boolean isPlaying() {
            return mediaPlayer != null && mediaPlayer.isPlaying();
        }
    }

    /* ---------------- audio playback ---------------- */

    private String sanitizeId(String id) {
        if (id == null) {
            return null;
        }
        String trimmed = id.trim();
        if (trimmed.length() == 0 || trimmed.length() > 64) {
            return null;
        }
        for (int i = 0; i < trimmed.length(); i++) {
            char c = trimmed.charAt(i);
            boolean ok = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
            if (!ok) {
                return null;
            }
        }
        return trimmed;
    }

    private void playSingle(String id) {
        String safe = sanitizeId(id);
        if (safe == null) {
            return;
        }
        queueMode = false;
        queue.clear();
        queueIndex = 0;
        playId(safe);
    }

    private void playQueueInternal(String idsCsv) {
        queue.clear();
        queueIndex = 0;
        if (idsCsv != null) {
            String[] parts = idsCsv.split(",");
            for (int i = 0; i < parts.length; i++) {
                String safe = sanitizeId(parts[i]);
                if (safe != null) {
                    queue.add(safe);
                }
            }
        }
        if (queue.isEmpty()) {
            return;
        }
        queueMode = true;
        queueIndex = 0;
        playId(queue.get(queueIndex));
    }

    private void playId(final String id) {
        releasePlayer();
        AssetFileDescriptor afd = null;
        try {
            afd = getAssets().openFd("audio/" + id + ".mp4");
            MediaPlayer mp = new MediaPlayer();
            mp.setAudioAttributes(new AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build());
            mp.setDataSource(afd.getFileDescriptor(), afd.getStartOffset(), afd.getLength());
            mp.setOnCompletionListener(new MediaPlayer.OnCompletionListener() {
                @Override
                public void onCompletion(MediaPlayer m) {
                    notifyJs("ended", id);
                    if (queueMode) {
                        advanceQueue();
                    }
                }
            });
            mp.setOnErrorListener(new MediaPlayer.OnErrorListener() {
                @Override
                public boolean onError(MediaPlayer m, int what, int extra) {
                    notifyJs("error", id);
                    releasePlayer();
                    if (queueMode) {
                        advanceQueue();
                    }
                    return true;
                }
            });
            mp.prepare();
            mp.start();
            mediaPlayer = mp;
            notifyJs("playing", id);
        } catch (Exception e) {
            notifyJs("error", id);
            releasePlayer();
            if (queueMode) {
                advanceQueue();
            }
        } finally {
            if (afd != null) {
                try {
                    afd.close();
                } catch (IOException ignored) {
                }
            }
        }
    }

    private void advanceQueue() {
        queueIndex++;
        if (queueIndex < queue.size()) {
            playId(queue.get(queueIndex));
        } else {
            queueMode = false;
        }
    }

    private void releasePlayer() {
        if (mediaPlayer != null) {
            try {
                mediaPlayer.stop();
            } catch (Exception ignored) {
            }
            try {
                mediaPlayer.release();
            } catch (Exception ignored) {
            }
            mediaPlayer = null;
        }
    }

    private void stopPlayback() {
        queueMode = false;
        queue.clear();
        queueIndex = 0;
        releasePlayer();
        notifyJs("ended", "");
    }

    private void notifyJs(final String state, final String id) {
        if (webView == null) {
            return;
        }
        final String js = "window.onAudioState && window.onAudioState('" + state + "','" + id + "');";
        mainHandler.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(js, null);
                }
            }
        });
    }

    /* ---------------- lifecycle ---------------- */

    @Override
    protected void onPause() {
        stopPlayback();
        super.onPause();
    }

    @Override
    public void onBackPressed() {
        if (webView == null) {
            super.onBackPressed();
            return;
        }
        webView.evaluateJavascript(
                "(function(){try{return window.handleBack?window.handleBack():false;}catch(e){return false;}})()",
                new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String value) {
                        if (!"true".equals(value)) {
                            MainActivity.super.onBackPressed();
                        }
                    }
                });
    }

    @Override
    protected void onDestroy() {
        stopPlayback();
        if (webView != null) {
            webView.stopLoading();
            webView.setWebViewClient(null);
            webView.removeJavascriptInterface("AndroidAudio");
            webView.loadUrl("about:blank");
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
