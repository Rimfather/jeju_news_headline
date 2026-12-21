# 유럽메뉴학습 (com.rimfather.europemenu) release R8/ProGuard rules

# JavaScript bridge methods must survive minification (called from WebView JS).
-keepattributes JavascriptInterface
-keepattributes *Annotation*
-keepclassmembers class com.rimfather.europemenu.MainActivity$AudioBridge {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class com.rimfather.europemenu.MainActivity$AudioBridge { *; }

# Strip verbose logging in release builds.
-assumenosideeffects class android.util.Log {
    public static *** v(...);
    public static *** d(...);
}
