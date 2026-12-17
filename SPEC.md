# Threads 스튜디오 — SPEC

버전: 2026-12 · 대상 파일: `index.html`, `app.py`

---

## 1. 한눈에 보기

| 항목 | 값 |
| --- | --- |
| 미니앱 이름 | **Threads 스튜디오** (`<title>`) |
| 대상 계정 | `@my_handle` (플레이스홀더 — 사용자 핸들로 바꿔 쓰세요) |
| 화면 성격 | 폰 세로 화면 기준의 **고정 5탭 프레임** 앱 |
| 데이터 | Flask + SQLite (`studio.db`) — 없으면 내장 샘플 스냅샷으로 동작 |
| 테마 | 6종 CSS 변수 세트 (`html[data-theme]`) |
| 글자 크기·폰트 | `--fs` 배율 4단계(100·115·130·145%) + OFL 폰트 5종 (`⚙️ 설정 → 🎨 꾸미기`) |
| 에이전트 연동 | `prompt:` 링크(피클) ↔ 클립보드 복사(직접 복사·일반 AI) |

---

## 2. 화면 구조

### 2.1 하단 탭바 (9개 페이지 · 1~5번은 바, 6번부터 ☰ 더보기)

`.tabs`는 `position: fixed`, 가로 **최대 640px**, 화면 하단 중앙. 페이지 순서는 `studio:tab_order`(9개 id 배열)가 정합니다 — **1~5번은 하단 바**, **6번부터는 ☰ 더보기** 시트 안, **더보기 버튼은 언제나 맨 끝 고정**. 순서는 **⚙️ 설정 → 🛠️ 기능 → ↕️ 하단 탭 순서**에서 `↑↓`로 바꾸면 그 자리에서 저장됩니다(맨 앞 탭이 앱을 열 때 첫 화면). 예전 5개·8개짜리 저장값은 빠진 탭을 기본 순서로 뒤에 채워 호환합니다.

| 기본 순서 | 라벨 | `data-tab` | 패널 id | 내용 |
| --- | --- | --- | --- | --- |
| 1 | ✨ 인사이트 | `insights` | `panel-insights` | 스레드 공식 인사이트 1안 |
| 2 | 🐣 내 글 | `myposts` | `panel-myposts` | 내가 쓴 글과 좋아요·리포스트 합계 |
| 3 | 📚 수집함 | `archive` | `panel-archive` | 저장·리포스트 글, 검색·정렬·주제 대분류 칩(2.4)·보관·기간 필터 |
| 4 | 📌 스크랩 | `scrap` | `panel-scrap` | 타깃 DB 수집함 — 📌 스크랩 글 / 🎯 타깃 DB 2탭 (7-1) |
| 5 | 📅 캘린더 | `calendar` | `panel-calendar` | 월간 수집 히트맵, 이 달 요약, 요일별 막대, 날짜별 목록 |
| 6 | 🌙 주간보고 | `reports` | `panel-reports` | 주간 보고 markdown + 스크랩 ⭐/💡 섹션 |
| 7 | ✍️ 글감메모 | `drafts` | `panel-drafts` | 글감 메모장·저장한 초안 |
| 8 | 🪄 추천 초안 | `ai-drafts` | `panel-ai-drafts` | 피클(에이전트)이 뽑은 초안 |
| 9 | 🛡️ 댓글 가드 | `guard` | `panel-guard` | 스팸 댓글 스캔·숨김+차단·가드 규칙 (7-2) |
| 끝 | ☰ 더보기 | `more` | — | 6번부터의 페이지를 `#moreMenu` 팝업으로 연결 |

바에 없는 탭을 열면 ☰ 더보기 버튼이 활성으로 표시됩니다(`paintTabActive`).

### 2.4 수집함 주제 대분류 칩 (8개 표준 + 폴백)

수집함의 글 주제(`topics`)는 **8개 대분류 + 폴백 1개** 이름만 씁니다. `전체 | 저장 | 리포 | ★` 세그 아래 `#catStrip`이 `.cat-chip[data-cat]` 버튼을 그리고, 칩마다 지금 조건에서의 건수(`.n`)가 붙습니다. 칩을 누르면 그 대분류 글만 남고, **같은 칩을 한 번 더 누르면 `전체`**로 돌아옵니다.

| 대분류 (칩) | 이모지 | 이 태그들이 들어갑니다 |
| --- | --- | --- |
| `AI·테크` | 🤖 | AI, AI·프롬프트, 클로드, 미니앱, 피클, 뮤즈, 테크, 프롬프트, 영상편집, 개발, 1인개발, 자동화, 깃허브, 노션, 도구, 디자인, 폰·기기 |
| `베트남·호치민` | 🇻🇳 | 베트남, 호치민, 호치민생활, 빈즈엉, 맛집, 카페, 디저트, 로컬 |
| `재테크·부동산` | 💰 | 재테크, 부동산, 경제, 금융, 연금, 노후, 전월세, 세금, 투자, 앱테크, 이사 |
| `보안·생활` | 🔒 | 보안, 건강, 생활, 정보정리, 꿀팁 |
| `쇼핑·리뷰` | 🛍️ | 쇼핑, 후기, 리뷰, 살림, 추천, 뷰티 |
| `콘텐츠·성장` | ✍️ | 스레드, 스레드 운영, 콘텐츠, 글쓰기, 마케팅, 브랜딩, 교육, 도서, 커리어, 창업, 비즈니스, 네트워킹 |
| `여행·사진` | ✈️ | 여행, 사진, 전시, 트렌드, 취미, 게임, 차량(VF3) |
| `시사·정치` | 📰 | 시사, 정치, 이슈, 사회, 미디어, 산업 |
| `일상·기타` (폴백) | 🗂 | 위 어디에도 안 맞는 글만 |

