package com.rimfather.shanghaimaster;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.AssetFileDescriptor;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.net.Uri;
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
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * 상하이마스터 — 100% 오프라인 WebView 앱.
 *
 * - assets/index.html 만 로드하며 WebView 자체의 네트워크 요청은 모두 막는다 (INTERNET 권한 없음).
 * - 안드로이드 음성합성(TTS)은 쓰지 않는다. 미리 만든 assets/audio/&lt;id&gt;.mp4 만
 *   MediaPlayer 로 재생한다 (window.AndroidAudio 브리지).
 * - window.AndroidBridge: 외부 앱 딥링크(허용 스킴만), 클립보드 복사, 현재 위치(GPS) 조회,
 *   블로그 후기 등 허용 호스트의 https 외부 링크를 시스템 기본 브라우저로 열기(openExternal).
 * - 브리지로 들어오는 오디오 id 는 ^[a-z0-9_]{1,64}$, 딥링크는 화이트리스트 스킴만 허용한다.
 * - https 외부 링크는 화이트리스트 호스트(blog.naver.com, m.blog.naver.com, m.search.naver.com,
 *   search.naver.com, *.tistory.com, uri.amap.com)만 ACTION_VIEW+CATEGORY_BROWSABLE 로
 *   시스템 브라우저에 넘긴다. 그 밖의 URL 은 열지 않는다.
 */
public class MainActivity extends Activity {

    private static final String HOME_URL = "file:///android_asset/index.html";
    private static final String ASSET_PREFIX = "file:///android_asset/";
    private static final Pattern ID_PATTERN = Pattern.compile("^[a-z0-9_]{1,64}$");
    private static final int REQ_LOCATION = 41;

    /** 허용된 외부 앱 딥링크 스킴 (그 밖의 스킴은 모두 거부). */
    private static final Set<String> ALLOWED_SCHEMES = new HashSet<String>(Arrays.asList(
            "androidamap", "amapuri", "iosamap", "diditaxi", "alipays", "alipay", "weixin", "dianping"));

    /** 시스템 브라우저로만 열 수 있는 https 외부 링크 호스트 화이트리스트. */
    private static final Set<String> ALLOWED_WEB_HOSTS = new HashSet<String>(Arrays.asList(
            "blog.naver.com", "m.blog.naver.com", "m.search.naver.com", "search.naver.com", "uri.amap.com"));

    /**
     * 딥링크(ACTION_VIEW)가 실패했을 때 패키지 직접 실행(getLaunchIntentForPackage)으로
     * 폴백할 후보 패키지. 실제 스토어/기기 확인 기준(2026-12):
     *  - 디엔핑(大众点评/Dianping) 안드로이드 패키지는 com.dianping.v1 하나 (중국판·Google Play판 동일)
     *  - 디디: 중국판 com.sdu.didi.psnger, 글로벌 DiDi Rider com.didiglobal.passenger
     *  - 알리페이: 중국판 본앱 com.eg.android.AlipayGphone, 홍콩판 hk.alipay.wallet
     * 모두 AndroidManifest.xml <queries>에 선언되어 있어야 Android 11+에서 조회된다.
     */
    private static final String[] PKG_DIANPING = new String[]{"com.dianping.v1"};
    private static final String[] PKG_AMAP = new String[]{"com.autonavi.minimap"};
    private static final String[] PKG_DIDI = new String[]{"com.sdu.didi.psnger", "com.didiglobal.passenger"};
    private static final String[] PKG_ALIPAY = new String[]{"com.eg.android.AlipayGphone", "hk.alipay.wallet"};
    private static final String[] PKG_WECHAT = new String[]{"com.tencent.mm"};
    private static final String[] PKG_NONE = new String[0];

    private WebView webView;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    private MediaPlayer mediaPlayer;
    private final List<String> queue = new ArrayList<String>();
    private int queueIndex = 0;
    private boolean queueMode = false;

    private LocationListener locationListener;
    private Location pendingBestFix;
    private boolean locationSent = false;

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

