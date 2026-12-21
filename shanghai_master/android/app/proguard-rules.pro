# 상하이마스터 (com.rimfather.shanghaimaster) release R8/ProGuard rules

# JavaScript bridge methods must survive minification (called from WebView JS).
-keepattributes JavascriptInterface
-keepattributes *Annotation*
-keepclassmembers class com.rimfather.shanghaimaster.MainActivity$AudioBridge {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class com.rimfather.shanghaimaster.MainActivity$AudioBridge { *; }
-keepclassmembers class com.rimfather.shanghaimaster.MainActivity$AppBridge {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class com.rimfather.shanghaimaster.MainActivity$AppBridge { *; }

# Strip verbose logging in release builds.
-assumenosideeffects class android.util.Log {
    public static *** v(...);
    public static *** d(...);
}