- 글 하나에 **1~2개**(대표 신호가 두 개일 때만 2개)를 붙입니다. `itemCats()`는 표준 이름만 받아들이고, 표준 이름이 없는 글(옛 태그·누락)은 `일상·기타`로 셉니다 — 그래서 어떤 글도 칩에서 사라지지 않습니다.
- 칩 건수는 **다른 필터(타입·보관·기간·검색)를 다 건 목록**에서 세므로, 화면에 보이는 결과와 항상 같습니다. 한 글이 두 대분류에 속할 수 있어 칩 건수의 합은 전체 건수보다 클 수 있습니다.
- 폴백 `일상·기타` 칩은 그 글이 있을 때만 나오고 **점선 테두리**입니다(`.cat-chip.cat-etc`). 나머지 8개는 건수가 0이어도 늘 보입니다.
- 모바일은 `.cat-strip` 한 줄 가로 스크롤 + 끝단 페이드(`.is-scroll`·`.is-left`·`.is-end`), **720px 이상은 `flex-wrap`**으로 한눈에 펼칩니다.
- 카드·상세 시트의 주제 배지도 같은 이모지를 붙입니다(`catBadge()` → `🤖 AI·테크`).

### 2.2 시트(모달)

| id | 역할 |
| --- | --- |
| `detailSheet` | 글 상세: 메타·통계·원문 본문·내 메모·보관/찜·원문 링크 |
| `settingsSheet` | ⚙️ 설정 — 🎨 꾸미기(글자 크기·폰트·테마) / 🛠️ 기능 / 📅 자동화 / 🐼 정보(스튜디오 정보·스튜디오 이름·로고 이미지 교체) 4탭 |
| `corrModalBackdrop` | 교정 스타일 선택 |
| `promptFallbackSheet` | 클립보드 복사가 막힌 환경에서 프롬프트를 직접 선택·복사 |
| `gdConfirmSheet` | 🛡️ 댓글 가드 — 선택한 스팸 댓글 확인 + `prompt:` 실행 링크 |
| `gdMemoSheet` | 🛡️ 댓글 가드 — 처리한 계정의 차단 해제 메모 |

### 2.3 인사이트 1안 구성 (스레드 공식 인사이트 중심형)

위에서 아래로:

1. **헤더** — 핸들 · 팔로워 수(`insFollowers`) · 증감률(`insFollowerDelta`) · 기간 라벨(`insRange`)
2. **서브스탯** — 모아둔 글 / 내 글 / ★ / 보고서 수
3. **KPI 4장** (`#insKpi`) — 조회수 · 조회한 사람 · 순 팔로워 · 반응 (각 값 + 증감)
4. **일별 조회수 추이** (`#insChart`) — 인라인 SVG 라인 차트, 피크 라벨, 기간 라벨
5. **조회한 사람 유형 · 골든타임** (`#insViewerType`, `#insGolden`)
   - 팔로워/비팔로워 비율 막대
   - 활동 많은 시간 TOP 3 (조회자·팔로워)
   - 인구통계 세그먼트(국가·도시·연령·성별) + 비율 막대
6. **독자 인기 관심사** (`#insInterests`) — 상위 2개는 `hot` 칩
7. **내 게시물 성과** (`#insPosts`) — 최신순/조회수순 정렬, 조회·좋아요·댓글·리포스트·공유
8. **업데이트 시각** (`#insUpdated`) — `insights.updated_at`

데이터가 없으면 각 블록이 "아직 없어요" 상태를 유지합니다(레이아웃 유지).

---

## 3. 테마 토큰 (6종)

`index.html` `<style>` 상단에 정의. 기본값은 `:root`(= `dark-lavender`). 선택 시 `html[data-theme="<id>"]`로 전환하고 `localStorage.ts_theme`에 저장합니다.

| 변수 | dark-lavender (기본) | dark-ocean | dark-rose | light-cream | light-sky | light-matcha |
| --- | --- | --- | --- | --- | --- | --- |
| `--bg` | #17162A | #0E1726 | #1D1322 | #FDF9F3 | #F4F8FD | #F4F8F4 |
| `--bg-2` | #1E1C36 | #142033 | #25192D | #F7EFE4 | #EAF2FB | #EBF3EB |
| `--surface` | #252342 | #182438 | #2D1E35 | #FFFFFF | #FFFFFF | #FFFFFF |
| `--surface-2` | #302E54 | #22324D | #3A2845 | #F8F2EA | #EEF5FC | #EFF6EF |
| `--border` | #484575 | #354B6E | #5B3D68 | #E2D5C8 | #C9D8EE | #C5DAC6 |
| `--shadow-col` | #100F1E | #070C14 | #110A14 | rgba(30,25,45,.14) | rgba(30,25,45,.14) | rgba(30,25,45,.14) |
| `--text` | #FFFDF8 | #F8FAFC | #FFF8FA | #2A2438 | #1E293B | #1F2E22 |
| `--text-muted` | #B8B4DA | #94A3B8 | #D0B4C8 | #7A6F8E | #64748B | #627866 |
| `--accent` | #CFA1FF | #6CE5E8 | #FFB3C6 | #8B5CF6 | #3B82F6 | #4F8A5B |
| `--accent-fg` | #18142C | #091522 | #24101D | #FFFFFF | #FFFFFF | #FFFFFF |
| `--mint` | #9AF2D8 | #A6F4C5 | #FFD166 | #E76F51 | #059669 | #C27803 |
| `--gold` | #FFD166 | #FFD166 | #FFE08A | #D97706 | #D97706 | #D97706 |
| `--pink` | #FF9EBB | #FF9EBB | #FF8FA3 | #EC4899 | #EC4899 | #E11D48 |
| `--pink-soft` | #3D2647 | #33223A | #472538 | #FCE7F3 | #FCE7F3 | #FFE4E6 |
| `--lav-soft` | #3B3063 | #1E3448 | #412945 | #EDE9FE | #DBEAFE | #DCFCE7 |
| `--lav-text` | #E2C6FF | #A5F3FC | #FFD6E0 | #6D28D9 | #1D4ED8 | #166534 |
| `color-scheme` | dark | dark | dark | light | light | light |

`THEMES` 배열(JS)이 설정 화면 카드의 이름·미리보기 색을 만듭니다. 테마 id를 추가·변경하면 CSS 블록과 배열을 **함께** 고쳐야 합니다.

---

## 3-1. 화면 글자 크기 · 폰트 (⚙️ 설정 → 🎨 꾸미기)

컴퓨터·태블릿처럼 넓은 화면에서 글자가 작게 보이는 문제를 풀기 위한 두 컨트롤입니다. 둘 다 **누르면 즉시 적용되고 `localStorage`에 저장**되며, `<head>`의 부트 스크립트(`window.STUDIO_LOOK_BOOT`)가 첫 화면 전에 값을 읽어 깜박임 없이 적용합니다.

### 3-1.1 글자 크기 (`studio:font_scale`)

