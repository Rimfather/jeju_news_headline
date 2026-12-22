# 스마트길찾기 — 보안 적용 내역 · 검증 요약

앱 패키지: `com.rimfather.smartnav` · 앱 이름: **스마트길찾기** (Smart Navigator) · versionCode `1`, versionName `"1.0.0"`
대상: Android (minSdk 24 / compileSdk 34 / targetSdk 34) + iPhone PWA (`https://rimfather.github.io/jeju_news_headline/smart-nav/`)

---

## 1. 적용한 보안 설정 (정적 검증 대상)

### AndroidManifest.xml
| 항목 | 설정 | 목적 |
|---|---|---|
| `android.permission.INTERNET` | **없음** | 완전 오프라인 UI — WebView 네트워크 전송·트래킹 원천 차단 |
| `ACCESS_FINE_LOCATION` · `ACCESS_COARSE_LOCATION` | **이 둘만 선언** | 현 위치 자동 감지(국가 판별·출발지 좌표). 좌표는 기기 밖으로 나가지 않음 |
| `<queries>` 패키지 4개 | `com.google.android.apps.maps`, `net.daum.android.map`, `com.nhn.android.nmap`, `com.autonavi.minimap` | 구글지도·카카오맵·네이버지도·고덕지도 설치 여부 조회·직접 실행 (Android 11+) |
| `<queries>` 스킴 인텐트 7개 | `kakaomap`, `nmap`, `androidamap`, `amapuri`, `iosamap`, `geo`, `https` | 허용된 지도 앱 딥링크 조회, 허용 호스트 https 지도 링크의 시스템 브라우저 호출 |
| `android:allowBackup` / `fullBackupContent` | `false` / `false` | 백업을 통한 데이터 추출 차단 |
| `android:dataExtractionRules` | `@xml/data_extraction_rules` | Android 12+ 클라우드 백업·기기 이전 차단 |
| `android:usesCleartextTraffic` / `networkSecurityConfig` | `false` / `cleartextTrafficPermitted="false"` | 평문 HTTP 이중 차단 |
| `android:exported` | 런처 `MainActivity` 에만 `true` | 외부 컴포넌트 노출 최소화 |

### MainActivity.java (`com.rimfather.smartnav`)
- `WebView.setWebContentsDebuggingEnabled(false)`
- `setAllowFileAccess(false)` · `setAllowFileAccessFromFileURLs(false)` · `setAllowUniversalAccessFromFileURLs(false)` · `setAllowContentAccess(false)` · `setBlockNetworkLoads(true)` · `setSaveFormData(false)` · `MIXED_CONTENT_NEVER_ALLOW` · `setJavaScriptCanOpenWindowsAutomatically(false)` · `setSupportMultipleWindows(false)`
- `setGeolocationEnabled(true)` — WebView `navigator.geolocation` 은 `WebChromeClient.onGeolocationPermissionsShowPrompt` 에서 **번들 자산 출처(`file://`, `file:///android_asset/`)만** 허용하고, 런타임 위치 권한(`requestPermissions`)을 받은 뒤에만 `callback.invoke(origin, true, false)` 한다. 그 밖의 출처는 즉시 거부.
- **WebView 외부 요청 차단**: `shouldInterceptRequest` 가 `file:///android_asset/` 이외의 모든 요청을 차단(403). `shouldOverrideUrlLoading`(WebResourceRequest·String 둘 다)은 번들 자산만 WebView 에서 열고, 허용 호스트의 https 링크는 **시스템 기본 브라우저**(`Intent.ACTION_VIEW` + `CATEGORY_BROWSABLE` + `FLAG_ACTIVITY_NEW_TASK`)로 넘기며, 나머지는 모두 차단한다.
- **https 호스트 화이트리스트** (`ALLOWED_WEB_HOSTS` + `isAllowedExternalUrl`): `https` 스킴만, `www.google.com`, `maps.google.com`, `map.kakao.com`, `map.naver.com`, `uri.amap.com`, `ditu.amap.com` 호스트만 허용. `..` 포함 URL, userinfo(`@`) 포함 URL, `http`, 2048자 초과, 그 밖의 호스트는 열지 않는다.
- **JS 브리지 `AndroidBridge`** (문자열 인자만 받는 `@JavascriptInterface` 5개 메서드):
  - `openMap(app, primary, fallback, webUrl)` — 앱 키는 `google|kakao|naver|amap` 만 허용. `google` 은 허용 https URL 을 `com.google.android.apps.maps` 패키지로 먼저 열고(`tryOpenAppUrl`) 실패 시 기본 브라우저로 폴백. `kakao|naver|amap` 은 ① 1차 딥링크(`kakaomap://`, `nmap://`, `androidamap://`) ② 2차 딥링크(`kakaomap://open`, `amapuri://route/plan/?...`) ③ 패키지 직접 실행(`getLaunchIntentForPackage`: `net.daum.android.map`, `com.nhn.android.nmap`, `com.autonavi.minimap`) ④ 허용 호스트 https 웹 URL(기본 브라우저) 순으로 폴백.
  - `openExternal(url)` — 위 https 호스트 화이트리스트 검증을 통과한 URL 만 시스템 기본 브라우저로 연다.
  - `copyText(text)` — 300자 제한, 제어문자 제거 후 일반 텍스트로만 기록.
  - `getClipboard()` — 사용자가 '붙여넣기'를 눌렀을 때만 클립보드 텍스트를 300자까지 읽어 반환. 그 밖의 호출 없음.
  - `getLocation()` — 위치 권한 확인 후 없으면 런타임 권한 요청(`requestPermissions`), 거부 시 `window.onDeviceLocation(0,0,'denied')`. 위치는 `LocationManager`(GPS→NETWORK→PASSIVE)로만 읽어 WGS84 좌표를 JS 에 전달.
  - 결과 콜백: `window.onMapOpenResult(app, via)`(허용된 `api`/`via` 문자열만 정규식 `[^a-z]` 제거 후 주입), `window.onDeviceLocation(lat, lon, err)`.
  - 딥링크 스킴 화이트리스트: `kakaomap`, `nmap`, `androidamap`, `amapuri`, `iosamap` — 그 밖의 스킴·`..` 포함·2048자 초과 URI 는 거부.
