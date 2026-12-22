# FeedGrid — 인스타 피드 9컷 그리드 & 톤앤매너 시뮬레이터

사진 9장을 올리기 전에 3×3 인스타그램 프로필 그리드에서 색감·무드·여백을 미리 맞추고,
톤 통일 프리셋으로 9장을 한 번에 보정한 뒤 1080px PNG 9장을 ZIP으로 받는 **정적 웹앱**입니다.

- 라이브: https://lewis4800.github.io/feedgrid-mvp/
- 스택: 순수 HTML/CSS/JS + Canvas 2D + JSZip. 서버 없음, 빌드 없음, 계정 없음.
- 개인정보: 업로드한 사진은 브라우저 메모리에서만 처리되고 어디에도 전송·저장되지 않습니다.
  (설정값과 계정명·바이오 문구만 `localStorage`에 저장)

## Free tools — browser calculators (no signup)

Four standalone HTML calculators, no build and no backend. Each one is a single file; nothing you type leaves the browser.

| Calculator | What it does | Live |
|---|---|---|
| **Etsy fee calculator 2026** | Listing $0.20, 6.5% transaction on item + shipping, 3% + $0.25 processing, Offsite Ads 15%/12% ($100 cap) → true profit, effective fee %, and the price for a target margin | https://lewis4800.github.io/feedgrid-mvp/etsy-fee-calculator.html |
| **1099 quarterly tax calculator 2026** | Federal income tax + self-employment tax, then the IRS safe-harbor amount (90% of this year vs 100%/110% of last year) and the four 1040-ES dates | https://lewis4800.github.io/feedgrid-mvp/1099-tax-calculator.html |
| **Airbnb co-host fee calculator 2026** | Nightly rate × nights + cleaning fees → the 15.5% single host fee (16% BR/MX) → co-host % on three bases → turnover cost → owner net | https://lewis4800.github.io/feedgrid-mvp/airbnb-cohost-calculator.html |
| **Homebuyer cash-to-close calculator 2026** | Down payment, closing costs, credits and earnest money → cash to close; P&I + tax + insurance + PMI; LTV and when PMI drops off | https://lewis4800.github.io/feedgrid-mvp/homebuyer-cash-to-close-calculator.html |

Keywords: etsy-fee-calculator, 1099-tax-calculator, quarterly-estimated-tax, airbnb-calculator, co-host-fee, mortgage-calculator, cash-to-close, free-tools, spreadsheets, static-site, github-pages.
All four are independent tools, not affiliated with Etsy, Airbnb, the IRS or any lender.

## 기능

| 구분 | 내용 |
|---|---|
| 3×3 그리드 | 실제 인스타 프로필 상단(아바타·계정명·바이오·하이라이트·탭) 모형 + 3×3 그리드, 1:1 / 4:5 전환 |
| 순서 편집 | 드래그 앤 드롭, 클릭 두 번(선택→맞바꿈), 키보드(Enter/Space) |
| 소스 | 사진 9장 업로드(다중 선택, 드래그&드롭) + 절차 생성 데모 팩 3종(빈티지 레드·미니멀 베이지·딥다크 뷰티) |
| 톤 프리셋 | 원본 / 빈티지 필름 / 크림 베이지 / 딥 에디토리얼 / 쿨 모던 + 강도 0~100% |
| 자동 정렬 | 컷마다 다른 노출·색온도를 9장 평균에 맞춤(토글) |
| 여백·질감 | 프레임 여백 0~14%, 필름 그레인, 비네트 |
| 타이포 | 세리프 이탤릭 / 대문자 라벨 / 작은 캡션 · 상·중·하단 · 3색 · 선택 칸 또는 9칸 전체 |
| 진단 | 색감 편차·명도 균형·시선 흐름 → 100점 + 컷 번호를 짚는 개선 팁 2가지 |
| 내보내기 | 1080×1080 또는 1080×1350, PNG(무손실) / JPG(1/6 용량) 9장을 `01`~`09` ZIP으로 |
| CTA | 크몽 프로필·이메일 의뢰 동선 |

## 로컬 실행

```bash
python3 -m http.server 8099     # 저장소 루트에서
# http://127.0.0.1:8099/
```

`file://`로 열면 캔버스가 테인트되어 톤 처리·내보내기가 막힙니다. 반드시 http로 엽니다.

## 구조

```
index.html                 KoraKit Lab 영어 무료 계산기 허브 (루트 "/", 2026-12-22부터)
feedgrid.html              FeedGrid 앱 마크업 + SEO/OG/JSON-LD (구 index.html, 2026-12-22 이동)
assets/css/style.css       FeedGrid 스타일(다크 스튜디오 + 인스타 목업)
assets/js/app.js           톤 엔진·점수·그리드·ZIP
assets/js/jszip.min.js     JSZip 3.10.1 (로컬 번들)
assets/demo/{pack}/01..09.jpg   데모 팩 27장(절차 생성)
assets/og.png              1200×630 공유 이미지
assets/favicon.svg
robots.txt · sitemap.xml · sitemap-core.xml · sitemap-states.xml · sitemap-index.xml
tools/                     데모 팩·OG 생성기, 브라우저 테스트, 캡처, build_sitemaps.py, seo_audit_full.py
```

## 톤 엔진 메모

- 미리보기와 내보내기가 **같은 함수**(`paintCell`)를 쓰므로 화면과 ZIP 결과가 일치합니다.
- 색 변환은 per-channel LUT(색온도→대비→밝기→섀도 리프트) + 채도·페이드·그레인·비네트 순서의 픽셀 연산입니다.
  프리뷰는 셀 크기(≈300px), 내보내기는 1080px에서 같은 코드로 다시 계산합니다.
- 점수는 보정 **후** 픽셀로 계산합니다. 그래서 프리셋을 바꾸면 점수가 즉시 달라집니다.
- 프레임 여백은 폭 대비 비율(%)이며 캔버스 안에서 이미지를 줄여 그립니다.

## 변경 이력

- 2026-12-08 최초 제작·배포 (니치 웹앱 1호) — GitHub Pages 공개 배포, 14/14 브라우저 테스트 통과
- 2026-12-08 셀 `draggable` 누락 수정(끌어서 순서 변경), 컷별 노출·색온도 자동 정렬 추가, 모바일 프리셋 3열
- 2026-12-22 SEO 전수 재점검: 타이틀 235개를 60자 이내로 재작성(`tools/optimize_titles.py`), 메타 설명 130개 문장형 교체(`tools/fix_descriptions.py`), CTA 미리보기 이미지 231개 `loading="lazy"`(`tools/optimize_img_lazy.py`), 주 허브 3개 h1→h2 계층 수정, 딥 감사 도구 `tools/seo_deep_audit.py` + reports/ 추가
