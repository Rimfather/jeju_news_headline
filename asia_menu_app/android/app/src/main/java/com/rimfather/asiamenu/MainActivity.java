package com.rimfather.asiamenu;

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
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * 100% 오프라인 WebView 앱 (아시아 메뉴 학습).
 *
 * - assets/index.html 만 로드하며 외부 URL·네트워크 요청을 모두 차단한다.
 * - INTERNET 권한이 없고 setBlockNetworkLoads(true) 로 이중 차단한다.
 * - 안드로이드 음성합성(TTS)은 사용하지 않으며, 미리 만든 assets/audio/&lt;id&gt;.mp4 만
 *   MediaPlayer 로 재생한다 (window.AndroidAudio 브리지).
 * - 브리지로 들어오는 id 는 ^[a-z0-9_]{1,64}$ 정규식만 허용해 Path Traversal 을 차단한다.
 */
public class MainActivity extends Activity {

    private static final String HOME_URL = "file:///android_asset/index.html";
    private static final String ASSET_PREFIX = "file:///android_asset/";
    private static final Pattern ID_PATTERN = Pattern.compile("^[a-z0-9_]{1,64}$");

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
        // Release security baseline: WebView remote debugging is always off.
        WebView.setWebContentsDebuggingEnabled(false);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(false);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setMediaPlaybackRequiresUserGesture(false);

        // 파일·콘텐츠 접근 차단: assets(file:///android_asset)만 동작한다.
        settings.setAllowFileAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setAllowContentAccess(false);
        // 네트워크 로드 차단 (INTERNET 권한도 없음) — 100% 오프라인.
        settings.setBlockNetworkLoads(true);
        settings.setSaveFormData(false);
        settings.setGeolocationEnabled(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);

        webView.setBackgroundColor(0xFFF3FAF8);
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (request == null || request.getUrl() == null) {
                    return true;
                }
                String url = request.getUrl().toString();
                // Allow only local bundled assets; block every external URL.
                return !url.startsWith(ASSET_PREFIX);
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                if (request == null || request.getUrl() == null) {
                    return blockedResponse();
                }
                String url = request.getUrl().toString();
                if (url.startsWith(ASSET_PREFIX) || "about:blank".equals(url)) {
                    return null;
                }
                return blockedResponse();
            }
        });
        webView.addJavascriptInterface(new AudioBridge(), "AndroidAudio");
    }

    private WebResourceResponse blockedResponse() {
        return new WebResourceResponse("text/plain", "utf-8", 403, "Forbidden",
                null, new ByteArrayInputStream(new byte[0]));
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

    /**
     * Whitelist validation: only ids matching ^[a-z0-9_]{1,64}$ are accepted.
     * Anything else (path traversal, slashes, dots, unicode) is rejected.
     */
    private String sanitizeId(String id) {
        if (id == null) {
            return null;
        }
        String trimmed = id.trim().toLowerCase(Locale.ROOT);
        if (!ID_PATTERN.matcher(trimmed).matches()) {
            return null;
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
        // state is one of the fixed literals above and id is whitelist-validated.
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