| 값 | 칩 | `--fs` |
| --- | --- | --- |
| `100` (기본) | 기본 (11.5px 샘플) | 1 |
| `115` | 크게 | 1.15 |
| `130` | 아주 크게 | 1.3 |
| `145` | 최대 | 1.45 |

- 스타일시트의 **모든 `font-size`는 `calc(<px> * var(--fs))`** 형태입니다(예: `font-size: calc(13px * var(--fs))`). 그래서 `--fs` 하나로 본문·카드 제목·메타·KPI 수치·버튼 글자가 함께 커집니다.
- `html, body`의 기본 글자 크기도 같은 배율을 쓰므로, `font-size`를 지정하지 않고 상속받는 요소도 같이 커집니다. `rem`/`em`은 쓰지 않습니다.
- 좁은 고정 폭에 갇힌 요소 — 하단 5탭바(`.tab-btn`, `.tab-btn .te`), 글자 크기 칩(`.fs-chip`), 폰트 목록(`.font-opt`) — 는 `--fs-tight`(`min(--fs, 1.2)`)를 씁니다. 145%에서도 탭바·시트가 넘치지 않게 하기 위함입니다. JS가 `--fs-tight`도 인라인으로 함께 설정합니다.
- 글자 크기를 쓰는 CSS를 새로 추가할 때는 `px`를 그대로 쓰지 말고 `calc(<px> * var(--fs))`로 적어야 이 설정을 따릅니다. SVG 차트(`#insChart` 등)의 `<text font-size="10">` 속성은 고정 좌표계라 그대로 둡니다.
- 컨트롤: `#fontScaleRow` 안의 `.fs-chip[data-fs-pick="100|115|130|145"]`, 현재 값 표시 `#fontScaleTip`, 미리보기 `#fontScalePreview`.

### 3-1.2 폰트 (`studio:font_family`)

이름만 지정하면 피클 미니앱이 그 글꼴로 그려 줍니다(외부 요청·폰트 파일 없음). 다섯 종 모두 **SIL OFL(상업적 이용 가능)**.

| id (`studio:font_family`) | 이름 | 성격 | `--font-main` | `--font-title` |
| --- | --- | --- | --- | --- |
| `Pretendard` (기본) | 프리텐다드 | 깔끔한 고딕 | `'Pretendard', -apple-system, BlinkMacSystemFont, 'Malgun Gothic', sans-serif` | `'Jua', 'Pretendard', sans-serif` (기존 제목체 유지) |
| `Hahmlet` | 함렛 | 책·에세이 명조 | `'Hahmlet', 'Pretendard', serif` | `'Hahmlet', 'Jua', serif` |
| `Jua` | 주아 | 둥글고 부드러운 제목체 | `'Jua', 'Pretendard', sans-serif` | `'Jua', 'Pretendard', sans-serif` |
| `Gaegu` | 개구 | 편안한 손글씨 | `'Gaegu', 'Pretendard', cursive` | `'Gaegu', 'Jua', cursive` |
| `Galmuri11` | 갈무리11 | 도트·픽셀 | `'Galmuri11', 'Pretendard', monospace` | `'Galmuri11', 'Jua', monospace` |

- `body`는 `font-family: var(--font-main)`, `.title-font`(로고 옆 타이틀·시트 제목 등)은 `var(--font-title)`입니다. `font-family: inherit`을 쓰는 버튼·입력은 자동으로 따라옵니다.
- 숫자·코드용 `.mono`와 수집 URL 등 `JetBrains Mono` 고정폭 요소는 그대로 둡니다(표는 폰트 선택의 영향을 받지 않음).
- 목록은 JS `FONTS` 배열이 `#fontList`에 `.font-opt[data-font-pick]` 버튼으로 그립니다. 각 버튼의 `가나다 Aa` 견본은 그 폰트로 표시됩니다.
- 폰트 스택은 `<head>`의 `window.STUDIO_FONT_STACKS` 한 곳에만 정의되고, 부트 스크립트와 본문 스크립트가 함께 씁니다. 폰트를 추가하려면 이 객체와 `FONTS` 배열 두 곳에 넣으면 됩니다.

---

## 4. 반응형 규격

| 구간 | 폭 | 규칙 |
| --- | --- | --- |
| 모바일 | 360–430px | 1열 카드 스택. `@media (max-width: 430px)`에서 상단바 축소(로고 42px, 타이틀 14px). `.brand-title`은 두 줄 클램프(`-webkit-line-clamp: 2`)라 사용자가 바꾼 긴 스튜디오 이름도 상단바를 넘지 않고 `…`로 잘립니다 |
| 폴더블 펼침 · 태블릿 | 600–960px | 2열 반응형. `.kpi-grid`, `.ins-kpi-grid`가 `@media (min-width: 680px)`에서 4열. `#insChart`는 `@media (min-width: 760px)`에서 최대 620px |
| 데스크탑 | > 960px | `.app` **max-width: 960px, margin: 0 auto**. 좌측 사이드바형 레이아웃 금지 |

- `.tabs`는 어느 폭에서도 `max-width: 640px` 고정.
- 본문 하단 여백은 `calc(96px + env(safe-area-inset-bottom))`로 탭바와 홈 인디케이터를 비웁니다.
- 가로 스크롤 방지: `html, body { overflow-x: hidden }`, 가로 스크롤 영역의 부모에 `min-width: 0`.

---

## 5. 데이터 계약

### 5.1 `GET /api/load` 응답

