/* ==========================================================================
   2027 연말정산 환급액 & 절세 체크 계산기 — 사이트 설정
   --------------------------------------------------------------------------
   이 파일만 수정하면 사이트에 바로 반영됩니다. (빌드 과정 없음)

   1) 배포 주소
      - siteUrl: 배포 주소(https://koreansumilim.github.io/year-end-tax-calc/)를
        넣으면 canonical·og:url·og:image와 "결과 링크 복사"가 절대 주소로 바뀝니다.
        비워 두면 현재 접속 주소를 그대로 사용합니다.

   2) AI 부수익 1분 진단기 연결 배너 슬롯 — aiFinderBanner
      - enabled: true + url 입력 시 페이지 하단에 연결 배너가 표시됩니다.
      - 링크는 새 창(target="_blank", rel="noopener")으로 열립니다.
      - 2026-12-20 첫 배포부터 라이브 활성 (대표님 요청).

   3) 쿠팡 파트너스 배너 슬롯 — coupangMidBanner(중간) · coupangBanner(하단)
      - 2026-12-20 쿠팡 파트너스 단축 링크 연결로 라이브 활성 (대표님·1팀 전달).
      - coupangMidBanner — 입력 폼 바로 아래에 첫 로드부터 항상 노출되는 팁 카드
        (사이트 팔레트에 맞춘 네이티브 카드 · 카드 전체가 링크 · 아래에 조용한 쿠팡 파트너스 고지 문구).
      - coupangBanner — 페이지 하단에 노출되는 배너.
      - enabled: true + url 입력 시 노출되고, disclosure(공식 대가성 문구)가 함께 표시됩니다.
      - 링크는 새 창(target="_blank", rel="noopener sponsored")으로 열립니다.
      - 하단 두 배너(AI 진단기 · 쿠팡)는 같은 컨테이너 안에 위아래로 쌓여 표시됩니다(겹침 없음).

   4) 함께 보면 좋은 실전 가이드 — ebookGuide (2팀 임출판 전자책)
      - 결과 영역 아래(계산기 섹션 끝)에 사이트 팔레트의 에디터 가이드 카드로 노출됩니다.
      - 쿠팡 파트너스 슬롯과 분리된 자사 전자책 안내 카드이며, 링크는 새 창(target="_blank", rel="noopener")으로 엽니다.
      - enabled: true + url 입력 시 노출됩니다.

   5) 문의·수정
      - 계산 기준(세율·공제율·한도·기준일)은 app.js 상단 POLICY 객체에 모여 있습니다.
   ========================================================================== */

window.TAX_CALC_CONFIG = {
  siteName: '2027 연말정산 환급액 계산기',
  publisherName: '연말정산 계산기',

  /* 배포 주소. 비워 두면 현재 주소 사용 */
  siteUrl: 'https://koreansumilim.github.io/year-end-tax-calc/',

  /* AI 부수익 1분 진단기 연결 배너 슬롯 (2026-12-20 첫 배포부터 라이브 활성) */
  aiFinderBanner: {
    enabled: true,
    badge: 'N잡·연말정산 절세 다음 스텝',
    title: '본업 외 월 50만 원, 나에게 맞는 AI 부수익 루트 1분 진단',
    description: '환급받은 세금과 퇴근 후 남는 1시간, 어떻게 굴릴지 막막하다면 — 얼굴·인스타 공개 없이 집에서 시작할 수 있는 AI 부수익 유형을 6문항 1분 진단으로 확인해 보세요.',
    bullets: [],
    priceLabel: '',
    priceNote: '',
    note: '무료 · 회원가입 없음 · 답변은 브라우저에만 저장',
    ctaLabel: '1분 무료 진단 해보기',
    url: 'https://koreansumilim.github.io/ai-income-finder/',
    rel: 'noopener'
  },

  /* 함께 보면 좋은 실전 가이드 — 2팀 임출판(@limsumi71) 크몽 전자책 (결과 영역 아래 · 카드형 에디터 가이드) */
  ebookGuide: {
    enabled: true,
    kicker: '함께 보면 좋은 실전 가이드',
    title: '5060도 따라하는 2026 연말정산 환급 가이드',
    description: '계산기로 내 환급액을 가늠해 봤다면, 실제 홈택스 화면에 빨간 번호를 따라 누르며 간소화 PDF를 내려받는 안내서예요. 월세·안경·학원비처럼 간소화에 잘 안 뜨는 숨은 공제 7가지와 인쇄용 체크리스트도 담았어요.',
    points: ['실제 홈택스 화면 순서', '숨은 공제 7가지', '인쇄용 체크리스트'],
    price: '10,000원',
    priceNote: '크몽 전자책 · PDF · 구매 즉시 자동 발송',
    ctaLabel: '가이드 살펴보기',
    url: 'https://kmong.com/gig/918787',
    rel: 'noopener',
    coverKicker: 'PDF 전자책',
    coverTitle: '2026 연말정산 환급 가이드',
    coverAuthor: '따라하기생활백서'
  },

  /* 쿠팡 파트너스 중간 추천 카드 (입력 폼 바로 아래 · 첫 로드부터 항상 노출 · 네이티브 팁 카드) */
  coupangMidBanner: {
    enabled: true,
    kicker: '💡 연말정산 준비하며 같이 보기',
    title: '2027년 가계부, 한 권으로 지출 정리부터 시작해 보세요',
    description: '인디고 2027 기본 날짜형 1년 가계부 (아이보리) — 카드 사용액·의료비처럼 연말정산에 쓰는 항목을 한눈에 모아 보기 좋아요.',
    ctaLabel: '가계부 살펴보기',
    url: 'https://link.coupang.com/a/jCZvX2IVjM?subid=webtool',
    disclosure: '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'
  },

  /* 쿠팡 파트너스 하단 배너 슬롯 (페이지 하단 · 2026-12-20 라이브 활성 · 공식 대가성 문구 포함) */
  coupangBanner: {
    enabled: true,
    badge: '쿠팡 파트너스',
    title: '2026년 귀속 연말정산, 실무 기준으로 꼼꼼히 확인하기',
    description: '2026년 귀속 핵심 연말정산실무 (삼일인포마인) — 개정 세법과 실무 사례를 담은 연말정산 참고서',
    imageUrl: '',
    ctaLabel: '쿠팡에서 보기',
    url: 'https://link.coupang.com/a/jCZx1RdDwa?subid=webtool',
    disclosure: '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'
  }
};
