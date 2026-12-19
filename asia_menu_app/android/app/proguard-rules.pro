# 아시아 메뉴 학습 (com.rimfather.asiamenu) release R8/ProGuard rules

# JavaScript bridge methods must survive minification (called from WebView JS).
-keepattributes JavascriptInterface
-keepattributes *Annotation*
-keepclassmembers class com.rimfather.asiamenu.MainActivity$AudioBridge {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class com.rimfather.asiamenu.MainActivity$AudioBridge { *; }

# Strip verbose logging in release builds.
-assumenosideeffects class android.util.Log {
    public static *** v(...);
    public static *** d(...);
}