```json
{
  "ok": true,
  "items": [ { "id": "...", "type": "저장|리포스트|내 글", "title": "...", "author": "...",
               "posted": "2026-12-07T10:00:00", "likes": 101, "reposts": 29,
               "topics": ["글쓰기"], "memo": "...", "link": "https://www.threads.com/@.../post/...",
               "content": "..." } ],
  "has_more": true,
  "total_items": 422,
  "item_limit": 30,
  "my_posts": [],
  "stats": { "total": 364, "saves": 106, "reposts": 131, "my_posts": 127,
             "topic_counts": { "글쓰기": 12 }, "top5": [ ... ] },
  "reports": [ { "id": "42f2f51f-...", "title": "2026-12-07 주간 보고", "edited": "2026-12-08" } ],
  "suggested_drafts": [ { "id": "...", "label": "초안 A", "title": "...", "text": "...",
                          "date": "2026-12-09", "source_report": "...", "topic": "..." } ],
  "synced_date": "2026-12-10 15:06",
  "gotchi": { "...": "판다고치 상태" },
  "insights": {
    "updated_at": "2026-12-10 15:06",
    "data": {
      "range": { "from": "2026-11-10", "to": "2026-12-09", "label": "최근 30일" },
      "followers_total": 5280,
      "followers_delta_pct": "+1.2%",
      "kpi": { "views": {"value": 18420, "delta": "+12%"},
               "viewers": {"value": 9640, "delta": "+8%"},
               "net_followers": {"value": 76, "delta": "+21%"},
               "reactions": {"value": 1246, "delta": "+5%"} },
      "daily_views": [ { "d": "2026-11-10", "v": 420 } ],
      "viewer_types": { "followers": {"value": 4210, "delta": "+3%"},
                        "non_followers": {"value": 5430, "delta": "+9%"} },
      "golden_hours": { "viewers": [ {"day": "화", "slot": "21–22시", "disp": "2.4배"} ],
                        "followers": [ ... ] },
      "demographics": { "country": [ {"name": "한국", "pct": 52} ],
                        "city": [...], "age": [...], "gender": [...] },
      "interests": [ { "name": "AI·테크", "value": 1240 } ],
      "posts": [ { "order": 0, "text": "...", "views": 1240, "likes": 96,
                   "comments": 8, "reposts": 11, "shares": 2, "link": "..." } ],
      "timezone_note": "내 시간대 기준"
    }
  }
}
```

### 5.2 정적 폴백

`api/load`가 없거나 실패하면(`state.pickleRuntime = false`):

1. `localStorage.studio:last_snapshot` (마지막 성공 응답의 경량본: items 40건, reports 10건, insights 원본)
2. 없으면 파일 내장 `buildSampleSnapshot()` (모든 항목 `[샘플]`, 가짜 지표)

을 `initFromData(data, { staticMode: true, source: 'cache'|'sample' })`로 그립니다. 상단 `#staticNotice`에 미리보기 안내를 표시합니다. 보고서는 `localStorage.studio:report_md:<id>` → 응답의 `report.markdown` 순서로 대체합니다.

---

## 6. SQLite 스키마

`DATA_DIR/studio.db`, `app.py:get_conn()`이 시작 시 생성. `PRAGMA` 없이 기본 설정.

```
kv(k TEXT PRIMARY KEY, v TEXT NOT NULL)
    items            → 수집 글 배열(JSON)
    reports          → 보고서 목록 [{id,title,edited}]
    suggested_drafts → 추천 초안 배열(JSON)
    synced_date      → "YYYY-MM-DD HH:MM"

reports(id TEXT PRIMARY KEY, title TEXT, url TEXT, edited TEXT, markdown TEXT)

item_details(id TEXT PRIMARY KEY, body TEXT)          -- 글 원문 본문

insights_snapshot(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT, updated_at TEXT)

gotchi_state(id INTEGER PRIMARY KEY CHECK(id=1),
    handle, followers, follower_delta_30d, gender,
    equipped_char, equipped_room, equipped_items, owned_items, owned_specials,
    earned_posts, spent_points, hunger, mood, clean, follower_history,
    item_layout)                                      -- 싱글턴 1행

gotchi_friends(handle TEXT PRIMARY KEY, nickname TEXT, note TEXT, created_at TEXT)

gotchi_gifts(id INTEGER PRIMARY KEY AUTOINCREMENT, to_handle, item_id,
    item_name, cost, message, created_at)

scrap_targets(id TEXT PRIMARY KEY, handle TEXT, nickname, category, memo,
    days TEXT('[]' JSON), time TEXT('HH:MM'), enabled INTEGER,
    created_at, updated_at)

scrap_posts(id TEXT PRIMARY KEY, target_handle TEXT, shortcode, url, text,
    posted_at, collected_at, likes, replies, reposts,
    tag TEXT('none'|'must'|'try'), weekly_included INTEGER,
    nickname, category,          -- 타깃이 지워져도 남는 스냅샷
    created_at, updated_at)

scrap_settings(k TEXT PRIMARY KEY, v TEXT)   -- weekly_auto_include, categories(JSON)

guard_items(id TEXT PRIMARY KEY,        -- 계정+글+댓글 해시 (g + sha1 14자리)
    handle, nick, post_title, post_date, post_url, comment,
    category TEXT('code'|'promo'|'link'|'other'), reason, rel, comment_time,
    status TEXT('pending'|'queued'|'done'|'whitelisted'), memo,
    created_at, updated_at, decided_at)

guard_rules(k TEXT PRIMARY KEY, v TEXT)  -- mode(review|auto), non_follower, no_interact,
                                         -- cycle(1h|3h|2d|manual), handle, scanned_posts,
                                         -- last_scan_at, last_request_at, range_label, seeded

guard_keywords(word TEXT PRIMARY KEY, created_at TEXT)
guard_whitelist(handle TEXT PRIMARY KEY, nick TEXT, created_at TEXT)
```

`kv.items`는 `link`(없으면 `id`)를 키로 `upsert`합니다. `insights_snapshot.payload`는 인사이트 `data` 객체 그대로이며, 저장 시 게시물 지표를 `kv.items`의 `내 글`에 반영합니다(좋아요·리포스트만).

---

## 7. API 명세

