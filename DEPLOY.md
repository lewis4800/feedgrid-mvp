# 배포 런북 — FeedGrid (정적 웹앱, 비용 0원)

작성 2026-12-08 · 상태: **라이브 · HTTP 200**

## 공개 주소

| 항목 | 값 |
|---|---|
| 라이브 URL | **https://lewis4800.github.io/feedgrid-mvp/** |
| GitHub | `lewis4800/feedgrid-mvp` (**Public** — 무료 플랜 GitHub Pages는 공개 저장소에서만 동작) |
| 호스팅 | GitHub Pages · Deploy from a branch · `main` / `/ (root)` · HTTPS 강제 |
| 저장소 만든 시각 | 2026-12-07 23:52 KST (브라우저로 생성, `gh repo create`는 앱 토큰 권한 없음) |
| Pages 켠 방법 | GitHub 웹 Settings → Pages → Branch `main` / `(root)` → Save (API `POST /repos/.../pages`는 403 `Resource not accessible by integration`) |
| 첫 배포 확인 | 404 ×3 → 200 (약 45초), 이후 커밋마다 자동 재배포 |

## 왜 Render가 아니라 GitHub Pages인가

- **슬립 없음**: Render 무료 웹서비스는 15분 유휴 시 잠들어 첫 접속 30~50초. 정적 사이트는 CDN이라 첫 접속이 즉시.
- **750시간 한도 없음**: 기존 3종 앱의 무료 인스턴스 시간을 잡아먹지 않는다.
- **빌드 없음**: HTML/CSS/JS + Canvas + JSZip. 서버·DB·리드 저장이 필요 없어 Web Service가 필요 없다.
- 대가: 공개 저장소여야 한다(코드는 공개, 사진·설정은 브라우저 밖으로 나가지 않음).

## 재현 절차

```bash
cd work/feedgrid-mvp
git init && git add -A && git commit -m "…"
git remote add origin https://github.com/lewis4800/feedgrid-mvp.git
git push -u origin main
```

1. github.com/new → owner `lewis4800`, name `feedgrid-mvp`, **Public**, README/gitignore 추가 없이 생성
   (`gh repo create`는 `Resource not accessible by integration (createRepository)`로 실패)
2. Settings → Pages → Source `Deploy from a branch` → `main` / `(root)` → Save
3. `https://lewis4800.github.io/feedgrid-mvp/` 가 200이 될 때까지 10~15초 간격으로 확인

## 검증 (2026-12-08, 라이브 URL 대상 `tools/test_ui.py`, Chromium)

```
14/14 통과
통일성 점수 산출 83점 · 그리드 9칸 렌더 9/9 · 데모 팩 전환(딥다크 78점)
프리셋 적용(크림 베이지) 83→87점 · 칸 순서 교체 · 4:5 전환(1080×1350)
타이포 오버레이 9칸 · ZIP 9컷 다운로드(9개, 첫 장 1,973KB) · PNG/JPG 형식 선택
드래그 앤 드롭 순서 변경 · 사진 업로드 · 콘솔 에러 0
모바일 390px scrollWidth 390(넘침 없음) · 모바일 점수 표시 83 · 모바일 JS 에러 0
```

- 실브라우저(원격 Chrome) 확인: 데모 팩 자동 로드 → 9칸 렌더 → 83점/80·85·84 → 팁 2줄 표시. 캡처 `screenshots/00_live_desktop_chrome.png`
- 로컬 화면 캡처: `screenshots/01_desktop.png`(데스크톱), `screenshots/03_mobile_390.png`, `screenshots/03b_mobile_full.png`(390px)
- OG 이미지·데모 이미지 모두 200 (`/assets/og.png`, `/assets/demo/*/01..09.jpg`)
- 내보내기 실측(`tools/test_export.py`): PNG 1:1 → 9장 1080×1080 **20.6MB**, JPG 4:5 → 9장 1080×1350 **3.7MB**
  (화면 05번 영역에서 형식 선택, 기본값 PNG 무손실)

## 테스트 실행 메모 (이 작업 환경)

Playwright의 Chromium이 `libnspr4.so` 등 13개 라이브러리를 못 찾아 그대로는 실행되지 않는다.
Debian bookworm `.deb` 13개를 `dpkg-deb -x`로 풀어 `LD_LIBRARY_PATH`로 붙이면 실행된다.

```bash
export LD_LIBRARY_PATH=/workspace/work/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/work/.pwlibs/root/lib/x86_64-linux-gnu
BASE=https://lewis4800.github.io/feedgrid-mvp/ python3 tools/test_ui.py
```

`file://`로 열면 캔버스가 테인트되어 `getImageData`가 막히므로 반드시 http(s)로 연다.

## 다음에 할 일

1. 구글 서치콘솔·네이버 서치어드바이저에 `https://lewis4800.github.io/feedgrid-mvp/` 등록
   (기존 3종 앱과 같은 계정, 사이트맵 `sitemap.xml` 제출)
2. 크몽 상품(`인스타 감성 피드 디자인` 계열)에 앱 링크 연결 — 상세페이지 본문 대신 답변·채팅에서 안내
3. 커뮤니티 배포: 크박·디스콰이엇·자랑터·쇼들리에 (기존 웹앱 3종과 같은 채널, 1일 1건 제한 주의)
4. 반응이 붙으면: 도메인 연결(연 1~2만원) → 9컷 워터마크 없는 유료 프리셋·결제 없이도 크몽 외주 CTA로 전환
