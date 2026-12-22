package com.rimfather.smartnav;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.webkit.GeolocationPermissions;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayInputStream;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/**
 * 스마트길찾기 — 100% 오프라인 WebView 앱.
 *
 * - assets/index.html 만 로드하며 WebView 자체의 네트워크 요청은 모두 막는다 (INTERNET 권한 없음).
 * - 위치(GPS): WebView geolocation(WebChromeClient.onGeolocationPermissionsShowPrompt + 런타임 권한)과
 *   AndroidBridge.getLocation()(LocationManager) 둘 다 지원한다. 좌표는 국가 판별·출발지 좌표에만 쓰고
 *   기기 밖으로 보내지 않는다.
 * - AndroidBridge:
 *     openMap(app, primary, fallback, webUrl) — 나라별 지도 앱(구글지도/카카오맵/네이버지도/고덕지도)을
 *       화이트리스트 스킴 딥링크 → 2차 딥링크 → 패키지 직접 실행 → 허용 호스트 https 브라우저 순으로 폴백 실행
 *     openExternal(url) — 허용된 https 지도 호스트만 시스템 기본 브라우저로 열기
 *     copyText(text) / getClipboard() — 주소 복사·붙여넣기
 *     getLocation() — 현재 위치(WGS84) 조회
 * - 딥링크 스킴/앱 키/https 호스트는 모두 화이트리스트로 검증하며, 결과는
 *   window.onMapOpenResult(app, via) / window.onDeviceLocation(lat, lon, err) 로 JS 에 알린다.
 */
public class MainActivity extends Activity {

    private static final String HOME_URL = "file:///android_asset/index.html";
    private static final String ASSET_PREFIX = "file:///android_asset/";
    private static final int REQ_LOCATION = 41;
    private static final int MAX_TEXT = 300;

    /** 허용된 지도 앱 키 (JS buildLinks 와 동일). */
    private static final Set<String> ALLOWED_MAP_APPS = new HashSet<String>(Arrays.asList(
            "google", "kakao", "naver", "amap"));

    /** 허용된 외부 앱 딥링크 스킴 (그 밖의 스킴은 모두 거부). */
    private static final Set<String> ALLOWED_SCHEMES = new HashSet<String>(Arrays.asList(
            "kakaomap", "nmap", "androidamap", "amapuri", "iosamap"));

    /** 시스템 브라우저로만 열 수 있는 https 외부 링크 호스트 화이트리스트. */
    private static final Set<String> ALLOWED_WEB_HOSTS = new HashSet<String>(Arrays.asList(
            "www.google.com", "maps.google.com", "map.kakao.com", "map.naver.com", "uri.amap.com", "ditu.amap.com"));

    /** 지도 앱 패키지 (AndroidManifest <queries> 에 모두 선언되어 있어야 Android 11+ 에서 조회된다). */
    private static final String PKG_GOOGLE_MAPS = "com.google.android.apps.maps";
    private static final String PKG_KAKAO_MAP = "net.daum.android.map";
    private static final String PKG_NAVER_MAP = "com.nhn.android.nmap";
    private static final String PKG_AMAP = "com.autonavi.minimap";

    private WebView webView;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    private LocationListener locationListener;
    private Location pendingBestFix;
    private boolean locationSent = false;

    private GeolocationPermissions.Callback pendingGeoCallback;
    private String pendingGeoOrigin;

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

        // 파일·콘텐츠 접근 차단: assets(file:///android_asset)만 동작한다.
        settings.setAllowFileAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setAllowContentAccess(false);
        // 네트워크 로드 차단 (INTERNET 권한도 없음) — 100% 오프라인.
        settings.setBlockNetworkLoads(true);
        settings.setSaveFormData(false);
        // WebView geolocation(navigator.geolocation) 허용 — onGeolocationPermissionsShowPrompt 에서
        // file:// 자산 출처만 그리고 런타임 위치 권한을 받은 뒤에만 허용한다.
        settings.setGeolocationEnabled(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);

