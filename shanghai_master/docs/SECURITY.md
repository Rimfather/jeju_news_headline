# 상하이마스터 — 보안 적용 내역 · 검증 요약

앱 패키지: `com.rimfather.shanghaimaster` · 앱 이름: **상하이마스터** · versionCode `4`, versionName `"1.3.0"`
대상: Android (minSdk 24 / compileSdk 34 / targetSdk 34) + iPhone PWA

---

## 1. 적용한 보안 설정 (정적 검증 대상)

### AndroidManifest.xml
| 항목 | 설정 | 목적 |
|---|---|---|
| `android.permission.INTERNET` | **없음** | 완전 오프라인 — 네트워크 전송·트래킹 원천 차단 |
| `ACCESS_FINE_LOCATION` · `ACCESS_COARSE_LOCATION` | **이 둘만 선언** | '가까운 순 정렬' 용도. 좌표는 기기 밖으로 나가지 않음 |
| `<queries>` | 패키지 7개: `com.autonavi.minimap`, `com.sdu.didi.psnger`, `com.didiglobal.passenger`, `com.eg.android.AlipayGphone`, `hk.alipay.wallet`, `com.tencent.mm`, `com.dianping.v1` / 스킴 인텐트 9개: `dianping`, `alipays`, `alipay`, `weixin`, `diditaxi`, `androidamap`, `amapuri`, `iosamap`, `https` | 허용된 외부 앱 딥링크·패키지 실행, 허용 호스트 https 링크의 시스템 브라우저 호출용 가시성 (Android 11+) |
| `android:allowBackup` / `fullBackupContent` | `false` / `false` | 백업을 통한 데이터 추출 차단 |
| `android:dataExtractionRules` | `@xml/data_extraction_rules` | Android 12+ 클라우드 백업·기기 이전 차단 |
| `android:usesCleartextTraffic` / `networkSecurityConfig` | `false` / `cleartextTrafficPermitted="false"` | 평문 HTTP 이중 차단 |
| `android:exported` | 런처 `MainActivity` 에만 `true` | 외부 컴포넌트 노출 최소화 |

### MainActivity.java (`com.rimfather.shanghaimaster`)
- **TTS 미사용** — `android.speech.tts.TextToSpeech` import/호출 없음. `assets/audio/<id>.mp4` 만 `MediaPlayer` 로 재생.
- `WebView.setWebContentsDebuggingEnabled(false)`
- `setAllowFileAccess(false)` · `setAllowFileAccessFromFileURLs(false)` · `setAllowUniversalAccessFromFileURLs(false)` · `setAllowContentAccess(false)` · `setBlockNetworkLoads(true)` · `setSaveFormData(false)` · `setGeolocationEnabled(false)` · `MIXED_CONTENT_NEVER_ALLOW`
- **WebView 외부 요청 차단**: `shouldInterceptRequest` 가 `file:///android_asset/` 이외의 모든 요청을 차단(403). `shouldOverrideUrlLoading`(WebResourceRequest·String 둘 다)은 번들 자산만 WebView 에서 열고, 허용 호스트의 https 외부 링크는 WebView 가 아니라 **시스템 기본 브라우저**(`Intent.ACTION_VIEW` + `CATEGORY_BROWSABLE` + `FLAG_ACTIVITY_NEW_TASK`)로 넘기며, 나머지는 모두 차단한다.
- **https 외부 링크 화이트리스트** (`ALLOWED_WEB_HOSTS` + `isAllowedExternalUrl` + `tryOpenExternal`): `https` 스킴만, `blog.naver.com`, `m.blog.naver.com`, `m.search.naver.com`, `search.naver.com`, `uri.amap.com`, `*.tistory.com` 호스트만 허용. `..` 포함 URL·userinfo(`@`) 포함 URL·http·기타 스킴·화이트리스트 밖 호스트는 열지 않는다.
- **JS 브리지 1 `AndroidAudio`**: `play`, `playQueue`, `stop`, `isPlaying` — 오디오 id 는 `^[a-z0-9_]{1,64}$` 정규식 통과 시에만 `audio/<id>.mp4` 로드(Path Traversal 차단).
- **JS 브리지 2 `AndroidBridge`**: `openDeepLink`, `copyText`, `openExternal`, `getLocation`
  - `openExternal` 은 위 https 화이트리스트 검증을 통과한 URL 만 시스템 기본 브라우저로 연다(블로그 후기·고덕지도 검색 링크 전용).
  - 딥링크 스킴 화이트리스트: `androidamap`, `amapuri`, `iosamap`, `diditaxi`, `alipays`, `alipay`, `weixin`, `dianping` — 그 밖의 스킴·`..` 포함 URL은 거부하고 `window.onDeepLinkResult(scheme, false)` 로 알림.
  - **다중 폴백 실행**: ① 전달 URI `ACTION_VIEW` 직접 `startActivity`(사전 조회 없이, `ActivityNotFoundException`/`SecurityException` catch) → ② 스킴별 2차 URI(디엔핑 `dianping://home`, 알리페이 `alipay://`) → ③ `getLaunchIntentForPackage` 패키지 직접 실행(디엔핑 `com.dianping.v1`, 고덕지도 `com.autonavi.minimap`, 디디 `com.sdu.didi.psnger`·`com.didiglobal.passenger`, 알리페이 `com.eg.android.AlipayGphone`·`hk.alipay.wallet`, 위챗 `com.tencent.mm`). 모든 시도는 화이트리스트 검증을 통과한 URI 에만 적용.
  - `copyText` 는 300자 제한, 클립보드에 일반 텍스트로만 기록.
  - `getLocation` 은 위치 권한을 확인하고 없으면 런타임 권한을 요청(`requestPermissions`), 거부 시 `window.onDeviceLocation(0,0,'denied')`. 위치는 `LocationManager` 로만 읽고 JS 에 WGS84 좌표를 넘겨 JS 에서 GCJ-02 로 변환한다.