| Method | Path | 입력 | 응답 |
| --- | --- | --- | --- |
| GET | `/api/load` | — | 5.1 형태. `items`는 30건까지(응답 64KB 이하), `has_more`·`total_items` 표시. `my_posts`는 빈 배열이며 페이지가 전체 목록에서 다시 만든다 |
| GET | `/api/items` | `?offset=`(기본 0) `?limit=`(기본·최대 150) | `{ok, items, total, offset, limit, count, has_more, next_offset, synced_date}` 한 페이지 (응답 192KB 이하). 페이지가 열린 뒤 전체 목록을 이걸로 모은다 |
| GET | `/api/links` | — | `{ok, total, links:[{id, link, type, posted}]}` |
| GET | `/api/report` | `?id=` | `{ok, report:{id,title,url,edited,markdown}}` · 없으면 404 |
| GET | `/api/item_detail` | `?id=` | `{ok, body}` |
| POST | `/api/upsert_items` | `{items:[...]}` | `{ok, added, total, synced_date}` |
| POST | `/api/upsert_insights` | `{insights:{...}}` | 저장 + `sync_item_stats_from_insights` 결과(`matched`, `updated`, `changes`) |
| POST | `/api/sync_item_stats` | `{insights:{posts:[...]}}` | `{ok, matched, updated, changes}` |
| POST | `/api/upsert_report` | `{id, title, edited, markdown}` | `{ok, id, title}` |
| POST | `/api/upsert_drafts` | `{drafts:[...]}` | `{ok, added, total}` |
| POST | `/api/delete_draft` | `{id}` | `{ok, id, total}` |
| POST | `/api/gotchi/action` | `{action}` | 판다고치 상태 |
| POST | `/api/gotchi/gender` | `{gender}` | 판다고치 상태 |
| POST | `/api/gotchi/equip` | `{slot, id}` | 판다고치 상태 |
| POST | `/api/gotchi/gacha` | — | 뽑기 결과 + 상태 |
| POST | `/api/gotchi/buy` | `{id}` | 구매 결과 + 상태 |
| POST | `/api/gotchi/toggle` | `{id}` | 장비 on/off + 상태 |
| POST | `/api/gotchi/friend` | `{handle, nickname, note}` | 친구 목록 포함 상태 |
| POST | `/api/gotchi/gift` | `{to_handle, item_id, message}` | 선물 결과 + 상태 |
| POST | `/api/gotchi/layout` | `{layout}` | 저장된 배치 + 상태 |
| GET | `/api/scrap/load` | — | `{ok, targets[], settings{weekly_auto_include,categories[]}, categories[], counts, posts[20], total, has_more}`. `api/load`와 분리 |
| GET | `/api/scrap/posts` | `?page=1&limit=20&q=&handle=&category=&tag=` | `{ok, posts[], total, page, limit, has_more, next_page, counts, categories}` |
| POST | `/api/scrap/targets` | `{id?, handle, nickname, category, memo, days[], time, enabled}` | `{ok, target, targets[], categories[], counts}` · 중복 handle은 409 |
| DELETE | `/api/scrap/targets/<id>` | — | `{ok, deleted, targets[], categories[], counts}` |
| POST | `/api/scrap/posts` | `{posts:[{target_handle, shortcode?, url?, text, posted_at, collected_at, likes, replies, reposts, tag?}]}` | `{ok, added, updated, skipped, total, counts}` (shortcode 기준 upsert) |
| POST | `/api/scrap/posts/<id>/tag` | `{tag:"must"\|"try"\|"none", on?:bool}` | `{ok, id, tag, counts}` — 한 글에 태그 하나 |
| POST | `/api/scrap/settings` | `{weekly_auto_include?:bool, categories?:[...]}` | `{ok, settings, categories}` |
| GET | `/api/scrap/weekly` | — | `{ok, weekly_auto_include, must[], try[], must_total, try_total}` |
| GET | `/api/guard/load` | — | 🛡️ 댓글 가드 전체: `{ok, rules, keywords[], whitelist[], counts{pending,queued,done,whitelisted,waiting}, pending[80], done[40], meta{last_scan_at,last_request_at,scanned_posts,range_label}}`. `api/load`와 분리 |
| POST | `/api/guard/upsert` | `{items:[{handle,nick,comment,post_title?,post_date?,post_url?,category?,reason?,rel?,comment_time?}], scanned_posts?, range_label?, scan_requested?}` | `{ok, added, skipped, ...load}` — 같은 계정·글·댓글은 한 번만. 예외 계정은 건너뜀. `scan_requested:true`는 요청 시각만 기록 |
| POST | `/api/guard/decide` | `{action:"queue"\|"done"\|"pending"\|"whitelist"\|"memo", ids:[...], memo?}` | `{ok, ...load}` — queue=숨김+차단 요청, done=에이전트 실행 완료, pending=요청 취소, whitelist=예외 등록, memo=차단 해제 메모 |
| POST | `/api/guard/rules` | `{mode?, non_follower?, no_interact?, cycle?, keyword_add?, keyword_remove?, whitelist_add?, whitelist_remove?}` | `{ok, ...load}` — 규칙·키워드·예외 계정을 DB에 영구 저장 |

---

## 7-1. 📌 스크랩 화면 (목업 확정안 → 실제 DB)

확정 목업의 화면을 클래스 접두어 `scr-`로 옮겨 붙였습니다(테마 변수·`--fs` 그대로 사용).

- **📌 스크랩 글**: 검색창(서버 검색) · `🎯 계정: 전체 ▾` 피커(주제별 묶음·검색) · 주제 스트립(가로 1줄 + 넘침 페이드) · 태그 칩(전체/⭐ 필독/💡 해볼 것) · AND 교차 필터 · 글 카드(닉네임·@아이디·주제 뱃지·태그 버튼·좋아요/댓글/리포스트·원문 ↗) · 더 보기(20건 단위)
- **🎯 타깃 DB**: 주간보고 자동 반영 스위치 · 타깃 검색 + `+ 새 타깃`(페이지를 밀지 않는 정중앙 모달) · 카테고리 칩 · 2열(760px+ 3열) 블럭 카드(닉네임·@아이디·ON/OFF·요약줄·카테고리 뱃지·한 줄 코멘트)
- **⚡ 지금 수집**(`#scrNowCollect`, `.scr-topbar`): 스크랩 글 / 타깃 DB 두 패널 **공통 상단 바**에서 화면 전환 세그 오른쪽에 붙은 주황 버튼 — `prompt:피클아 Threads 스튜디오 스크랩 타깃 DB에 켜져 있는 계정들 최신 글 지금 바로 스크랩해서 채워줘!`. 정해진 수집 주기를 기다리지 않고 켜져 있는 타깃 계정 글을 바로 모읍니다. 피클 앱 안에서는 피클에게 메시지(시트), 앱 밖·직접 복사 모드에서는 같은 문구가 클립보드로 복사됩니다(`a[href^="prompt:"]` 가로채기 로직 그대로). 좁은 화면(379px 이하)은 글자·여백을 줄이고, 넘치면 `flex-wrap`으로 버튼만 다음 줄로 내려갑니다.
- **정중앙 모달**(`.scr-sheet-backdrop` → `.scr-sheet-box`, 배경 딤드 · `✕`·취소·배경 클릭·ESC 닫기):
  - **➕ 새 타깃 추가**: 계정/스레드 링크 · 닉네임 · 카테고리 칩/직접 입력 · 한 줄 코멘트 · 수집 주기(아이폰 알람식) → 저장하면 `POST /api/scrap/targets`로 즉시 반영하고 모달이 닫힘. 페이지 본문은 밀리지 않습니다(아코디언 제거).
  - **🎯 타깃 설정**: 아이폰 알람 스타일 시간(오전/오후 + 시·분 ▲▼·직접 입력) · 요일 원형 토글 · 카테고리 칩/직접 입력 · 메모 · `📥 수집된 글 보기 →` · 삭제 확인