- JS 브리지 이름: `AndroidBridge`

### build.gradle / ProGuard
- `release`: `minifyEnabled true`, `shrinkResources true`, `proguard-android-optimize.txt` + `proguard-rules.pro`
- `proguard-rules.pro`: `@JavascriptInterface` 메서드·`MainActivity$AppBridge` 보존, 릴리스에서 `Log.v/d` 제거
- release 서명은 환경 변수(`KEYSTORE_FILE` 등)가 있을 때만 적용, 키스토어는 `.gitignore` 로 제외

### 웹 / PWA (iPhone)
- 100% 정적 파일(외부 CDN·폰트·스크립트·분석 없음). 외부 URL 은 지도 웹 폴백(`https://www.google.com/maps/...`, `https://map.kakao.com/link/search/...`, `https://map.naver.com/p/search/...`, `https://uri.amap.com/search?keyword=...`)만 존재하며 모두 `https`.
- 목적지는 `sanitizeQuery`(제어문자·연속 공백 정리, 200자 제한) 후 `encodeURIComponent` 로만 딥링크·웹 URL 에 넣는다(`&`·`=`·`#` 등 구분자 주입 불가).
- 좌표는 `isValidCoord`(유한값, `0,0` 거부, 범위 검사) 통과 시에만 국가 판별·`origin` 에 사용.
- 브라우저/PWA 딥링크 실행은 `launchFromBrowser`: 딥링크 시도 후 1.4초 안에 앱이 열려 페이지가 숨겨지면(`visibilitychange`) 웹 폴백 타이머를 즉시 취소하고, 앱이 없으면 허용된 https 지도 URL 로 폴백.
- `serviceWorker` 는 `https:`/`localhost` 에서만 등록(Android WebView `file:` 에서는 미등록), 오프라인 캐시 우선(cache-first), `PRECACHE` 는 앱 파일·아이콘 7개뿐이며 교차 출처 요청은 처리하지 않음.
- `localStorage` 에는 언어·이동 수단·한국 지도 앱·수동 지역·최근 검색어(최대 20개)만 저장(개인식별 정보 없음).
- 안드로이드 앱의 번들 자산(`android/app/src/main/assets/index.html`)과 PWA `smart_nav/web/`, `smart-nav/` 의 `index.html` 은 바이트 단위로 동일하다.