        webView.setBackgroundColor(0xFFFFF6F4);
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (request == null || request.getUrl() == null) {
                    return true;
                }
                return handleUrlLoading(request.getUrl().toString());
            }

            @Override
            @SuppressWarnings("deprecation")
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleUrlLoading(url);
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
        webView.addJavascriptInterface(new AppBridge(), "AndroidBridge");
    }

    /**
     * WebView 안에서 링크를 누르면: 번들 자산(file:///android_asset/)만 WebView 에서 열고,
     * 허용 호스트의 https 링크는 시스템 기본 브라우저로 넘긴다. 나머지는 모두 차단.
     */
    private boolean handleUrlLoading(String url) {
        if (url == null) {
            return true;
        }
        if (url.startsWith(ASSET_PREFIX)) {
            return false;
        }
        if (isAllowedExternalUrl(url)) {
            tryOpenExternal(url);
        }
        return true;
    }

    /** https 스킴 + 화이트리스트 호스트(*.tistory.com 포함)만 허용. 경로 조작 문자·userinfo 거부. */
    private boolean isAllowedExternalUrl(String url) {
        if (url == null || url.contains("..")) {
            return false;
        }
        Uri uri = Uri.parse(url);
        if (uri == null || uri.getUserInfo() != null) {
            return false;
        }
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            return false;
        }
        String host = uri.getHost();
        if (host == null) {
            return false;
        }
        host = host.toLowerCase(Locale.ROOT);
        if (ALLOWED_WEB_HOSTS.contains(host)) {
            return true;
        }
        return host.endsWith(".tistory.com") && host.length() > ".tistory.com".length();
    }

    /** 허용된 https 링크를 시스템 기본 브라우저(ACTION_VIEW + BROWSABLE)로 연다. */
    private boolean tryOpenExternal(String url) {
        if (!isAllowedExternalUrl(url)) {
            return false;
        }
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
            intent.addCategory(Intent.CATEGORY_BROWSABLE);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent);
            return true;
        } catch (ActivityNotFoundException e) {
            return false;
        } catch (SecurityException e) {
            return false;
        } catch (Exception e) {
            return false;
        }
    }

    private WebResourceResponse blockedResponse() {
        return new WebResourceResponse("text/plain", "utf-8", 403, "Forbidden",
                null, new ByteArrayInputStream(new byte[0]));
    }

    /* ---------------- JavaScript bridge: audio ---------------- */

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

    /* ---------------- JavaScript bridge: deep links, clipboard, location ---------------- */

    private class AppBridge {

        @JavascriptInterface
        public void openDeepLink(final String url) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    openDeepLinkInternal(url);
                }
            });
        }

        @JavascriptInterface
        public void copyText(final String text) {
            if (text == null) {
                return;
            }
            final String value = text.length() > 300 ? text.substring(0, 300) : text;
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                        if (cm != null) {
                            cm.setPrimaryClip(ClipData.newPlainText("ShanghaiMaster", value));
                        }
                    } catch (Exception ignored) {
                    }
                }
            });
        }

        @JavascriptInterface
        public void openExternal(final String url) {
            if (url == null) {
                return;
            }
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    tryOpenExternal(url);
                }
            });
        }

        @JavascriptInterface
        public void getLocation() {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    requestLocationFromJs();
                }
            });
        }
    }

    /* ---------------- deep links (whitelisted schemes only) ---------------- */

    /**
     * 다중 폴백으로 외부 앱을 연다.
     *  1) 전달된 URI 를 ACTION_VIEW 로 직접 startActivity 시도
     *  2) 스킴별 2차 URI(디엔핑: dianping://home, 알리페이: alipay://) 시도
     *  3) 그래도 실패하면 패키지 직접 실행(getLaunchIntentForPackage) 순차 시도
     * 모든 시도는 화이트리스트 스킴 검증(ALLOWED_SCHEMES)을 통과한 URI 에만 적용한다.
     */
    private void openDeepLinkInternal(String url) {
        String scheme = "";
        try {
            if (url == null) {
                notifyDeepLink("", false);
                return;
            }
            int idx = url.indexOf("://");
            if (idx <= 0) {
                notifyDeepLink("", false);
                return;
            }
            scheme = url.substring(0, idx).toLowerCase(Locale.ROOT);
            if (!ALLOWED_SCHEMES.contains(scheme) || url.contains("..")) {
                notifyDeepLink(scheme, false);
                return;
            }
            boolean opened = tryOpenUri(url);
            if (!opened) {
                String[] fallbacks = fallbackUris(url, scheme);
                for (int i = 0; i < fallbacks.length && !opened; i++) {
                    if (isAllowedLink(fallbacks[i])) {
                        opened = tryOpenUri(fallbacks[i]);
                    }
                }
            }
            if (!opened) {
                opened = tryOpenPackage(scheme);
            }
            notifyDeepLink(scheme, opened);
        } catch (Exception e) {
            notifyDeepLink(scheme, false);
        }
    }

    /** 스킴 화이트리스트 + 경로 조작 문자 검증. */
    private boolean isAllowedLink(String link) {
        if (link == null || link.contains("..")) {
            return false;
        }
        int idx = link.indexOf("://");
        if (idx <= 0) {
            return false;
        }
        String scheme = link.substring(0, idx).toLowerCase(Locale.ROOT);
        return ALLOWED_SCHEMES.contains(scheme);
    }

    /** 원래 URI 가 실패했을 때 순서대로 시도할 2차 URI. (dianping:// 단독 호출은 호스트가 없어 매칭되지 않는다.) */
    private String[] fallbackUris(String url, String scheme) {
        if ("dianping".equals(scheme)) {
            if ("dianping://home".equals(url)) {
                return PKG_NONE;
            }
            return new String[]{"dianping://home"};
        }
        if ("alipays".equals(scheme)) {
            return new String[]{"alipay://"};
        }
        return PKG_NONE;
    }

    /** 사전 조회 없이 ACTION_VIEW 를 직접 startActivity 로 시도하고, 실패(미설치·차단)면 false. */
    private boolean tryOpenUri(String uriStr) {
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(uriStr));
            intent.addCategory(Intent.CATEGORY_BROWSABLE);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent);
            return true;
        } catch (ActivityNotFoundException e) {
            return false;
        } catch (SecurityException e) {
            return false;
        } catch (Exception e) {
            return false;
        }
    }

    private String[] packagesForScheme(String scheme) {
        if ("dianping".equals(scheme)) {
            return PKG_DIANPING;
        }
        if ("androidamap".equals(scheme) || "amapuri".equals(scheme) || "iosamap".equals(scheme)) {
            return PKG_AMAP;
        }
        if ("diditaxi".equals(scheme)) {
            return PKG_DIDI;
        }
        if ("alipays".equals(scheme) || "alipay".equals(scheme)) {
            return PKG_ALIPAY;
        }
        if ("weixin".equals(scheme)) {
            return PKG_WECHAT;
        }
        return PKG_NONE;
    }

    /** 패키지 직접 실행(getLaunchIntentForPackage) 폴백. 후보 패키지를 순서대로 시도한다. */
    private boolean tryOpenPackage(String scheme) {
        String[] pkgs = packagesForScheme(scheme);
        if (pkgs == null || pkgs.length == 0) {
            return false;
        }
        PackageManager pm = getPackageManager();
        if (pm == null) {
            return false;
        }
        for (int i = 0; i < pkgs.length; i++) {
            try {
                Intent launch = pm.getLaunchIntentForPackage(pkgs[i]);
                if (launch == null) {
                    continue;
                }
                launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(launch);
                return true;
            } catch (Exception ignored) {
            }
        }
        return false;
    }

    private void notifyDeepLink(final String scheme, final boolean ok) {
        final String safeScheme = scheme == null ? "" : scheme.replaceAll("[^a-z0-9]", "");
        final String js = "window.onDeepLinkResult && window.onDeepLinkResult('" + safeScheme + "',"
                + (ok ? "true" : "false") + ");";
        mainHandler.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(js, null);
                }
            }
        });
    }

    /* ---------------- location (GPS -> JS: WGS84, converted to GCJ-02 in JS) ---------------- */

    private void requestLocationFromJs() {
        boolean fine = checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED;
        boolean coarse = checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
        if (fine || coarse) {
            fetchLocation();
            return;
        }
        requestPermissions(new String[]{
                Manifest.permission.ACCESS_FINE_LOCATION,
                Manifest.permission.ACCESS_COARSE_LOCATION
        }, REQ_LOCATION);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        if (requestCode == REQ_LOCATION) {
            boolean granted = false;
            if (grantResults != null) {
                for (int i = 0; i < grantResults.length; i++) {
                    if (grantResults[i] == PackageManager.PERMISSION_GRANTED) {
                        granted = true;
                        break;
                    }
                }
            }
            if (granted) {
                fetchLocation();
            } else {
                notifyLocation(0d, 0d, "denied");
            }
            return;
        }
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
    }

    private void fetchLocation() {
        locationSent = false;
        pendingBestFix = null;
        LocationManager lm = (LocationManager) getSystemService(Context.LOCATION_SERVICE);
        if (lm == null) {
            notifyLocation(0d, 0d, "unavailable");
            return;
        }
        Location best = null;
        String[] providers = new String[]{
                LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER, LocationManager.PASSIVE_PROVIDER
        };
        for (int i = 0; i < providers.length; i++) {
            String p = providers[i];
            try {
                if (!lm.isProviderEnabled(p)) {
                    continue;
                }
                Location loc = lm.getLastKnownLocation(p);
                if (loc != null && (best == null || loc.getTime() > best.getTime())) {
                    best = loc;
                }
            } catch (SecurityException ignored) {
            } catch (Exception ignored) {
            }
        }
        long now = System.currentTimeMillis();
        if (best != null && now - best.getTime() < 5 * 60 * 1000L) {
            notifyLocation(best.getLatitude(), best.getLongitude(), "");
            return;
        }
        pendingBestFix = best;
        String provider = null;
        try {
            if (lm.isProviderEnabled(LocationManager.GPS_PROVIDER)) {
                provider = LocationManager.GPS_PROVIDER;
            } else if (lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER)) {
                provider = LocationManager.NETWORK_PROVIDER;
            }
        } catch (Exception ignored) {
        }
        if (provider == null) {
            if (best != null) {
                notifyLocation(best.getLatitude(), best.getLongitude(), "");
            } else {
                notifyLocation(0d, 0d, "unavailable");
            }
            return;
        }
        final LocationManager lmFinal = lm;
        locationListener = new LocationListener() {
            @Override
            public void onLocationChanged(Location location) {
                if (location == null) {
                    return;
                }
                finishLocation(lmFinal, location.getLatitude(), location.getLongitude());
            }

            @Override
            public void onStatusChanged(String provider, int status, Bundle extras) {
            }

            @Override
            public void onProviderEnabled(String provider) {
            }

            @Override
            public void onProviderDisabled(String provider) {
            }
        };
        try {
            lm.requestLocationUpdates(provider, 0L, 0f, locationListener, Looper.getMainLooper());
            mainHandler.postDelayed(new Runnable() {
                @Override
                public void run() {
                    if (locationSent) {
                        return;
                    }
                    try {
                        if (locationListener != null) {
                            lmFinal.removeUpdates(locationListener);
                        }
                    } catch (Exception ignored) {
                    }
                    if (pendingBestFix != null) {
                        notifyLocation(pendingBestFix.getLatitude(), pendingBestFix.getLongitude(), "");
                    } else {
                        notifyLocation(0d, 0d, "timeout");
                    }
                }
            }, 9000L);
        } catch (Exception e) {
            if (best != null) {
                notifyLocation(best.getLatitude(), best.getLongitude(), "");
            } else {
                notifyLocation(0d, 0d, "error");
            }
        }
    }

    private void finishLocation(LocationManager lm, double lat, double lon) {
        if (locationSent) {
            return;
        }
        try {
            if (locationListener != null) {
                lm.removeUpdates(locationListener);
            }
        } catch (Exception ignored) {
        }
        pendingBestFix = null;
        notifyLocation(lat, lon, "");
    }

    private void notifyLocation(double lat, double lon, String err) {
        if (locationSent) {
            return;
        }
        locationSent = true;
        final String safeErr = err == null ? "" : err.replaceAll("[^a-z]", "");
        final String js = "window.onDeviceLocation && window.onDeviceLocation("
                + lat + "," + lon + ",'" + safeErr + "');";
        mainHandler.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(js, null);
                }
            }
        });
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
            webView.removeJavascriptInterface("AndroidBridge");
            webView.loadUrl("about:blank");
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
