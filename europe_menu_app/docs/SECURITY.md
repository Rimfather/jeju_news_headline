# 유럽메뉴학습 — 보안 적용 내역 · 구글플레이 출시 체크리스트

앱 패키지: `com.rimfather.europemenu` · 앱 이름: **유럽메뉴학습** · versionCode `1`, versionName `"1.0.0"`
대상: Android (minSdk 24 / compileSdk 34 / targetSdk 34) + iPhone PWA

---

## 1. 적용한 보안 설정 (정적 검증 대상)

### AndroidManifest.xml
| 항목 | 설정 | 목적 |
|---|---|---|
| `<uses-permission android:name="android.permission.INTERNET">` | **없음** | 완전 오프라인 — 네트워크 전송·트래킹 원천 차단 |
| `android:allowBackup` | `false` | ADB/클라우드 백업을 통한 학습 데이터 추출 차단 |
| `android:fullBackupContent` | `false` | 레거시 백업 제외 |
| `android:dataExtractionRules` | `@xml/data_extraction_rules` (모든 도메인 exclude) | Android 12+ 클라우드 백업·기기 이전 차단 |
| `android:usesCleartextTraffic` | `false` | 평문 HTTP 금지 |
| `android:networkSecurityConfig` | `@xml/network_security_config` (`cleartextTrafficPermitted="false"`) | 평문 통신 이중 차단 |
| `android:exported` | 런처 `MainActivity` 에만 `true` | 외부 컴포넌트 노출 최소화 |
| `android:debuggable` | 미지정 (release 빌드에서 자동 `false`) | 디버그 빌드 외 디버깅 불가 |

### MainActivity.java (`com.rimfather.europemenu`)
- **TTS 미사용** — `android.speech.tts.TextToSpeech` import/호출 없음. 미리 만든 `assets/audio/<id>.mp4` 만 `MediaPlayer` + `AssetFileDescriptor` 로 재생.
- `WebView.setWebContentsDebuggingEnabled(false)` — 릴리스 보안 기준, 원격 WebView 디버깅 항상 비활성화.
- `setJavaScriptEnabled(true)` (로컬 번들 UI 구동용) 외 안전 설정:
  - `setAllowFileAccessFromFileURLs(false)`
  - `setAllowUniversalAccessFromFileURLs(false)`
  - `setAllowFileAccess(false)` — assets(`file:///android_asset/`)만 로드
  - `setAllowContentAccess(false)`
  - `setBlockNetworkLoads(true)`
  - `setSaveFormData(false)`
  - `setGeolocationEnabled(false)`
  - `setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW)`
  - `setDatabaseEnabled(false)`, `setJavaScriptCanOpenWindowsAutomatically(false)`, `setSupportMultipleWindows(false)`
- **외부 URL 차단**:
  - `shouldOverrideUrlLoading` — `file:///android_asset/` 로 시작하지 않으면 모두 차단
  - `shouldInterceptRequest` — asset 이외의 모든 요청에 `403 Forbidden` 빈 응답
- **`@JavascriptInterface` 입력 화이트리스트**:
  - `ID_PATTERN = ^[a-z0-9_]{1,64}$` 정규식 통과 시에만 `audio/<id>.mp4` 로드
  - `../`, `/`, `.`, 대문자·유니코드·공백 등 Path Traversal 입력은 즉시 무시
  - `playQueue` 도 쉼표로 나눈 각 id 를 동일 정규식으로 검증
- JS 브리지 이름: `AndroidAudio` (`play`, `playQueue`, `stop`, `isPlaying`)