- **📊 주간보고 연동**: `weekly_auto_include`가 켜져 있으면 `panel-reports`의 `#scrScrapInReport`에 ⭐/💡 섹션이 그려집니다.
- 스크랩 글/타깃은 `scrap_posts` / `scrap_targets` **별도 표**라 타깃을 지워도 글은 남습니다(글에는 닉네임·카테고리 스냅샷).
- 카드의 **원문 ↗**는 `#staticLinkPool`의 `a[data-static-href]`를 슬롯(`.scr-src-slot[data-href]`)으로 옮겨 붙인 것입니다. 앵커가 없으면 화면이 **`🔗 링크 복사`** 버튼으로 대신합니다 → [8-1](#8-1-원문-보기-정적-링크-풀-staticlinkpool--수집스크랩-때마다-동기화-필수).

---

## 7-2. 🛡️ 댓글 가드 (목업 확정안 → 실제 DB)

확정 목업의 화면을 클래스 접두어 `gd-`로 옮겨 붙였습니다(테마 변수·`--fs`·`var(--fs-tight)` 그대로 사용, 앱의 `.sheet-backdrop` 시트 문법 재사용).

- **요약 카드**: 최근 스캔 기간 · 처리 모드 배지(탭하면 review↔auto) · KPI 3개(스캔한 내 글 / 의심 댓글 대기 / 누적 차단) · `🔍 지금 스캔 요청`(`prompt:` 링크) · 마지막 스캔 시각 · 요청만 하고 결과가 없으면 "피클이 채우면 여기에 바로 보여요".
- **확인 대기**: 위험 유형 필터(전체/추천인 코드/제품 홍보/링크·스팸) · 전체 선택 · 카드(체크박스·아바타·닉네임·@아이디·교류 관계 뱃지·위험 태그·원문 글·댓글+감지 키워드 `<mark>`·`🙈 숨김 + 차단`·`✓ 괜찮은 댓글`).
- **처리 완료**: 숨김/차단 pill · 사유 · 댓글 스니펫 · `📝 차단 해제 메모`.
- **가드 규칙**: 처리 모드(확인 후 일괄 / 조건부 자동) · 조건 스위치 2개 · 모니터링 주기 4종 · 감지 키워드(기본 9개, 추가/삭제) · 예외(화이트리스트) 계정.
- **실행 흐름**
  1. `🔍 지금 스캔 요청` → `prompt:피클아 스레드 내 최근 글 댓글 중에 비팔로워 홍보·추천인 코드 스팸 댓글 스캔해서 댓글 가드에 채워줘!` (동시에 `scan_requested` 기록)
  2. 에이전트가 스레드를 훑어 `POST /api/guard/upsert`로 `pending` 항목을 채운다
  3. 사용자가 고른 댓글의 `숨김 + 차단` → 확인 시트 → `POST /api/guard/decide {action:"queue"}` + `prompt:피클아 댓글 가드에서 내가 선택한 스팸 댓글 모두에게 숨기기 처리하고 차단해줘!`
  4. 에이전트가 실제로 숨김·차단한 뒤 `{action:"done"}`으로 처리 완료에 쌓는다
  5. `✓ 괜찮은 댓글`은 즉시 `whitelist`로 옮기고 그 계정을 예외 목록에 넣는다 (이후 스캔에서 자동 제외)
- 모드가 `auto`이면 에이전트는 스캔 결과를 바로 `done`으로 처리하고(기본 규칙: 감지 키워드 + 비팔로워) 기록만 남긴다. UI는 경고 문구로 이 사실을 알린다.

---

## 8. 에이전트 연동 (`prompt:` 링크와 복사 폴백)

- 버튼은 **정적 `<a href="prompt:...">`** 입니다. 피클 앱은 이 링크를 메시지 시트로 열어 줍니다.
- 한 페이지의 서로 다른 링크 주소는 **100개 이내**(넘으면 뒤쪽 앵커가 동작하지 않음). 그래서 세 프롬프트 풀은 각 7개입니다. 보고서 항목 버튼은 링크를 복제하지 않고 숨겨 둔 풀에서 옮겨 씁니다.
- 이 100개 한도는 **원문 링크 풀 `#staticLinkPool`(8-1)과 같은 예산**입니다 — 프롬프트 링크 31개 + 원문 앵커를 합해 100개를 넘기지 않습니다(원문 앵커 실질 상한 69개).
  - `#reportPromptPool` — `data-report-exec` 0~6 (주간보고 "내가 해보면 좋을 것")
  - `#agentPromptPool` — `data-agent-exec` 0~6 (주간보고 두 번째 섹션: 「내 AI 비서·자동화에 적용할 것」)
  - `#undecidedAnswerPool` — `data-undecided-exec` 0~6 (주간보고 "정하지 못한 것"에 대답하기)
  - `attachReportLinks()` / `releaseReportLinks()`가 슬롯과 풀 사이를 이동
- `studio:agent_mode`:
  | 값 | 보고서 버튼 라벨 | 두 번째 섹션 버튼 라벨 | 대답하기 라벨 | 동작 |
  | --- | --- | --- | --- | --- |
  | `pickle` (기본) | 🤖 피클에게 시키기 | 📝 프롬프트 만들어주기 | 💬 대답하기 | `prompt:` 링크 그대로 |
  | `code` | 📋 프롬프트 복사 | 📋 프롬프트 복사 | 💬 답 프롬프트 복사 | 클립보드 복사 + 토스트 |
- 피클 앱 밖(`api/load` 실패 → `state.pickleRuntime = false`)에서는 `agent_mode`가 `pickle`이어도 복사로 동작합니다.
- 복사 프롬프트는 `href`의 `prompt:` 이후 문자열에서 `피클아` 호칭을 떼고, 보고서 항목이면 `[주간보고: 제목] [항목] 본문`을 덧붙입니다.
- 복사 실패 시 `#promptFallbackSheet`에 프롬프트를 띄워 직접 선택·복사하게 합니다.

### 주간보고 섹션별 화면 처리

- **섹션 제목 인식**: `secIcon()`·`mdToHtml()`이 제목에 따라 아이콘과 버튼을 붙입니다 — `읽은 범위` 📊 · `글감` ✍️ · `해보면` 💡 · `AI 비서`/`자동화`/`에이전트`/`워크플로우` 🤖 · `정하지 못한` ❓ · `다음 회차` ⏭️.
- **「내가 해보면 좋을 것」 출처 배지**: 항목이 `[저장·리포]`처럼 시작하면 `📌 저장·리포`(보라), `[스크랩 · @계정]`처럼 시작하면 `🔖 스크랩 · @계정`(분홍) 배지로 바뀌고 본문에서 대괄호가 빠집니다(`splitSrcBadge()`). 배지 문구는 프롬프트에 넘기는 `data-item-text`에서도 제외됩니다.
- **「정하지 못한 것」 버튼**: 항목마다 💬 대답하기(`#undecidedAnswerPool` 앵커, `studio:selected_undecided` 저장)와 🗑️ 삭제하기(인라인 2단계 확인 → `removeUndecidedLine()`으로 그 줄만 제거·번호 재정렬 → `POST /api/upsert_report` → 화면 즉시 갱신). 백엔드가 없거나 샘플 보고서(`sample-…`)면 화면에서만 제거하고 안내 토스트를 띄웁니다.
- **「내가 해보면 좋을 것」 완료 표시**: 항목마다 `.report-exec-actions` 줄에 `🤖 피클에게 시키기`(풀 앵커)와 `☐ 완료 표시` 버튼(`.report-done-btn`, `data-report-done="<idx>"`)이 나란히 붙습니다. 누르면 `studio:report_done:<reportId>:<idx>`에 `{"done":true,"by":"user","at":"YYYY-MM-DD"}`를 저장하고 `<li>`에 `.report-item-done`(본문 `.report-item-text` 흐림 + 취소선)과 `✅ 내가 완료` 라벨로 바뀌며, 다시 누르면 그 키만 지우고 되돌립니다. 섹션 제목 오른쪽 `.report-done-badge`가 `2/5 완료`처럼 진행률을 보여 주고 토글 때마다 즉시 갱신됩니다(모두 완료 시 `.all`). `idx`는 그 보고서의 「해보면」 섹션 항목 순서(0부터)입니다.
  - **에이전트(피클)가 대신 표시할 때**: `mini-app state set <미니앱> "studio:report_done:<reportId>:<idx>" --value '{"done":true,"by":"pickle","at":"YYYY-MM-DD"}' --seen <marker>`로 넣으면 열려 있는 화면이 다시 그려지며 `✅ 피클 완료`(강조색)로 보입니다. `reportId`·`idx`는 `studio:selected_report_task`의 `reportId`와 `index - 1`에서 읽습니다.

---

## 8-1. 원문 보기 정적 링크 풀 (`#staticLinkPool`) — 설치·수집·스크랩 때마다 동기화 (필수)

**왜 필수인가** — 피클 미니앱은 **파일에 정적으로 적힌 `<a href>`만** 외부 브라우저로 열어 줍니다. 스크립트가 그리는 `<a>`는 눌러도 열리지 않고, 한 페이지 **서로 다른 링크 주소 100개**까지입니다. 그래서 이 앱은 숨은 풀 `#staticLinkPool`에 정적 앵커를 모아 두고, 화면을 그릴 때 필요한 자리로 **옮겨** 붙입니다. **DB에만 넣고 풀을 갱신하지 않으면 `원문 보기 ↗`는 죽은 버튼이 되고, `mini-app update`를 빼먹으면 화면에는 이전 링크가 그대로 남습니다.**

**DOM·연결 구조**

| 화면 | 슬롯 | 풀 앵커 | 붙이는 곳 |
| --- | --- | --- | --- |
| 수집함 `#archiveList` · 내 글 `#myPostsList` 카드 | `<span class="link-slot" data-link-slot="{id}">` | `<a class="link-btn" data-static-id="{id}">` | `attachStaticLinks()` |
| 스크랩 카드 | `<span class="scr-src-slot" data-href="{url}">` | `<a class="scr-src-link" data-static-href="{url}">` | `attachScrapLinks()` |
| 글 상세 시트 `#sheetLinkArea` | (슬롯 없이 직접) | `staticLinkMap[id]` | `openSheet()` |

- 수집함·내 글 앵커의 키는 **글 `id`**(카드의 `data-link-slot`과 같은 값), 스크랩 앵커의 키는 **주소**입니다. 주소는 `normHref()`로 `?`·`#`·끝 `/`를 떼고 소문자로 비교합니다.
- `#staticLinkPool`은 `display:none`이고, `setHtml()`이 그리는 영역의 앵커를 `releaseLinks()`로 **먼저 풀로 되돌린 뒤** 다시 그립니다. 그래서 앵커는 **복제하지 않고 이동**하며, 같은 주소 앵커를 두 개 두면 한도만 먹고 두 번째는 쓰이지 않습니다.
- **폴백(액은 없는 글)**: 풀에 앵커가 없으면 `copyLinkBtn()`이 **`🔗 링크 복사`**(`data-copy-url`)를 슬롯에 대신 붙이고, 카드에는 **`🔗 복사`**(`.copy-mini`), 시트에는 **`#sheetCopyUrlBtn` `🔗 주소 복사`** 가 있습니다. 사용자가 복사해 브라우저에 붙여넣으면 열립니다.
- `data-stop-sheet="1"`이 없으면 링크를 눌렀을 때 `[data-open-id]` 클릭 핸들러가 상세 시트까지 엽니다.
- 글의 `link`가 비어 있으면 카드에 슬롯 자체가 생기지 않습니다 — 수집할 때 `link`를 함께 저장해야 합니다.

**앵커 형식**

```html
<!-- 수집함·내 글: 글 id 기준 -->
<a class="link-btn" data-static-id="{id}" data-stop-sheet="1" href="https://www.threads.com/@{handle}/post/{shortcode}">원문 보기 ↗</a>
<!-- 스크랩: 주소 기준 -->
<a class="scr-src-link" data-static-href="{url}" data-stop-sheet="1" href="{url}">원문 ↗</a>
```

**필수 동기화 절차** (설치 직후 · 매 수집/스크랩 — 사용자 취향에 따라 빼는 항목이 아님)

1. 설치 직후 샘플 앵커 5개(`data-static-id="sample-11"`~`sample-14`, `data-static-href=".../@sample_account/post/sample-scrap-1"`)를 실제 주소로 교체합니다.
2. DB(`POST /api/upsert_items`·스크랩 저장)에 넣는 글의 최신 `https://www.threads.com/...` 주소를 `#staticLinkPool`에도 **같은 id·같은 주소**로 추가합니다(최신 글부터).
3. `mini-app update <미니앱> --file <index.html> --seen <marker>`를 실행합니다. 자동 수집·주간보고 스케줄 작업도 수집 뒤 이 단계를 밟습니다.

**한도** — 풀 앵커 **95개 이내**, 그리고 페이지 전체 서로 다른 주소 **100개 이내**. 이 템플릿은 프롬프트 링크(31개)를 쓰므로 **원문 앵커 실질 상한은 69개(권장 60~65)** 이고, 95개는 프롬프트 링크를 줄였을 때만 쓰는 절대 상한입니다. 초과하면 뒤쪽 앵커가 **조용히** 동작하지 않습니다(오류 없음). 확인:

```bash
grep -c 'class="link-btn" data-static-id=\|class="scr-src-link" data-static-href=' index.html   # 풀 앵커 수
grep -o 'href="[^"]*"' index.html | sort -u | wc -l                                          # 페이지 전체 서로 다른 주소
```

---

## 9. localStorage 키

| 키 | 설명 |
| --- | --- |
| `ts_theme` | 테마 id |
| `studio:agent_mode` | `pickle` / `code` |
| `studio:font_scale` | 화면 글자 크기 배율 (`100` / `115` / `130` / `145`, 없거나 이상값이면 `100`) |
| `studio:font_family` | 폰트 id (`Pretendard` / `Hahmlet` / `Jua` / `Gaegu` / `Galmuri11`, 없거나 모르는 값이면 `Pretendard`) |
| `studio:last_snapshot` | 정적 폴백용 경량 스냅샷 |
| `studio:report_md:<reportId>` | 보고서 markdown 캐시 |
| `studio:report_done:<reportId>:<idx>` | 「내가 해보면 좋을 것」 항목 완료 표시 `{"done":true,"by":"user"\|"pickle","at":"YYYY-MM-DD"}` (항목마다 키 하나 · 해제하면 그 키만 삭제 · `idx`는 0부터) |
| `studio:selected_report_task` | 마지막으로 누른 보고서 항목(보고서명·`reportId`·번호·본문) |
| `studio:selected_agent_task` | 마지막으로 누른 두 번째 섹션(「내 AI 비서·자동화에 적용할 것」) 항목 |
| `studio:selected_undecided` | 마지막으로 누른 "정하지 못한 것" 항목(보고서명·번호·본문) |
| `bm:<id>` / `archive:<id>` / `postmemo:<id>` / `draft:<id>` | 항목별 찜·보관·메모·초안 |
| `studio:custom_logo` | 사용자 로고(data URL) |
| `studio:title` | 사용자가 바꾼 스튜디오 제목 (30자까지 · 값이 없으면 기본 `내 Threads 스튜디오`) |
| `studio:report_schedule` | 주간보고 자동 생성 주기 설정 |
| `studio:auto_collect_enabled` | 자동 수집·주간보고 스위치 (`'true'` / `'false'`, 값이 없으면 켜짐) |

값은 항목마다 키 하나 원칙 — 목록 전체를 한 키에 몰아넣지 않습니다.

### 자동 수집 스위치 (`studio:auto_collect_enabled`)

- **⚙️ 설정 → 📅 자동화** 탭 맨 위의 **🔄 스레드 자동 수집 및 주간보고** 스위치(`#autoCollectToggle`)가 값을 저장합니다.
- 켜짐: `'true'` · 상태 문구 `활성화됨 · <주기> 자동 수집` · `#autoCollectCard`에 `.on`
- 꺼짐: `'false'` · 상태 문구 `비활성화됨 · 자동 수집 일시 중지` · 아래 주기 설정 블록(`#reportSchedBlock`)이 `.off`(`opacity: 0.55`)로 흐려지고 `.sched-off-note` 안내가 붙습니다.
- 값이 없으면 켜진 것으로 간주합니다(스위치를 한 번도 건드리지 않은 기존 사용자). `'false'`와 정확히 일치할 때만 꺼짐입니다.
- 주기 문구(`#reportSchedTip`)가 바뀔 때마다 `refreshAutoCollectStatus()`가 상태 문구를 다시 그립니다.
- 정기 수집 스케줄(사용자의 예약 작업 — 예: `scheduled-actions/<이름>/action.md`)은 실행 전에 미니앱 상태에서 `studio:auto_collect_enabled`를 확인하고(`mini-app state get <id> studio:auto_collect_enabled`), `'false'`면 자동 수집·주간보고·추천 초안을 만들지 않고 `[silent]`로 끝납니다. 스위치를 대신 켜지 않습니다.

---

## 10. 수집 경로 (에이전트용 메모)

- 스레드 공식 API에는 `/saved`, `/reposts` 조회가 없습니다.
- 브라우저로 아래를 열어 수집합니다.
  - `https://www.threads.com/@{handle}/saved`
  - `https://www.threads.com/@{handle}/reposts`
  - `https://www.threads.com/@{handle}/insights`
- 글은 `POST /api/upsert_items`, 인사이트는 `POST /api/upsert_insights`로 저장합니다. `type`은 `저장` / `리포스트` / `내 글` 중 하나입니다.
- `topics`는 위 [2.4](#24-수집함-주제-대분류-칩-8개-표준--폴백)의 8개 대분류(어디에도 안 맞을 때만 `일상·기타`) 중에서 1~2개만 넣습니다. 새 태그 이름을 만들지 마세요.
- 저장할 때 **`link`를 함께** 넣고, 같은 주소를 `#staticLinkPool`에도 반영한 뒤 `mini-app update`까지 마쳐야 카드의 **원문 보기 ↗**가 실제로 열립니다([8-1](#8-1-원문-보기-정적-링크-풀-staticlinkpool--수집스크랩-때마다-동기화-필수)).