---

## 2. 검증 (로컬 실행)

- `smart_nav/verify.py` — 정적·보안·단위 검사:
  - index.html 3개 사본 동일, app-meta(버전·패키지), manifest/sw.js(PWA, precache 7개, `smart-nav-v1.0.0-`), 아이콘 크기(192/512/maskable/apple-touch 180)와 Android mipmap 5종.
  - I18N 4개 국어 52키 = 208문자열 키 누락 0건·빈 값 0건·플레이스홀더 일치, 템플릿 `t()/tf()` 키와 I18N 키 집합 일치.
  - `AndroidManifest.xml` 권한(위치 2개만·`INTERNET` 없음), `<queries>` 패키지 4·스킴 인텐트 7, `allowBackup/fullBackupContent/usesCleartextTraffic=false`, exported 1회.
  - `MainActivity.java` 보안 플래그·`WebChromeClient.onGeolocationPermissionsShowPrompt`·런타임 위치 권한·`AndroidBridge` 메서드 5개·스킴/호스트/패키지 화이트리스트·`https?://` 리터럴 없음.
  - quickjs 로 실제 스크립트 실행: `detectCountry` 14개 도시(서울·제주·부산·울릉도·독도→KR, 상하이·베이징·시안→CN, 홍콩·마카오·타이베이·도쿄·파리·뉴욕→OTHER) + NaN/범위 밖 null, `buildLinks` 9개 조합(Google/Kakao/Naver/Amap Android·iOS·웹, 이동 수단 t=0/1/2, origin 유무)과 특수문자 이스케이프(`&`, `=`, `?`, `#`, `%`, 한글·중문).
  - 기존 앱 폴더(`server.py`, `index.html`, `android/`, `china_menu_android/`, `asia_menu_app/`, `asia-menu/`, `europe_menu_app/`, `europe-menu/`, `shanghai_master/`, `shanghai-master/`)가 `c0ee9e9` 대비 수정되지 않았는지 git diff 검사.
  - 결과: **ALL STATIC CHECKS PASSED**
- `smart_nav/test_js.py` — quickjs 기능 테스트:
  - 초기 렌더(ko·KR·대중교통·구글지도·지역 칩 4·이동 수단 3·지도 앱 3·보조 앱 2), 브리지 위치(제주) → KR, geolocation 위치(서울) → KR 및 `enableHighAccuracy`, 권한 거부(code 1)·timeout(3)·unavailable(2)·API 없음 처리.
  - 수동 지역 칩(자동 감지/한국/중국/기타 해외): 즉시 지도 옵션 전환·배지 `수동 선택`·localStorage 저장·auto 복귀, 중국(상하이) → 고덕지도 고정, 해외(도쿄) → 구글지도 고정.
  - 링크 생성: Google `travelmode`+`origin`, Kakao `kakaomap://search?q=`→`kakaomap://open`→웹, Naver `nmap://search?query=...&appname=com.rimfather.smartnav`, Amap Android `androidamap://keywordNavi`→`amapuri://route/plan/`(t=0/1/2), Amap iOS `iosamap://path`, 웹 폴백.
  - 딥링크 시도 → 1.4초 폴백, 페이지가 숨겨지면 폴백 취소(visibilitychange), Android WebView 브리지 `openMap` 인자.
  - 이동 수단 3종 저장, 한국 지도 앱 선택(구글/카카오/네이버) 저장·보조 앱 바로 열기, 최근 검색(공백 정리·중복 제거·최대 20·개별 삭제·전체 삭제·저장소 복원), Enter 검색, 지우기, 주소 복사(브리지/navigator.clipboard/legacy), 붙여넣기(브리지/getClipboard·navigator.clipboard·거부·미지원)와 토스트.
  - 4개 국어 전환(ko/en/ja/zh) + 저장소 복원 + 잘못된 저장값 폴백, `onMapOpenResult`(deeplink/package/app/browser/failed) 토스트.
  - 결과: **ALL JS FUNCTIONAL TESTS PASSED**
- 실제 브라우저(Chromium/Playwright) 검증: GitHub Pages 라이브 URL 로드, 언어 전환, 지역 선택, 최근 검색, 콘솔 오류 0.