### build.gradle / ProGuard
- `release` 빌드: `minifyEnabled true`, `shrinkResources true`, `proguard-android-optimize.txt` + `proguard-rules.pro`
- `proguard-rules.pro`: `@JavascriptInterface` 메서드·`AudioBridge` 클래스 보존(`-keepattributes JavascriptInterface`), 릴리스에서 `Log.v/d` 제거
- release 서명은 환경 변수(`KEYSTORE_FILE`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`)가 있을 때만 적용 → 키스토어 없이도 CI 에서 debug APK 빌드 가능
- `.gitignore`: `*.jks`, `*.keystore` 제외 — 키스토어는 저장소에 커밋하지 않음

### 웹 / PWA (iPhone)
- 100% 정적 파일(외부 CDN·폰트·스크립트·분석 없음)
- `serviceWorker` 는 https/localhost 에서만 등록, 오프라인 캐시 우선(cache-first)
- 재생 id 는 JS 에서도 `/^[a-z0-9_]{1,64}$/` 검증
- `localStorage` 에는 학습 진행 값만 저장(개인식별 정보 없음)

---

## 2. 구글플레이 출시 체크리스트

- [x] `versionCode 1` / `versionName "1.0.0"` / `applicationId com.rimfather.europemenu`
- [x] `targetSdk 34` (Play 정책 최신 대상 API 충족)
- [x] `INTERNET` 권한 없음 → Play Console **데이터 보안(Data safety)** 설문에서 「수집하는 데이터 없음」으로 응답 가능
- [x] 개인정보처리방침 초안 준비: `europe_menu_app/docs/PRIVACY_POLICY.md` (호스팅 후 Play Console 개인정보처리방침 URL 로 등록)
- [x] 광고 없음 · 인앱결제 없음 · 계정 없음
- [x] 앱 아이콘 512×512(PWA), Android mipmap 5종(48~192px) + adaptive icon
- [ ] **업로드용 AAB + 서명 키스토어 생성** (아래 3번)
- [ ] Play Console 앱 등록: 이름 「유럽메뉴학습」, 카테고리 「교육」, 콘텐츠 등급 설문(광고·폭력·도박 없음)
- [ ] 테스트 트랙(내부 테스트)에 AAB 업로드 후 실기기 확인

---

## 3. 서명 키스토어 + AAB 빌드 (출시용)

키스토어는 절대 저장소에 커밋하지 말고 로컬 또는 GitHub Secrets 에만 보관합니다.

```bash
# 1) 업로드 키 생성 (1회)
keytool -genkeypair -v -keystore europe-menu-upload.jks -alias upload \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Rimfather, OU=EuropeMenu, O=Rimfather, L=Jeju, C=KR"
base64 -w0 europe-menu-upload.jks > europe-menu-upload.jks.b64
```

GitHub 저장소 → Settings → Secrets and variables → Actions 에 등록:

| Secret | 값 |
|---|---|
| `KEYSTORE_BASE64` | `europe-menu-upload.jks.b64` 내용 전체 |
| `KEYSTORE_PASSWORD` | 키스토어 비밀번호 |
| `KEY_ALIAS` | `upload` |
| `KEY_PASSWORD` | 키 비밀번호 |

업로드용 AAB 워크플로 예시(별도 `.github/workflows/` 파일):

```yaml
name: Build Europe Menu AAB
on:
  workflow_dispatch:
jobs:
  release:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: europe_menu_app/android
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with: { distribution: temurin, java-version: "17" }
      - uses: android-actions/setup-android@v3
        with:
          packages: "platform-tools platforms;android-34 build-tools;34.0.0"
          accept-android-sdk-licenses: true
          log-accepted-android-sdk-licenses: false
      - uses: gradle/actions/setup-gradle@v4
        with: { gradle-version: "8.7" }
      - name: Decode keystore
        run: echo "${{ secrets.KEYSTORE_BASE64 }}" | base64 -d > "$RUNNER_TEMP/upload.jks"
      - name: Build release AAB
        env:
          KEYSTORE_FILE: ${{ runner.temp }}/upload.jks
          KEYSTORE_PASSWORD: ${{ secrets.KEYSTORE_PASSWORD }}
          KEY_ALIAS: ${{ secrets.KEY_ALIAS }}
          KEY_PASSWORD: ${{ secrets.KEY_PASSWORD }}
        run: gradle bundleRelease --stacktrace
      - uses: actions/upload-artifact@v4
        with:
          name: europe-menu-release-aab
          path: europe_menu_app/android/app/build/outputs/bundle/release/app-release.aab
          if-no-files-found: error
```

Play Console 에는 이 AAB 를 업로드합니다. (디버그 APK 는 테스트 설치용이며 스토어 업로드 불가)

---

## 4. 검증 결과 요약 (로컬 빌드 시점)

`europe_menu_app/verify.py`·`europe_menu_app/test_js.py` 로 자동 검증:
- 4개 언어 I18N 키 100% 일치, 빈 값 0
- 9개국 324개 항목(단어 180 + 대표 메뉴 144) + 대표 메뉴 예시 전용 음성 131개 ↔ `.mp4` 455개 1:1 매칭, 누락 0 · 여분 0
- 9개국 360개 대표 메뉴 예시 전부에 🔊 음성 연결(`examples_without_audio == 0`)
- 전 파일 AAC · mono · 24kHz · faststart · duration > 0.25s · 48kbps
- quickjs 기능 테스트: 국가 9개 전환, 언어 4개 전환, 학습 카드/암기, 메뉴·단어·섞어서 퀴즈, 4개 언어+원어+발음 검색(유럽 문자 접기: é→e, č→c, ć→c, š→s, ž→z, ß→ss, œ→oe, ü→u 등), `AndroidAudio.play(id)` 정규식 검증 및 Path Traversal 차단
- 보안 정적 검사: INTERNET 권한 0, TextToSpeech 0, 외부 http(s) URL 0, `allowBackup="false"`, `usesCleartextTraffic="false"`, `setAllowFileAccessFromFileURLs(false)` 확인