        webView.setBackgroundColor(0xFFF2F6FB);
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
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback callback) {
                if (callback == null) {
                    return;
                }
                if (!isAllowedGeoOrigin(origin)) {
                    callback.invoke(origin, false, false);
                    return;
                }
                if (hasLocationPermission()) {
                    callback.invoke(origin, true, false);
                    return;
                }
                pendingGeoCallback = callback;
                pendingGeoOrigin = origin;
                requestPermissions(new String[]{
                        Manifest.permission.ACCESS_FINE_LOCATION,
                        Manifest.permission.ACCESS_COARSE_LOCATION
                }, REQ_LOCATION);
            }
        });
        webView.addJavascriptInterface(new AppBridge(), "AndroidBridge");
    }

    /** WebView geolocation 은 번들 자산(file://) 출처에만 허용한다. */
    private boolean isAllowedGeoOrigin(String origin) {
        if (origin == null) {
            return false;
        }
        String o = origin.toLowerCase(Locale.ROOT);
        return "file://".equals(o) || o.startsWith(ASSET_PREFIX);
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

    /** https 스킴 + 화이트리스트 호스트만 허용. 경로 조작 문자·userinfo 거부. */
    private boolean isAllowedExternalUrl(String url) {
        if (url == null || url.length() > 2048 || url.contains("..")) {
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
        return ALLOWED_WEB_HOSTS.contains(host);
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

    /** 지정한 패키지 앱으로만 https 링크를 연다 (예: 구글지도 앱). 패키지가 없으면 false. */
    private boolean tryOpenAppUrl(String url, String pkg) {
        if (!isAllowedExternalUrl(url) || pkg == null) {
            return false;
        }
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
            intent.addCategory(Intent.CATEGORY_BROWSABLE);
            intent.setPackage(pkg);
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

    /* ---------------- JavaScript bridge: map apps, clipboard, location ---------------- */

    private class AppBridge {

        @JavascriptInterface
        public void openMap(final String app, final String primary, final String fallback, final String webUrl) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    openMapInternal(app, primary, fallback, webUrl);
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
        public void copyText(final String text) {
            if (text == null) {
                return;
            }
            final String value = text.length() > MAX_TEXT ? text.substring(0, MAX_TEXT) : text;
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                        if (cm != null) {
                            String clean = value.replaceAll("[\\x00-\\x09\\x0B\\x0C\\x0E-\\x1F\\x7F]", " ");
                            cm.setPrimaryClip(ClipData.newPlainText("SmartNavigator", clean));
                        }
                    } catch (Exception ignored) {
                    }
                }
            });
        }

        @JavascriptInterface
        public String getClipboard() {
            try {
                ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                if (cm == null || !cm.hasPrimaryClip()) {
                    return "";
                }
                ClipData clip = cm.getPrimaryClip();
                if (clip == null || clip.getItemCount() == 0) {
                    return "";
                }
                CharSequence cs = clip.getItemAt(0).coerceToText(MainActivity.this);
                if (cs == null) {
                    return "";
                }
                String s = cs.toString();
                if (s.length() > MAX_TEXT) {
                    s = s.substring(0, MAX_TEXT);
                }
                return s;
            } catch (Exception e) {
                return "";
            }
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

    /* ---------------- map opening (whitelisted schemes + multi-fallback) ---------------- */

    /**
     * 나라별 지도 앱을 연다.
     *  - google: 허용 https 지도 URL 을 구글지도 패키지로 먼저 시도 → 실패 시 기본 브라우저
     *  - kakao / naver / amap: ① 1차 딥링크 ② 2차 딥링크 ③ 패키지 직접 실행 ④ 웹 URL(브라우저)
     * 모든 단계는 화이트리스트 검증을 통과한 URI/URL 에만 적용한다.
     */
    private void openMapInternal(String app, String primary, String fallback, String webUrl) {
        final String safeApp = app == null ? "" : app.toLowerCase(Locale.ROOT);
        if (!ALLOWED_MAP_APPS.contains(safeApp)) {
            notifyMapOpenResult(safeApp, "failed");
            return;
        }
        if (!isAllowedExternalUrl(webUrl)) {
            notifyMapOpenResult(safeApp, "failed");
            return;
        }
        if ("google".equals(safeApp)) {
            if (tryOpenAppUrl(webUrl, PKG_GOOGLE_MAPS)) {
                notifyMapOpenResult(safeApp, "app");
                return;
            }
            if (tryOpenExternal(webUrl)) {
                notifyMapOpenResult(safeApp, "browser");
                return;
            }
            notifyMapOpenResult(safeApp, "failed");
            return;
        }
        if (isAllowedDeepLink(primary) && tryOpenUri(primary)) {
            notifyMapOpenResult(safeApp, "deeplink");
            return;
        }
        if (isAllowedDeepLink(fallback) && tryOpenUri(fallback)) {
            notifyMapOpenResult(safeApp, "deeplink");
            return;
        }
        if (tryOpenPackage(packagesForApp(safeApp))) {
            notifyMapOpenResult(safeApp, "package");
            return;
        }
        if (tryOpenExternal(webUrl)) {
            notifyMapOpenResult(safeApp, "browser");
            return;
        }
        notifyMapOpenResult(safeApp, "failed");
    }

    /** 딥링크 스킴 화이트리스트 + 경로 조작 문자 검증. */
    private boolean isAllowedDeepLink(String link) {
        if (link == null || link.isEmpty() || link.length() > 2048 || link.contains("..")) {
            return false;
        }
        int idx = link.indexOf("://");
        if (idx <= 0) {
            return false;
        }
        String scheme = link.substring(0, idx).toLowerCase(Locale.ROOT);
        return ALLOWED_SCHEMES.contains(scheme);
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

    private String[] packagesForApp(String app) {
        if ("kakao".equals(app)) {
            return new String[]{PKG_KAKAO_MAP};
        }
        if ("naver".equals(app)) {
            return new String[]{PKG_NAVER_MAP};
        }
        if ("amap".equals(app)) {
            return new String[]{PKG_AMAP};
        }
        if ("google".equals(app)) {
            return new String[]{PKG_GOOGLE_MAPS};
        }
        return new String[0];
    }

    /** 패키지 직접 실행(getLaunchIntentForPackage) 폴백. 후보 패키지를 순서대로 시도한다. */
    private boolean tryOpenPackage(String[] pkgs) {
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

    private void notifyMapOpenResult(final String app, final String via) {
        final String safeApp = app == null ? "" : app.replaceAll("[^a-z]", "");
        final String safeVia = via == null ? "failed" : via.replaceAll("[^a-z]", "");
        final String js = "window.onMapOpenResult && window.onMapOpenResult('" + safeApp + "','" + safeVia + "');";
        mainHandler.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(js, null);
                }
            }
        });
    }

    /* ---------------- location (GPS -> JS: WGS84) ---------------- */

    private boolean hasLocationPermission() {
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    private void requestLocationFromJs() {
        if (hasLocationPermission()) {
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
            if (pendingGeoCallback != null) {
                GeolocationPermissions.Callback cb = pendingGeoCallback;
                String origin = pendingGeoOrigin;
                pendingGeoCallback = null;
                pendingGeoOrigin = null;
                cb.invoke(origin, granted, false);
                return;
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

    /* ---------------- lifecycle ---------------- */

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
        if (webView != null) {
            webView.stopLoading();
            webView.setWebViewClient(null);
            webView.removeJavascriptInterface("AndroidBridge");
            webView.loadUrl("about:blank");
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
