# 스마트길찾기 (com.rimfather.smartnav) release R8/ProGuard rules

# JavaScript bridge methods must survive minification (called from WebView JS).
-keepattributes JavascriptInterface
-keepattributes *Annotation*
-keepclassmembers class com.rimfather.smartnav.MainActivity$AppBridge {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class com.rimfather.smartnav.MainActivity$AppBridge { *; }

# Strip verbose logging in release builds.
-assumenosideeffects class android.util.Log {
    public static *** v(...);
    public static *** d(...);
}