- JS 브리지 이름: `AndroidAudio`, `AndroidBridge`

### build.gradle / ProGuard
- `release`: `minifyEnabled true`, `shrinkResources true`, `proguard-android-optimize.txt` + `proguard-rules.pro`
- `proguard-rules.pro`: `@JavascriptInterface` 메서드·`AudioBridge`·`AppBridge` 보존, 릴리스에서 `Log.v/d` 제거
- release 서명은 환경 변수(`KEYSTORE_FILE` 등)가 있을 때만 적용, 키스토어는 `.gitignore` 로 제외

### 웹 / PWA (iPhone)
- 100% 정적 파일(외부 CDN·폰트·스크립트·분석 없음). 외부 URL 은 고덕지도 웹 fallback(`https://uri.amap.com/...`)과 식당·카페 블로그 후기 링크(네이버 블로그·검색, `*.tistory.com`)만 허용.
- JS 에서도 딥링크 스킴 화이트리스트(`isAllowedDeepLink`), 웹 URL 호스트 화이트리스트(`isAllowedWebUrl`/`openWebExternal` — https + `blog.naver.com`, `m.blog.naver.com`, `m.search.naver.com`, `search.naver.com`, `uri.amap.com`, `*.tistory.com`, 그 밖엔 열지 않음), 오디오 id 정규식(`SAFE_ID`)을 이중 검증.
- `serviceWorker` 는 https/localhost 에서만 등록, 오프라인 캐시 우선(cache-first), 전체 오디오 241개 프리캐시.
- `localStorage` 에는 언어·암기·퀴즈 기록·직접 추가한 질문 문장만 저장(개인식별 정보 없음).

---

## 2. 검증 (로컬 실행)

- `shanghai_master/verify.py` — 장소 116곳(음식·카페 7종 각 15곳 + 관광지 11곳)/카테고리 8종/블로그 후기 링크(직접 게시글 40곳 + 네이버 블로그 검색 65곳, https 호스트 화이트리스트·한국어 검색어 검증)/문장 90개(식당 20·쇼핑 15·호텔 15·디디 15·지하철 15·응급 10 + 내 문장)/메뉴 54+45/오디오 241개 1:1·ffprobe(AAC mono 24kHz 48kbps faststart), `📋 주소 복사`·`📝 블로그 후기`·`한국인 TOP 15` 타이틀·4개 언어 I18N 키 일치, index.html 3개 사본 동일, manifest/sw.js(v1.3.0), manifest·권한·Java 화이트리스트 정적 검사, 금지 기능(일정·주문 메모·장바구니·환율 계산기·TextToSpeech·INTERNET) 미포함 검사.
- `shanghai_master/test_js.py` — quickjs 기능 테스트: 주소 복사(중국어 상호+주소, 116곳)·고덕지도 안내 토스트, 블로그 후기 버튼(음식·카페 105곳, 직접 게시글/네이버 검색 URL)·`openExternal` 브리지·웹 URL 화이트리스트 거부, 카테고리별 `한국인 TOP 15` / `관광지 · 한국인 추천 11` 타이틀(전체 보기 섹션 8개 포함), 4개 언어 전환, 장소 카테고리 필터, WGS84→GCJ-02 변환(서울·상하이·디즈니), 하버사인 거리·정렬, GPS 콜백→자동 정렬, 권한 거부 시 수동 모드 유지, 고덕지도 핀/길찾기 URL(Android/iOS/웹 fallback), 디디 텍스트 복사, 딥링크 화이트리스트·Path Traversal 거부, 메뉴 학습·퀴즈·목록·검색, 질문하기 카드(90문장)·화면 제목·큰 글씨 오버레이·직접 문장 추가/삭제·localStorage 영구 저장, 디엔핑 상호 검색 딥링크(`dianping://searchshoplist?keyword=`)·빠른 실행(`dianping://home`), 4개 언어 탭 라벨(질문하기/Ask/質問する/提问).
- 실제 브라우저(Chromium/Playwright) 검증: 페이지 로드·탭 전환·콘솔 오류 0.
