/* ==========================================================================
   2027 연말정산 환급액 & 절세 체크 계산기 — 계산 로직 + UI
   --------------------------------------------------------------------------
   기준일: 2026-12-20 / 2026년 귀속 (2027년 1~2월 연말정산)
   - 소득세법(2026.1.1. 시행, 법률 제21221호) §47·§50·§52·§55·§59·§59의2·§59의3·§59의4
     · §59의2 자녀세액공제 연령: 법률 제21548호(2026.4.21.) 부칙 §2 → 2026년 귀속 9세 이상
   - 조세특례제한법 §126의2 (신용카드 등 소득공제, 2026.1.1. 이후 사용분 자녀 수별 한도)
     · §95의2 (월세액 세액공제, 2026년 귀속 한도 1,000만 원)
   - 소득세법 시행령 별표 2 (근로소득 간이세액표, 2026.2.27. 개정 · 2026.3.1. 이후 원천징수분)
   - 2026년 4대보험 요율: 국민연금 9.5%(근로자 4.75%) · 건강보험 7.19%(근로자 3.595%)
     · 장기요양 건강보험료의 0.9448/7.19 · 고용보험 근로자 0.9%
   ※ 2026.12.2. 국회를 통과한 개정안(월세 한도 1,400만 원, 부양가족 소득요건 300만 원,
     대중교통 40% 폐지 등)은 2027.1.1. 시행 → 2027년 귀속(2028년 초 연말정산)부터 적용.
     이 계산기는 2026년 귀속 현행 기준만 계산합니다.
   ========================================================================== */
(function () {
  'use strict';

  /* ------------------------------------------------------------------ *
   *  POLICY — 기준 데이터 (금액 단위: 원)
   * ------------------------------------------------------------------ */
  var POLICY = {
    standardDate: '2026-12-20',
    taxYear: 2026,
    nextSettlement: '2027년 1~2월',

    /* 근로소득공제 (소득세법 §47) */
    earned: {
      cap: 20000000,
      brackets: [
        { upTo: 5000000, base: 0, rate: 0.70 },
        { upTo: 15000000, base: 3500000, rate: 0.40 },
        { upTo: 45000000, base: 7500000, rate: 0.15 },
        { upTo: 100000000, base: 12000000, rate: 0.05 },
        { upTo: Infinity, base: 14750000, rate: 0.02 }
      ]
    },

    /* 인적공제 (소득세법 §50) — 2026년 귀속: 1명당 150만 원 */
    basicPerPerson: 1500000,

    /* 2026년 4대보험 근로자 부담 (월 급여 기준 추정) */
    insurance: {
      pensionRate: 0.0475,
      pensionCapH1: 6370000, // 2026.1~6 기준소득월액 상한
      pensionCapH2: 6590000, // 2026.7~2027.6 기준소득월액 상한
      healthRate: 0.03595,
      ltcRatio: 0.9448 / 7.19, // 장기요양보험료 = 건강보험료 × 13.14%
      employRate: 0.009
    },

    /* 신용카드 등 사용금액 소득공제 (조세특례제한법 §126의2, 2026년 사용분) */
    card: {
      thresholdRate: 0.25,
      rateCredit: 0.15,
      rateDebit: 0.30,
      rateTraditional: 0.40,
      rateTransit: 0.40,
      rateCulture: 0.30,
      lowSalary: 70000000,
      baseLimitLow: 3000000,
      baseLimitHigh: 2500000,
      childAddLow: { one: 500000, two: 1000000 },
      childAddHigh: { one: 250000, two: 500000 },
      addLimitLow: 3000000,
      addLimitHigh: 2000000
    },

    /* 월세액 세액공제 (조세특례제한법 §95의2, 2026년 귀속) */
    rent: {
      maxSalary: 80000000,
      lowSalary: 55000000,
      rateLow: 0.17,
      rateHigh: 0.15,
      limit: 10000000
    },

    /* 주택임차차입금(전세대출) 원리금 상환액 소득공제 (소득세법 §52④) */
    jeonse: {
      rate: 0.40,
      limit: 4000000
    },

    /* 연금계좌 세액공제 (소득세법 §59의3) */
    pension: {
      savingsLimit: 6000000,
      totalLimit: 9000000,
      lowSalary: 55000000,
      rateLow: 0.15,
      rateHigh: 0.12
    },

    /* 기본세율 (소득세법 §55) */
    brackets: [
      { upTo: 14000000, rate: 0.06, deduction: 0, label: '6%' },
      { upTo: 50000000, rate: 0.15, deduction: 1260000, label: '15%' },
      { upTo: 88000000, rate: 0.24, deduction: 5760000, label: '24%' },
      { upTo: 150000000, rate: 0.35, deduction: 15440000, label: '35%' },
      { upTo: 300000000, rate: 0.38, deduction: 19940000, label: '38%' },
      { upTo: 500000000, rate: 0.40, deduction: 25940000, label: '40%' },
      { upTo: 1000000000, rate: 0.42, deduction: 35940000, label: '42%' },
      { upTo: Infinity, rate: 0.45, deduction: 65940000, label: '45%' }
    ],

    /* 근로소득세액공제 (소득세법 §59) */
    earnedCredit: {
      threshold: 1300000,
      lowRate: 0.55,
      highBase: 715000,
      highRate: 0.30,
      limitLow: 740000,
      limitHigh: 660000,
      limitMid: 500000,
      limitTop: 200000
    },

    /* 자녀세액공제 (소득세법 §59의2, 2026년 귀속 9세 이상 20세 이하) */
    childCredit: {
      one: 250000,
      two: 550000,
      extraPerChild: 400000
    },

    /* 지방소득세 (소득세의 10%) */
    localRate: 0.10,

    /* 소득공제 종합한도 (조세특례제한법 §132의2) */
    totalDeductionCap: 25000000,

    /* 근로소득 간이세액표 (소득세법 시행령 별표 2, 2026.2.27. 개정) */
    withholding: {
      bandStart: 770000,
      pensionRate: 0.045,
      pensionCap: 4490000,
      creditThreshold: 500000,
      creditLowRate: 0.55,
      creditHighBase: 275000,
      creditHighRate: 0.30,
      creditCapLow: 660000,
      creditCapMid: 630000,
      creditCapHigh: 500000,
      childMonthlyOne: 20830,
      childMonthlyTwo: 45830,
      childMonthlyExtra: 33330
    }
  };

  var DEFAULTS = {
    gross: 50000000,
    family: 3,
    children20: 1,
    children9: 1,
    credit: 12000000,
    debit: 4000000,
    traditional: 0,
    transit: 0,
    culture: 0,
    rent: 4800000,
    jeonse: 0,
    pensionSavings: 4000000,
    irp: 0,
    otherCredit: 0,
    prepaidMode: 'estimate',
    prepaidManual: 0
  };

  /* ------------------------------------------------------------------ *
   *  유틸
   * ------------------------------------------------------------------ */
  function clampInt(v, min, max) {
    v = Math.round(Number(v));
    if (!isFinite(v)) return min;
    return Math.max(min, Math.min(max, v));
  }

  function won(v) {
    v = Math.round(Number(v) || 0);
    return v;
  }

  function trunc10(v) {
    return Math.floor((Number(v) || 0) / 10) * 10;
  }

  function trunc100(v) {
    return Math.floor((Number(v) || 0) / 100) * 100;
  }

  function fmtWon(v) {
    var n = Math.round(Number(v) || 0);
    return n.toLocaleString('ko-KR') + '원';
  }

  function fmtSigned(v) {
    var n = Math.round(Number(v) || 0);
    var s = Math.abs(n).toLocaleString('ko-KR') + '원';
    return n > 0 ? '+' + s : (n < 0 ? '-' + s : '0원');
  }

  function fmtMan(v) {
    var man = (Number(v) || 0) / 10000;
    var isInt = Math.abs(man - Math.round(man)) < 1e-9;
    return man.toLocaleString('ko-KR', { maximumFractionDigits: 2 }) + '만';
  }

  function fmtManWon(v) {
    return fmtMan(v) + '원';
  }

  function escapeHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  /* ------------------------------------------------------------------ *
   *  입력 정규화
   * ------------------------------------------------------------------ */
  function normalizeInput(raw) {
    raw = raw || {};
    var gross = Math.max(0, won(raw.gross));
    var family = clampInt(raw.family == null ? 1 : raw.family, 1, 11);
    var children20 = clampInt(raw.children20 == null ? 0 : raw.children20, 0, 10);
    var children9 = clampInt(raw.children9 == null ? 0 : raw.children9, 0, 10);
    if (children9 > children20) children9 = children20;
    if (children20 > family - 1) children20 = Math.max(0, family - 1);
    if (children9 > children20) children9 = children20;
    var num = function (v) { return Math.max(0, won(v)); };
    var mode = raw.prepaidMode === 'manual' ? 'manual' : 'estimate';
    return {
      gross: gross,
      family: family,
      children20: children20,
      children9: children9,
      credit: num(raw.credit),
      debit: num(raw.debit),
      traditional: num(raw.traditional),
      transit: num(raw.transit),
      culture: num(raw.culture),
      rent: num(raw.rent),
      jeonse: num(raw.jeonse),
      pensionSavings: num(raw.pensionSavings),
      irp: num(raw.irp),
      otherCredit: num(raw.otherCredit),
      prepaidMode: mode,
      prepaidManual: num(raw.prepaidManual)
    };
  }

  /* ------------------------------------------------------------------ *
   *  계산 로직
   * ------------------------------------------------------------------ */

  /* 근로소득공제 (소득세법 §47) */
  function earnedIncomeDeduction(gross) {
    if (gross <= 0) return 0;
    var br = POLICY.earned.brackets;
    var amt = 0;
    for (var i = 0; i < br.length; i++) {
      if (gross <= br[i].upTo) { amt = br[i].base + (gross - (i === 0 ? 0 : br[i - 1].upTo)) * br[i].rate; break; }
      if (i === br.length - 1) amt = br[i].base + (gross - br[i - 1].upTo) * br[i].rate;
    }
    return Math.min(POLICY.earned.cap, Math.floor(amt));
  }

  /* 기본세율 적용 (소득세법 §55) */
  function applyBasicRate(taxable) {
    if (taxable <= 0) return { tax: 0, rate: 0, label: '0%', deduction: 0 };
    var br = POLICY.brackets;
    for (var i = 0; i < br.length; i++) {
      if (taxable <= br[i].upTo) {
        var tax = Math.floor(taxable * br[i].rate - br[i].deduction);
        return { tax: Math.max(0, tax), rate: br[i].rate, label: br[i].label, deduction: br[i].deduction };
      }
    }
    return { tax: 0, rate: 0, label: '0%', deduction: 0 };
  }

  /* 근로소득세액공제 한도 (소득세법 §59②) */
  function earnedCreditLimit(gross) {
    var c = POLICY.earnedCredit;
    if (gross <= 33000000) return c.limitLow;
    if (gross <= 70000000) return Math.max(c.limitHigh, Math.floor(c.limitLow - (gross - 33000000) * 0.008));
    if (gross <= 120000000) return Math.max(c.limitMid, Math.floor(c.limitHigh - (gross - 70000000) * 0.5));
    return Math.max(c.limitTop, Math.floor(c.limitMid - (gross - 120000000) * 0.5));
  }

  /* 신용카드 등 사용금액 소득공제 (조세특례제한법 §126의2, 2026년 사용분) */
  function calcCardDeduction(input) {
    var gross = input.gross;
    var c = POLICY.card;
    var low = gross <= c.lowSalary;
    var credit = input.credit;
    var debit = input.debit;
    var traditional = input.traditional;
    var transit = input.transit;
    var culture = low ? input.culture : 0; // 문화체육 30%는 총급여 7,000만 원 이하만
    var total = credit + debit + traditional + transit + culture;
    var threshold = Math.floor(gross * c.thresholdRate);
    var creditPart = Math.max(0, total - traditional - transit - debit - culture);
    var debitPart = debit;

    var baseLimit;
    if (low) {
      baseLimit = input.children20 >= 2 ? c.baseLimitLow + c.childAddLow.two
        : (input.children20 === 1 ? c.baseLimitLow + c.childAddLow.one : c.baseLimitLow);
    } else {
      baseLimit = input.children20 >= 2 ? c.baseLimitHigh + c.childAddHigh.two
        : (input.children20 === 1 ? c.baseLimitHigh + c.childAddHigh.one : c.baseLimitHigh);
    }
    var addLimit = low ? c.addLimitLow : c.addLimitHigh;

    var out = {
      lowSalary: low, total: total, threshold: threshold, creditPart: creditPart, debitPart: debitPart,
      culturePart: culture, traditional: traditional, transit: transit,
      baseLimit: baseLimit, addLimit: addLimit, addBasis: 0, raw: 0, deduction: 0,
      reachedBase: false
    };
    if (gross <= 0 || total <= threshold) return out;

    var minPart;
    var baseParts;
    if (low) {
      baseParts = creditPart * c.rateCredit + debitPart * c.rateDebit + culture * c.rateCulture
        + traditional * c.rateTraditional + transit * c.rateTransit;
      if (threshold <= creditPart) {
        minPart = threshold * c.rateCredit;
      } else if (threshold <= creditPart + debitPart + culture) {
        minPart = creditPart * c.rateCredit + (threshold - creditPart) * c.rateDebit;
      } else {
        minPart = creditPart * c.rateCredit + (debitPart + culture) * c.rateDebit
          + (threshold - creditPart - debitPart - culture) * c.rateTraditional;
      }
      out.addBasis = traditional * c.rateTraditional + transit * c.rateTransit + culture * c.rateCulture;
    } else {
      baseParts = creditPart * c.rateCredit + debitPart * c.rateDebit
        + traditional * c.rateTraditional + transit * c.rateTransit;
      if (threshold <= creditPart) {
        minPart = threshold * c.rateCredit;
      } else if (threshold <= creditPart + debitPart) {
        minPart = creditPart * c.rateCredit + (threshold - creditPart) * c.rateDebit;
      } else {
        minPart = creditPart * c.rateCredit + debitPart * c.rateDebit
          + (threshold - creditPart - debitPart) * c.rateTraditional;
      }
      out.addBasis = traditional * c.rateTraditional + transit * c.rateTransit;
    }
    baseParts = Math.floor(baseParts);
    minPart = Math.floor(minPart);
    var raw = Math.max(0, baseParts - minPart);
    out.raw = raw;
    out.reachedBase = raw >= baseLimit;
    var ded = Math.min(raw, baseLimit);
    if (raw > baseLimit) {
      ded += Math.min(raw - baseLimit, Math.min(Math.floor(out.addBasis), addLimit));
    }
    out.deduction = Math.floor(ded);
    return out;
  }

  /* 4대보험료 (2026년 요율 기준 월 급여 추정, 10원 미만 절사) */
  function calcSocialInsurance(gross) {
    var ins = POLICY.insurance;
    var monthly = Math.floor(gross / 12);
    var pensionH1 = trunc10(Math.min(monthly, ins.pensionCapH1) * ins.pensionRate);
    var pensionH2 = trunc10(Math.min(monthly, ins.pensionCapH2) * ins.pensionRate);
    var nationalPension = pensionH1 * 6 + pensionH2 * 6;
    var healthMonthly = trunc10(monthly * ins.healthRate);
    var ltcMonthly = trunc10(healthMonthly * ins.ltcRatio);
    var employMonthly = trunc10(monthly * ins.employRate);
    return {
      monthlySalary: monthly,
      nationalPension: nationalPension,
      health: healthMonthly * 12,
      ltc: ltcMonthly * 12,
      employ: employMonthly * 12,
      specialInsurance: (healthMonthly + ltcMonthly + employMonthly) * 12
    };
  }

  /* 근로소득 간이세액표(별표 2) 방식 기납부세액 추정 */
  function withholdingEstimate(gross, family, children) {
    var w = POLICY.withholding;
    var monthly = Math.floor(gross / 12);
    var out = {
      monthlySalary: monthly, bandMid: 0, annualGross: 0, earned: 0, basic: 0, pension: 0,
      special: 0, taxable: 0, calculated: 0, credit: 0, monthlyTax: 0, childMonthly: 0,
      monthlyLocal: 0, monthlyTotal: 0, annual: 0
    };
    if (monthly < w.bandStart) return out; // 77만 원 미만 = 원천징수 0

    /* 표의 월급여 구간 중간값 × 12 */
    var mid;
    if (monthly < 1500000) mid = Math.floor((monthly - 770000) / 5000) * 5000 + 770000 + 2500;
    else if (monthly < 3000000) mid = Math.floor((monthly - 1500000) / 10000) * 10000 + 1500000 + 5000;
    else if (monthly < 10000000) mid = Math.floor((monthly - 3000000) / 20000) * 20000 + 3000000 + 10000;
    else mid = monthly; // 1,000만 원 초과 구간은 추정(월 급여 × 12)
    out.bandMid = mid;
    var annual = mid * 12;
    out.annualGross = annual;

    out.earned = earnedIncomeDeduction(annual);
    out.basic = POLICY.basicPerPerson * family;
    out.pension = trunc10(Math.min(mid, w.pensionCap) * w.pensionRate) * 12;

    /* 별표 2 제1호 "특별소득공제 및 특별세액공제 중 일부" */
    var special;
    if (family <= 1) {
      if (annual <= 30000000) special = 3100000 + annual * 0.04;
      else if (annual <= 45000000) special = 3100000 + annual * 0.04 - (annual - 30000000) * 0.05;
      else if (annual <= 70000000) special = 3100000 + annual * 0.015;
      else if (annual <= 120000000) special = 3100000 + annual * 0.005;
      else special = 3100000 + annual * 0.005;
    } else if (family === 2) {
      if (annual <= 30000000) special = 3600000 + annual * 0.04;
      else if (annual <= 45000000) special = 3600000 + annual * 0.04 - (annual - 30000000) * 0.05;
      else if (annual <= 70000000) special = 3600000 + annual * 0.02;
      else if (annual <= 120000000) special = 3600000 + annual * 0.01;
      else special = 3600000 + annual * 0.01;
    } else {
      if (annual <= 30000000) special = 5000000 + annual * 0.07;
      else if (annual <= 45000000) special = 5000000 + annual * 0.07 - (annual - 30000000) * 0.05;
      else if (annual <= 70000000) special = 5000000 + annual * 0.05;
      else if (annual <= 120000000) special = 5000000 + annual * 0.03;
      else special = 5000000 + annual * 0.03;
      if (annual > 40000000) special += (annual - 40000000) * 0.04;
    }
    special = Math.floor(special);
    out.special = special;

    out.taxable = Math.max(0, annual - out.earned - out.basic - out.pension - special);
    out.calculated = applyBasicRate(out.taxable).tax;

    var creditCalc = out.calculated <= w.creditThreshold
      ? out.calculated * w.creditLowRate
      : w.creditHighBase + (out.calculated - w.creditThreshold) * w.creditHighRate;
    var cap = gross <= 55000000 ? w.creditCapLow : (gross <= 70000000 ? w.creditCapMid : w.creditCapHigh);
    out.credit = Math.min(Math.floor(creditCalc), cap);

    var annualTax = Math.max(0, out.calculated - out.credit);
    out.monthlyTax = Math.floor(annualTax / 12 / 10) * 10;

    if (children >= 3) out.childMonthly = w.childMonthlyTwo + w.childMonthlyExtra * (children - 2);
    else if (children === 2) out.childMonthly = w.childMonthlyTwo;
    else if (children === 1) out.childMonthly = w.childMonthlyOne;
    out.monthlyTax = Math.max(0, out.monthlyTax - out.childMonthly);
    out.monthlyLocal = Math.floor(out.monthlyTax * POLICY.localRate);
    out.monthlyTotal = out.monthlyTax + out.monthlyLocal;
    out.annual = out.monthlyTotal * 12;
    return out;
  }

  /* 절세 팁 계산 (재계산 시뮬레이션 포함) */
  function buildTips(input, r) {
    var tips = [];

    /* 1) 신용카드 → 체크카드·현금영수증 전환 */
    if (input.credit > 0 && input.gross > 0) {
      var shift = Math.min(1000000, input.credit);
      var alt = Object.assign({}, input, { credit: input.credit - shift, debit: input.debit + shift });
      var r2 = calculateCore(alt);
      var save = r.determined.total - r2.determined.total;
      var dedGain = r2.deductions.card - r.deductions.card;
      if (save > 0) {
        tips.push({
          key: 'cardSwitch',
          icon: 'card',
          title: '체크카드 비율 늘리면',
          text: '신용카드 ' + fmtMan(shift) + '원을 체크카드·현금영수증(30%)으로 바꾸면 소득공제 +' + fmtWon(dedGain) +
            ', 예상 세금 ' + fmtWon(save) + ' 절감',
          saving: save
        });
      } else if (dedGain === 0 && r.deductions.cardDetail.total <= r.deductions.cardDetail.threshold) {
        var need = r.deductions.cardDetail.threshold - r.deductions.cardDetail.total;
        if (need > 0) {
          tips.push({
            key: 'cardThreshold',
            icon: 'card',
            title: '카드 공제 문턱까지',
            text: '신용카드 등 사용액이 총급여 25% 문턱까지 ' + fmtWon(need) + ' 남았어요. 문턱을 넘는 금액부터 체크카드·현금영수증 30% 공제가 시작돼요.',
            saving: 0
          });
        }
      }
    }

    /* 2) 연금저축·IRP 여유 한도 */
    var p = POLICY.pension;
    var eligible = Math.min(Math.min(input.pensionSavings, p.savingsLimit) + input.irp, p.totalLimit);
    var remaining = Math.max(0, p.totalLimit - eligible);
    var pRate = input.gross <= p.lowSalary ? p.rateLow : p.rateHigh;
    if (remaining > 0 && input.gross > 0) {
      var extraNational = Math.floor(remaining * pRate);
      var extraTotal = extraNational + Math.floor(extraNational * POLICY.localRate);
      tips.push({
        key: 'pension',
        icon: 'pension',
        title: '연금저축·IRP 한도 ' + fmtMan(p.totalLimit) + '원 중 ' + fmtMan(remaining) + '원 남음',
        text: '더 납입하면 세액공제 ' + fmtWon(extraNational) + '(지방소득세 포함 ' + fmtWon(extraTotal) + ') — 공제율 ' +
          (pRate * 100).toFixed(0) + '%' + (input.gross <= p.lowSalary ? ' (총급여 5,500만 원 이하)' : ' (총급여 5,500만 원 초과)'),
        saving: extraTotal
      });
    }
    if (input.pensionSavings > p.savingsLimit && input.irp < p.totalLimit - p.savingsLimit) {
      tips.push({
        key: 'pensionSplit',
        icon: 'pension',
        title: '연금저축 초과분은 IRP로',
        text: '연금저축은 연 600만 원까지만 세액공제돼요. 600만 원을 넘는 납입액은 IRP·퇴직연금(합산 900만 원 한도)으로 옮기면 공제 대상이 될 수 있어요.',
        saving: 0
      });
    }

    /* 3) 월세 세액공제 */
    var rentP = POLICY.rent;
    if (input.rent > 0) {
      if (input.gross > rentP.maxSalary) {
        tips.push({
          key: 'rentLimit',
          icon: 'home',
          title: '월세 세액공제 대상 아님',
          text: '총급여 8,000만 원을 초과해 월세 세액공제 대상이 아니에요. (무주택 세대주·총급여 8,000만 원 이하 요건)',
          saving: 0
        });
      } else if (input.rent < rentP.limit) {
        var rentLeft = rentP.limit - input.rent;
        var rentRate = input.gross <= rentP.lowSalary ? rentP.rateLow : rentP.rateHigh;
        tips.push({
          key: 'rentRoom',
          icon: 'home',
          title: '월세 세액공제 한도 ' + fmtMan(rentLeft) + '원 남음',
          text: '월세액은 연 1,000만 원까지 ' + (rentRate * 100).toFixed(0) + '% 세액공제 — 남은 한도까지 낼 월세가 있다면 ' +
            fmtWon(Math.floor(rentLeft * rentRate)) + '만큼 더 공제받을 수 있어요.',
          saving: Math.floor(rentLeft * rentRate)
        });
      }
    } else if (input.gross > 0 && input.gross <= rentP.maxSalary) {
      tips.push({
        key: 'rentHint',
        icon: 'home',
        title: '무주택 세대주라면 월세 세액공제',
        text: '월세를 낸다면 연 1,000만 원까지 ' + (input.gross <= rentP.lowSalary ? '17%' : '15%') +
          ' 세액공제 대상이에요. 월세액을 입력해 보세요. (무주택 세대주, 전입신고 등 요건)',
        saving: 0
      });
    }

    /* 4) 전세대출 원리금 소득공제 */
    var j = POLICY.jeonse;
    if (input.jeonse > 0 && input.jeonse < j.limit / j.rate) {
      var jeonseDed = Math.min(Math.floor(input.jeonse * j.rate), j.limit);
      var jeonseLeft = j.limit - jeonseDed;
      tips.push({
        key: 'jeonseRoom',
        icon: 'home',
        title: '전세대출 소득공제 한도 ' + fmtMan(jeonseLeft) + '원 남음',
        text: '전세자금대출 원리금 상환액은 40% 소득공제(연 400만 원 한도, 주택청약저축 공제와 합산) — 한도까지 ' +
          fmtMan(Math.ceil(jeonseLeft / j.rate)) + '원 상환 여력이 있어요.',
        saving: 0
      });
    }

    /* 5) 자녀세액공제 안내 */
    if (input.children9 === 0 && input.children20 > 0) {
      tips.push({
        key: 'child',
        icon: 'child',
        title: '자녀세액공제 확인',
        text: '2026년 귀속 자녀세액공제는 9세 이상 20세 이하 자녀부터예요(2017년생 제외). 1명 25만 원, 2명 55만 원, 3명부터 1명당 40만 원 추가.',
        saving: 0
      });
    }

    /* 6) 세액공제가 산출세액을 넘는 경우 */
    if (r.credits.total > r.calculatedTax && r.calculatedTax > 0) {
      tips.push({
        key: 'creditCap',
        icon: 'info',
        title: '세액공제가 산출세액을 넘었어요',
        text: '세액공제 합계가 산출세액보다 커서 결정세액은 0원이에요. 남는 공제는 환급되지 않으니 연금저축 등 추가 납입은 내년도 납입으로 계획해 보세요.',
        saving: 0
      });
    }

    tips.sort(function (a, b) { return (b.saving || 0) - (a.saving || 0); });
    return tips.slice(0, 5);
  }

  /* 핵심 계산 (tips 제외) */
  function calculateCore(raw) {
    var input = normalizeInput(raw);
    var c = POLICY;
    var ins = calcSocialInsurance(input.gross);
    var earned = earnedIncomeDeduction(input.gross);
    var basic = c.basicPerPerson * input.family;
    var cardDetail = calcCardDeduction(input);
    var jeonseDed = Math.min(Math.floor(input.jeonse * c.jeonse.rate), c.jeonse.limit);

    /* 소득공제 종합한도(2,500만 원): 주택자금+신용카드 등 그 밖의 소득공제 합계가 초과하면 초과분을 과세표준에 합산 */
    var otherDed = cardDetail.deduction + jeonseDed;
    var addBack = Math.max(0, otherDed - c.totalDeductionCap);

    var totalIncomeDeduction = earned + basic + ins.nationalPension + ins.specialInsurance + otherDed;
    var taxableBase = Math.max(0, input.gross - earned - basic - ins.nationalPension - ins.specialInsurance - otherDed + addBack);

    var rated = applyBasicRate(taxableBase);
    var calculatedTax = rated.tax;

    /* 세액공제 */
    var ec = c.earnedCredit;
    var earnedCreditFormula = calculatedTax <= ec.threshold
      ? Math.floor(calculatedTax * ec.lowRate)
      : Math.floor(ec.highBase + (calculatedTax - ec.threshold) * ec.highRate);
    var earnedCreditLimitVal = earnedCreditLimit(input.gross);
    var earnedCredit = Math.min(earnedCreditFormula, earnedCreditLimitVal);

    var childCredit = 0;
    if (input.children9 === 1) childCredit = c.childCredit.one;
    else if (input.children9 === 2) childCredit = c.childCredit.two;
    else if (input.children9 >= 3) childCredit = c.childCredit.two + c.childCredit.extraPerChild * (input.children9 - 2);

    var pensionEligible = Math.min(Math.min(input.pensionSavings, c.pension.savingsLimit) + input.irp, c.pension.totalLimit);
    var pensionRate = input.gross <= c.pension.lowSalary ? c.pension.rateLow : c.pension.rateHigh;
    var pensionCredit = Math.floor(pensionEligible * pensionRate);

    var rentBase = 0, rentRate = 0, rentCredit = 0;
    if (input.gross <= c.rent.maxSalary && input.rent > 0) {
      rentBase = Math.min(input.rent, c.rent.limit);
      rentRate = input.gross <= c.rent.lowSalary ? c.rent.rateLow : c.rent.rateHigh;
      rentCredit = Math.floor(rentBase * rentRate);
    }

    var otherCredit = input.otherCredit;
    var creditTotal = earnedCredit + childCredit + pensionCredit + rentCredit + otherCredit;
    var usedCredit = Math.min(creditTotal, calculatedTax);
    var national = Math.max(0, calculatedTax - usedCredit);
    var local = Math.floor(national * c.localRate);
    var determinedTotal = national + local;

    var est = withholdingEstimate(input.gross, input.family, input.children9);
    var prepaidAmount = input.prepaidMode === 'manual' ? input.prepaidManual : est.annual;
    var diff = prepaidAmount - determinedTotal;

    var effectiveRate = input.gross > 0 ? (determinedTotal / input.gross * 100) : 0;

    /* 안내 문구 */
    var notices = [];
    if (input.prepaidMode === 'estimate') {
      notices.push({
        type: 'info',
        text: '기납부세액은 2026년 근로소득 간이세액표(별표 2) 방식으로 추정한 ' + fmtWon(est.annual) + '이에요. 실제 원천징수액·상여금·원천징수 비율(80·100·120%)에 따라 달라질 수 있어요.'
      });
    } else {
      notices.push({
        type: 'info',
        text: '기납부세액은 입력하신 ' + fmtWon(prepaidAmount) + '(소득세+지방소득세 합계)을 기준으로 계산했어요.'
      });
    }
    if (input.rent > 0 && input.gross > c.rent.maxSalary) {
      notices.push({ type: 'warn', text: '총급여 8,000만 원을 초과해 월세 세액공제 대상이 아니에요. (무주택 세대주·총급여 8,000만 원 이하 요건)' });
    }
    if (input.rent > c.rent.limit) {
      notices.push({ type: 'warn', text: '월세 세액공제 대상 월세액은 연 1,000만 원까지예요. 초과분 ' + fmtWon(input.rent - c.rent.limit) + '은 공제되지 않아요.' });
    }
    if (input.pensionSavings > c.pension.savingsLimit) {
      notices.push({ type: 'warn', text: '연금저축은 연 600만 원까지만 세액공제 대상이에요. 초과분은 IRP·퇴직연금(합산 900만 원 한도)으로 납입하세요.' });
    }
    if (Math.min(input.pensionSavings, c.pension.savingsLimit) + input.irp > c.pension.totalLimit) {
      notices.push({ type: 'warn', text: '연금계좌 세액공제 한도(연 900만 원)를 넘는 납입액은 공제되지 않아요.' });
    }
    if (input.jeonse > c.jeonse.limit / c.jeonse.rate) {
      notices.push({ type: 'info', text: '전세대출 원리금 소득공제는 40%·연 400만 원 한도까지예요(주택청약저축 공제와 합산).' });
    }
    if (input.credit + input.debit + input.traditional + input.transit + (input.gross <= c.card.lowSalary ? input.culture : 0) > 0
      && cardDetail.total <= cardDetail.threshold) {
      notices.push({ type: 'info', text: '신용카드 등 사용액이 총급여의 25%(' + fmtWon(cardDetail.threshold) + ') 이하라 카드 소득공제는 0원이에요.' });
    }
    if (diff === 0) {
      notices.push({ type: 'info', text: '기납부세액과 결정세액이 같아 환급·추가납부액이 0원이에요.' });
    }

    return {
      input: input,
      monthlySalary: ins.monthlySalary,
      deductions: {
        earned: earned,
        basic: basic,
        basicPersons: input.family,
        nationalPension: ins.nationalPension,
        health: ins.health,
        ltc: ins.ltc,
        employ: ins.employ,
        socialInsurance: ins.specialInsurance,
        card: cardDetail.deduction,
        cardDetail: cardDetail,
        jeonse: jeonseDed,
        total: totalIncomeDeduction,
        addBack: addBack
      },
      taxableBase: taxableBase,
      calculatedTax: calculatedTax,
      taxRate: rated.rate,
      taxRateLabel: rated.label,
      taxDeduction: rated.deduction,
      credits: {
        earned: earnedCredit,
        earnedLimit: earnedCreditLimitVal,
        earnedFormula: earnedCreditFormula,
        child: childCredit,
        pensionEligible: pensionEligible,
        pensionRate: pensionRate,
        pension: pensionCredit,
        rentBase: rentBase,
        rentRate: rentRate,
        rent: rentCredit,
        other: otherCredit,
        total: creditTotal,
        used: usedCredit
      },
      determined: { national: national, local: local, total: determinedTotal },
      prepaid: { mode: input.prepaidMode, amount: prepaidAmount, estimate: est },
      diff: diff,
      direction: diff > 0 ? 'refund' : (diff < 0 ? 'extra' : 'even'),
      effectiveRate: effectiveRate,
      notices: notices
    };
  }

  function calculate(raw, opts) {
    var r = calculateCore(raw);
    if (!opts || opts.tips !== false) {
      r.tips = buildTips(r.input, r);
    } else {
      r.tips = [];
    }
    return r;
  }

  /* ------------------------------------------------------------------ *
   *  공유 텍스트 / URL 파라미터
   * ------------------------------------------------------------------ */
  function paramsFromInput(input) {
    var sp = new URLSearchParams();
    sp.set('g', String(input.gross));
    sp.set('f', String(input.family));
    sp.set('c20', String(input.children20));
    sp.set('c9', String(input.children9));
    if (input.credit) sp.set('cr', String(input.credit));
    if (input.debit) sp.set('db', String(input.debit));
    if (input.traditional) sp.set('tr', String(input.traditional));
    if (input.transit) sp.set('ts', String(input.transit));
    if (input.culture) sp.set('cu', String(input.culture));
    if (input.rent) sp.set('rent', String(input.rent));
    if (input.jeonse) sp.set('je', String(input.jeonse));
    if (input.pensionSavings) sp.set('ps', String(input.pensionSavings));
    if (input.irp) sp.set('irp', String(input.irp));
    if (input.otherCredit) sp.set('oc', String(input.otherCredit));
    sp.set('pm', input.prepaidMode);
    if (input.prepaidMode === 'manual') sp.set('pre', String(input.prepaidManual));
    return sp;
  }

  function inputFromParams(search) {
    var sp = new URLSearchParams(search || '');
    if (!sp.has('g') && !sp.has('f')) return null;
    var out = {};
    var num = function (key, fb) {
      if (!sp.has(key)) return fb;
      var n = Number(String(sp.get(key)).replace(/[^0-9.-]/g, ''));
      return isFinite(n) ? n : fb;
    };
    out.gross = num('g', DEFAULTS.gross);
    out.family = num('f', DEFAULTS.family);
    out.children20 = num('c20', 0);
    out.children9 = num('c9', 0);
    out.credit = num('cr', 0);
    out.debit = num('db', 0);
    out.traditional = num('tr', 0);
    out.transit = num('ts', 0);
    out.culture = num('cu', 0);
    out.rent = num('rent', 0);
    out.jeonse = num('je', 0);
    out.pensionSavings = num('ps', 0);
    out.irp = num('irp', 0);
    out.otherCredit = num('oc', 0);
    out.prepaidMode = sp.get('pm') === 'manual' ? 'manual' : 'estimate';
    out.prepaidManual = num('pre', 0);
    return out;
  }

  function buildShareText(r, url) {
    var i = r.input;
    var lines = [];
    lines.push('[2027 연말정산(2026년 귀속) 모의계산]');
    lines.push('총급여 ' + fmtManWon(i.gross) + ' · 부양가족 ' + i.family + '명' + (i.children9 ? ' (자녀세액공제 대상 ' + i.children9 + '명)' : ''));
    if (r.direction === 'refund') lines.push('예상 환급액: ' + fmtWon(r.diff));
    else if (r.direction === 'extra') lines.push('예상 추가납부액: ' + fmtWon(-r.diff));
    else lines.push('예상 환급·납부액: 0원 (기납부 = 결정세액)');
    lines.push('- 결정세액: ' + fmtWon(r.determined.total) + ' (소득세 ' + fmtWon(r.determined.national) + ' + 지방소득세 ' + fmtWon(r.determined.local) + ')');
    lines.push('- 기납부세액: ' + fmtWon(r.prepaid.amount) + (r.prepaid.mode === 'estimate' ? ' (간이세액표 추정)' : ' (직접 입력)'));
    lines.push('- 과세표준: ' + fmtWon(r.taxableBase) + ' → 산출세액: ' + fmtWon(r.calculatedTax) + ' (' + r.taxRateLabel + ' 구간)');
    lines.push('- 소득공제: 근로소득 ' + fmtWon(r.deductions.earned) + ' · 인적 ' + fmtWon(r.deductions.basic) +
      ' · 국민연금 ' + fmtWon(r.deductions.nationalPension) + ' · 건강·고용보험 ' + fmtWon(r.deductions.socialInsurance) +
      ' · 신용카드 등 ' + fmtWon(r.deductions.card) + (r.deductions.jeonse ? ' · 전세대출 ' + fmtWon(r.deductions.jeonse) : ''));
    lines.push('- 세액공제: 근로소득 ' + fmtWon(r.credits.earned) + ' · 자녀 ' + fmtWon(r.credits.child) +
      ' · 연금계좌 ' + fmtWon(r.credits.pension) + ' · 월세 ' + fmtWon(r.credits.rent) +
      (r.credits.other ? ' · 기타 ' + fmtWon(r.credits.other) : ''));
    if (r.tips && r.tips.length) {
      lines.push('- 절세 팁: ' + r.tips[0].text);
    }
    lines.push('기준일 ' + POLICY.standardDate + ' · 국세청 2026년 귀속 기준');
    if (url) lines.push('내 조건으로 계산하기: ' + url);
    lines.push('#2027연말정산 #연말정산계산기 #환급액 #절세');
    return lines.join('\n');
  }

  /* ------------------------------------------------------------------ *
   *  UI
   * ------------------------------------------------------------------ */
  var CONFIG = window.TAX_CALC_CONFIG || {};
  var lastResult = null;

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  var toastTimer = null;
  function showToast(msg) {
    var t = $('#toast');
    if (!t) return;
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.hidden = true; }, 2800);
  }

  function fallbackCopy(text) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return ok;
    } catch (e) { return false; }
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return fallbackCopy(text); });
    }
    return Promise.resolve(fallbackCopy(text));
  }

  function siteBase() {
    var url = (CONFIG.siteUrl || '').trim();
    if (url) return url.replace(/\/?$/, '/');
    return location.origin + location.pathname;
  }

  function buildShareUrl() {
    var r = lastResult || calculate(readFormInput());
    var sp = paramsFromInput(r.input);
    return siteBase() + '?' + sp.toString();
  }

  function applySiteMeta() {
    var url = (CONFIG.siteUrl || '').trim();
    if (!url) return;
    var base = url.replace(/\/?$/, '/');
    var canon = document.querySelector('link[rel="canonical"]');
    if (canon) canon.setAttribute('href', base);
    var ogUrl = document.querySelector('meta[property="og:url"]');
    if (ogUrl) ogUrl.setAttribute('content', base);
    var ogImg = document.querySelector('meta[property="og:image"]');
    if (ogImg) ogImg.setAttribute('content', base + 'previews/og.png');
    var twImg = document.querySelector('meta[name="twitter:image"]');
    if (twImg) twImg.setAttribute('content', base + 'previews/og.png');
    $all('script[type="application/ld+json"]').forEach(function (s) {
      try {
        var data = JSON.parse(s.textContent);
        if (data && data['@type'] === 'WebApplication') {
          data.url = base;
          s.textContent = JSON.stringify(data);
        }
      } catch (e) { /* ignore */ }
    });
  }

  function renderSlots() {
    /* 함께 보면 좋은 실전 가이드 — 2팀 전자책 (결과 영역 아래 · 자사 전자책 안내 카드) */
    var eg = CONFIG.ebookGuide || {};
    var egSlot = document.getElementById('ebook-guide-slot');
    if (egSlot) {
      var egUrl = String(eg.url || '');
      if (eg.enabled && /^https?:\/\//.test(egUrl)) {
        egSlot.hidden = false;
        egSlot.setAttribute('data-slot-state', 'active');
        var egPoints = Array.isArray(eg.points) && eg.points.length
          ? '<ul class="book-guide-points" aria-label="핵심 구성">' + eg.points.map(function (pt) { return '<li>' + escapeHtml(pt) + '</li>'; }).join('') + '</ul>'
          : '';
        egSlot.innerHTML =
          '<article class="book-guide" id="ebook-guide-card" aria-labelledby="ebook-guide-title">' +
            '<div class="book-guide-cover" aria-hidden="true">' +
              (eg.coverKicker ? '<span class="book-guide-cover-kicker">' + escapeHtml(eg.coverKicker) + '</span>' : '') +
              '<strong class="book-guide-cover-title">' + escapeHtml(eg.coverTitle || eg.title || '') + '</strong>' +
              (eg.coverAuthor ? '<span class="book-guide-cover-author">' + escapeHtml(eg.coverAuthor) + '</span>' : '') +
            '</div>' +
            '<div class="book-guide-body">' +
              '<span class="book-guide-kicker">' + escapeHtml(eg.kicker || '함께 보면 좋은 실전 가이드') + '</span>' +
              '<h2 class="book-guide-title" id="ebook-guide-title">' + escapeHtml(eg.title || '') + '</h2>' +
              '<p class="book-guide-desc">' + escapeHtml(eg.description || '') + '</p>' +
              egPoints +
              '<div class="book-guide-foot">' +
                '<p class="book-guide-meta">' +
                  (eg.price ? '<strong class="book-guide-price">' + escapeHtml(eg.price) + '</strong>' : '') +
                  (eg.priceNote ? '<span class="book-guide-note">' + escapeHtml(eg.priceNote) + '</span>' : '') +
                '</p>' +
                '<a class="btn btn-primary" id="ebook-guide-cta" href="' + escapeHtml(egUrl) + '" target="_blank" rel="' + escapeHtml(eg.rel || 'noopener') + '">' +
                  escapeHtml(eg.ctaLabel || '살펴보기') +
                '</a>' +
              '</div>' +
            '</div>' +
          '</article>';
      } else {
        egSlot.hidden = true;
        egSlot.setAttribute('data-slot-state', 'off');
        egSlot.innerHTML = '';
      }
    }

    /* AI 부수익 1분 진단기 연결 배너 (aiFinderBanner) */
    var ai = CONFIG.aiFinderBanner || {};
    var aiSlot = document.getElementById('ai-finder-slot');
    if (aiSlot) {
      if (ai.enabled && ai.url) {
        aiSlot.hidden = false;
        aiSlot.setAttribute('data-slot-state', 'active');
        var bullets = Array.isArray(ai.bullets) && ai.bullets.length
          ? '<ul class="promo-bullets">' + ai.bullets.map(function (b) { return '<li>' + escapeHtml(b) + '</li>'; }).join('') + '</ul>'
          : '';
        aiSlot.innerHTML =
          '<aside class="promo-card promo-ai" id="ai-finder-card" aria-label="' + escapeHtml(ai.title || '연결 배너') + '">' +
            '<div class="promo-body">' +
              '<span class="promo-badge">' + escapeHtml(ai.badge || '추천') + '</span>' +
              '<h3 class="promo-title">' + escapeHtml(ai.title || '') + '</h3>' +
              '<p class="promo-desc">' + escapeHtml(ai.description || '') + '</p>' +
              bullets +
              (ai.note ? '<p class="promo-note">' + escapeHtml(ai.note) + '</p>' : '') +
            '</div>' +
            '<div class="promo-action">' +
              (ai.priceLabel ? '<p class="promo-price"><span>' + escapeHtml(ai.priceLabel) + '</span></p>' : '') +
              '<a class="btn btn-primary" id="ai-finder-cta" href="' + escapeHtml(ai.url) + '" target="_blank" rel="' + escapeHtml(ai.rel || 'noopener') + '">' +
                escapeHtml(ai.ctaLabel || '보러 가기') +
              '</a>' +
            '</div>' +
          '</aside>';
      } else {
        aiSlot.hidden = true;
        aiSlot.setAttribute('data-slot-state', 'off');
        aiSlot.innerHTML = '';
      }
    }

    /* 쿠팡 파트너스 배너 (coupangBanner · 기본 비활성) */
    var cp = CONFIG.coupangBanner || {};
    var cpSlot = document.getElementById('coupang-banner-slot');
    if (cpSlot) {
      if (cp.enabled && cp.url) {
        cpSlot.hidden = false;
        cpSlot.setAttribute('data-slot-state', 'active');
        cpSlot.innerHTML =
          '<aside class="promo-card promo-coupang" id="coupang-banner" aria-label="' + escapeHtml(cp.title || '쿠팡 파트너스 배너') + '">' +
            (cp.imageUrl ? '<img class="promo-image" src="' + escapeHtml(cp.imageUrl) + '" alt="" loading="lazy">' : '') +
            '<div class="promo-body">' +
              '<span class="promo-badge promo-badge-coupang">' + escapeHtml(cp.badge || '쿠팡 파트너스') + '</span>' +
              '<h3 class="promo-title">' + escapeHtml(cp.title || '') + '</h3>' +
              '<p class="promo-desc">' + escapeHtml(cp.description || '') + '</p>' +
              '<p class="promo-disclosure" id="coupang-disclosure">' + escapeHtml(cp.disclosure || '') + '</p>' +
            '</div>' +
            '<div class="promo-action">' +
              '<a class="btn btn-primary" id="coupang-cta" href="' + escapeHtml(cp.url) + '" target="_blank" rel="noopener sponsored" data-goatcounter-click="coupang:year-end-tax-calc-bottom">' +
                escapeHtml(cp.ctaLabel || '보러 가기') +
              '</a>' +
            '</div>' +
          '</aside>';
      } else {
        cpSlot.hidden = true;
        cpSlot.setAttribute('data-slot-state', 'off');
        cpSlot.innerHTML = '';
      }
    }

    /* 쿠팡 파트너스 중간 추천 카드 (결과 카드 바로 아래) */
    var cm = CONFIG.coupangMidBanner || {};
    var cmSlot = document.getElementById('coupang-mid-slot');
    if (cmSlot) {
      if (cm.enabled && cm.url) {
        cmSlot.hidden = false;
        cmSlot.setAttribute('data-slot-state', 'active');
        cmSlot.innerHTML =
          '<a class="tip-pick" id="coupang-mid-card" href="' + escapeHtml(cm.url) + '" target="_blank" rel="noopener sponsored" data-goatcounter-click="coupang:year-end-tax-calc-mid">' +
            (cm.kicker ? '<span class="tip-pick-kicker">' + escapeHtml(cm.kicker) + '</span>' : '') +
            '<span class="tip-pick-title">' + escapeHtml(cm.title || '') + '</span>' +
            '<span class="tip-pick-desc">' + escapeHtml(cm.description || '') + '</span>' +
            '<span class="tip-pick-more" id="coupang-mid-cta">' + escapeHtml(cm.ctaLabel || '자세히 보기') + ' <span aria-hidden="true">→</span></span>' +
            '<span class="tip-pick-foot"><span class="tip-pick-partner">쿠팡 파트너스</span><span id="coupang-mid-disclosure">' + escapeHtml(cm.disclosure || '') + '</span></span>' +
          '</a>';
      } else {
        cmSlot.hidden = true;
        cmSlot.setAttribute('data-slot-state', 'off');
        cmSlot.innerHTML = '';
      }
    }
  }

  /* ---------------------------- 폼 읽기/쓰기 ---------------------------- */
  function readFormInput() {
    var val = function (sel, fb) {
      var el = $(sel);
      if (!el) return fb;
      var n = Number(String(el.value).replace(/[^0-9.-]/g, ''));
      return isFinite(n) ? n : fb;
    };
    var modeEl = document.querySelector('input[name="prepaidMode"]:checked');
    return normalizeInput({
      gross: val('#gross', DEFAULTS.gross),
      family: val('#family', DEFAULTS.family),
      children20: val('#children20', DEFAULTS.children20),
      children9: val('#children9', DEFAULTS.children9),
      credit: val('#credit', 0),
      debit: val('#debit', 0),
      traditional: val('#traditional', 0),
      transit: val('#transit', 0),
      culture: val('#culture', 0),
      rent: val('#rent', 0),
      jeonse: val('#jeonse', 0),
      pensionSavings: val('#pension-savings', 0),
      irp: val('#irp', 0),
      otherCredit: val('#other-credit', 0),
      prepaidMode: modeEl ? modeEl.value : 'estimate',
      prepaidManual: val('#prepaid-amount', 0)
    });
  }

  function writeFormInput(input) {
    var setVal = function (sel, v) { var el = $(sel); if (el) el.value = (v == null ? '' : v); };
    setVal('#gross', input.gross);
    setVal('#family', input.family);
    setVal('#children20', input.children20);
    setVal('#children9', input.children9);
    setVal('#credit', input.credit);
    setVal('#debit', input.debit);
    setVal('#traditional', input.traditional);
    setVal('#transit', input.transit);
    setVal('#culture', input.culture);
    setVal('#rent', input.rent);
    setVal('#jeonse', input.jeonse);
    setVal('#pension-savings', input.pensionSavings);
    setVal('#irp', input.irp);
    setVal('#other-credit', input.otherCredit);
    setVal('#prepaid-amount', input.prepaidManual);
    var mode = input.prepaidMode === 'manual' ? 'manual' : 'estimate';
    var radioEl = document.querySelector('input[name="prepaidMode"][value="' + mode + '"]');
    if (radioEl) radioEl.checked = true;
  }

  function syncConditional(input) {
    var lowSalary = input.gross <= POLICY.card.lowSalary;
    var cultureField = $('#culture-field');
    if (cultureField) cultureField.hidden = !lowSalary;
    var cultureNote = $('#culture-limit-note');
    if (cultureNote) cultureNote.hidden = lowSalary;
    var rentRow = $('#rent-limit-row');
    if (rentRow) rentRow.hidden = !(input.rent > POLICY.rent.limit);
    var manualWrap = $('#prepaid-manual-wrap');
    if (manualWrap) manualWrap.hidden = input.prepaidMode !== 'manual';
    var estWrap = $('#prepaid-estimate-wrap');
    if (estWrap) estWrap.hidden = input.prepaidMode !== 'estimate';
  }

  /* ---------------------------- 결과 렌더 ---------------------------- */
  function setWon(id, v) {
    var el = document.getElementById(id);
    if (!el) return;
    el.setAttribute('data-won', String(Math.round(v)));
    el.textContent = Math.round(v).toLocaleString('ko-KR');
  }
  function setText(id, v) {
    var el = document.getElementById(id);
    if (el) el.textContent = v;
  }

  function renderResult(r) {
    var card = document.getElementById('result-card');
    if (!card) return;
    card.setAttribute('data-direction', r.direction);

    var i = r.input;
    if (r.direction === 'refund') {
      setText('result-label', '예상 환급액');
      setWon('result-amount', r.diff);
    } else if (r.direction === 'extra') {
      setText('result-label', '예상 추가납부액');
      setWon('result-amount', -r.diff);
    } else {
      setText('result-label', '환급·납부액 없음');
      setWon('result-amount', 0);
    }
    setText('result-sub', '기납부세액 ' + fmtWon(r.prepaid.amount) + ' − 결정세액 ' + fmtWon(r.determined.total) +
      (r.direction === 'refund' ? ' = 환급 ' + fmtWon(r.diff) : (r.direction === 'extra' ? ' = 추가납부 ' + fmtWon(-r.diff) : ' = 0원')));

    /* 시나리오 칩 */
    var chips = [
      '총급여 ' + fmtManWon(i.gross),
      '부양가족 ' + i.family + '명',
      i.children9 > 0 ? '자녀세액공제 ' + i.children9 + '명' : '자녀세액공제 0명',
      i.credit + i.debit > 0 ? '카드·현금 ' + fmtManWon(i.credit + i.debit) : '카드 0원',
      i.rent > 0 ? '월세 ' + fmtManWon(i.rent) : '월세 없음',
      i.pensionSavings + i.irp > 0 ? '연금 ' + fmtManWon(i.pensionSavings + i.irp) : '연금 0원',
      r.prepaid.mode === 'estimate' ? '기납부 간이세액표 추정' : '기납부 직접 입력'
    ];
    var chipBox = document.getElementById('result-scenario');
    if (chipBox) chipBox.innerHTML = chips.map(function (c) { return '<li class="scenario-chip">' + escapeHtml(c) + '</li>'; }).join('');

    /* 요약 3칸 */
    setWon('sum-determined', r.determined.total);
    setWon('sum-prepaid', r.prepaid.amount);
    var sumDiff = document.getElementById('sum-diff');
    if (sumDiff) {
      sumDiff.setAttribute('data-won', String(r.diff));
      sumDiff.textContent = (r.diff > 0 ? '+' : (r.diff < 0 ? '-' : '')) + Math.abs(r.diff).toLocaleString('ko-KR');
    }

    /* 소득공제 표 */
    var dedRows = [
      ['earned', '근로소득공제', r.deductions.earned, '총급여 구간별 70~2% · 한도 2,000만 원'],
      ['basic', '인적공제(기본공제)', r.deductions.basic, '공제대상 가족 ' + r.deductions.basicPersons + '명 × 150만 원'],
      ['pension', '국민연금 보험료 공제', r.deductions.nationalPension, '2026년 근로자 4.75% 추정'],
      ['insurance', '건강보험·장기요양·고용보험', r.deductions.socialInsurance, '건강 3.595% + 장기요양 + 고용 0.9% 추정'],
      ['card', '신용카드 등 소득공제', r.deductions.card, cardSummaryText(r.deductions.cardDetail)],
      ['jeonse', '전세대출 원리금 소득공제', r.deductions.jeonse, '원리금 상환액 × 40% · 연 400만 원 한도']
    ];
    var tbody = document.getElementById('deduction-tbody');
    if (tbody) {
      tbody.innerHTML = dedRows.map(function (row) {
        return '<tr data-key="' + row[0] + '">' +
          '<th scope="row">' + escapeHtml(row[1]) + '<span class="row-hint">' + escapeHtml(row[3]) + '</span></th>' +
          '<td class="num amount-cell" data-won="' + Math.round(row[2]) + '">' + fmtWon(row[2]) + '</td></tr>';
      }).join('');
    }
    setWon('deduction-total', r.deductions.total);
    if (r.deductions.addBack > 0) {
      setText('deduction-addback-note', '소득공제 종합한도(2,500만 원) 초과분 ' + fmtWon(r.deductions.addBack) + '은 과세표준에 다시 합산했어요.');
    } else {
      setText('deduction-addback-note', '');
    }

    /* 과세표준 → 산출세액 */
    setWon('taxbase-value', r.taxableBase);
    setText('tax-rate-value', r.taxRateLabel + ' 구간' + (r.taxableBase > 0 ? ' · 누진공제 ' + fmtWon(r.taxDeduction) : ''));
    setWon('calculated-tax', r.calculatedTax);

    /* 세액공제 표 */
    var credRows = [
      ['earnedCredit', '근로소득세액공제', r.credits.earned, '산출세액의 55%·초과분 30% · 한도 ' + fmtMan(r.credits.earnedLimit) + '원'],
      ['childCredit', '자녀세액공제', r.credits.child, '9세 이상 20세 이하 ' + i.children9 + '명 · 1명 25만·2명 55만·3명부터 40만 추가'],
      ['pensionCredit', '연금계좌 세액공제', r.credits.pension, '공제대상 ' + fmtManWon(r.credits.pensionEligible) + ' × ' + Math.round(r.credits.pensionRate * 100) + '% (지방세 포함 ' + (r.credits.pensionRate * 110).toFixed(1) + '%)'],
      ['rentCredit', '월세 세액공제', r.credits.rent, r.credits.rent > 0 ? '월세 ' + fmtManWon(r.credits.rentBase) + ' × ' + Math.round(r.credits.rentRate * 100) + '%' : '대상 월세 없음(또는 총급여 8,000만 원 초과)'],
      ['otherCredit', '그 밖의 세액공제', r.credits.other, '입력값 — 보장성보험료·의료비·교육비·기부금 등']
    ];
    var cbody = document.getElementById('credit-tbody');
    if (cbody) {
      cbody.innerHTML = credRows.map(function (row) {
        return '<tr data-key="' + row[0] + '">' +
          '<th scope="row">' + escapeHtml(row[1]) + '<span class="row-hint">' + escapeHtml(row[3]) + '</span></th>' +
          '<td class="num amount-cell" data-won="' + Math.round(row[2]) + '">' + fmtWon(row[2]) + '</td></tr>';
      }).join('');
    }
    setWon('credit-total', r.credits.total);
    setWon('determined-national', r.determined.national);
    setWon('determined-local', r.determined.local);
    setWon('determined-total', r.determined.total);
    setWon('result-prepaid', r.prepaid.amount);
    setText('prepaid-note', r.prepaid.mode === 'estimate'
      ? '간이세액표(별표 2) 추정 · 월 ' + fmtWon(r.prepaid.estimate.monthlyTotal) + ' × 12'
      : '직접 입력 (소득세+지방소득세)');
    if (r.prepaid.mode === 'estimate') {
      setText('prepaid-estimate-preview', '추정 기납부세액 ' + fmtWon(r.prepaid.estimate.annual) + ' (월 원천세 ' + fmtWon(r.prepaid.estimate.monthlyTax) + ' + 지방소득세 ' + fmtWon(r.prepaid.estimate.monthlyLocal) + ')');
    } else {
      setText('prepaid-estimate-preview', '간이세액표 추정액 ' + fmtWon(r.prepaid.estimate.annual) + ' (참고)');
    }

    setText('result-effective-rate', '총급여 대비 결정세액 ' + r.effectiveRate.toFixed(1) + '%');

    /* 절세 팁 */
    var tipList = document.getElementById('tips-list');
    if (tipList) {
      if (r.tips && r.tips.length) {
        tipList.innerHTML = r.tips.map(function (t) {
          return '<li class="tip-item" data-key="' + escapeHtml(t.key) + '">' +
            '<span class="tip-icon" aria-hidden="true">' + tipIcon(t.icon) + '</span>' +
            '<div class="tip-body"><strong class="tip-title">' + escapeHtml(t.title) + '</strong>' +
            '<p class="tip-text">' + escapeHtml(t.text) + '</p></div></li>';
        }).join('');
      } else {
        tipList.innerHTML = '<li class="tip-item tip-empty">입력값을 바꾸면 절세 팁이 표시돼요.</li>';
      }
    }

    /* 안내 */
    var noti = document.getElementById('result-notices');
    if (noti) {
      if (r.notices && r.notices.length) {
        noti.hidden = false;
        noti.innerHTML = r.notices.map(function (n) {
          return '<p class="notice-item notice-' + n.type + '">' + escapeHtml(n.text) + '</p>';
        }).join('');
      } else {
        noti.hidden = true;
        noti.innerHTML = '';
      }
    }
  }

  function cardSummaryText(d) {
    if (!d || d.total <= d.threshold) {
      return d ? '총급여 25%(' + fmtMan(d.threshold) + '원) 이하 → 공제 0원' : '';
    }
    var parts = ['총 사용 ' + fmtMan(d.total) + '원 − 문턱 ' + fmtMan(d.threshold) + '원'];
    parts.push('기본한도 ' + fmtMan(d.baseLimit) + '원' + (d.reachedBase ? ' 도달' : ''));
    if (d.addBasis > 0) parts.push('추가한도(전통시장·대중교통 등) ' + fmtMan(Math.min(Math.floor(d.addBasis), d.addLimit)) + '원');
    return parts.join(' · ');
  }

  function tipIcon(k) {
    if (k === 'card') return '💳';
    if (k === 'pension') return '🏦';
    if (k === 'home') return '🏠';
    if (k === 'child') return '👶';
    return '💡';
  }

  var recalcTimer = null;
  function recalc(opts) {
    opts = opts || {};
    var input = readFormInput();
    syncConditional(input);
    var r = calculate(input);
    lastResult = r;
    renderResult(r);
    if (opts.updateUrl && history.replaceState) {
      try {
        var q = paramsFromInput(r.input).toString();
        history.replaceState(null, '', location.pathname + (q ? '?' + q : ''));
      } catch (e) { /* ignore */ }
    }
    return r;
  }

  /* ---------------------------- 초기화 ---------------------------- */
  function initUI() {
    if (!document.getElementById('calc-form')) return;

    var initial = Object.assign({}, DEFAULTS);
    var fromUrl = inputFromParams(location.search);
    if (fromUrl) initial = normalizeInput(Object.assign({}, DEFAULTS, fromUrl));

    writeFormInput(initial);
    applySiteMeta();
    renderSlots();

    var form = $('#calc-form');
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      recalc({ updateUrl: true });
      var result = $('#result');
      if (result && result.scrollIntoView) result.scrollIntoView({ behavior: 'smooth', block: 'start' });
      var card = $('#result-card');
      if (card) {
        card.classList.remove('flash');
        void card.offsetWidth;
        card.classList.add('flash');
      }
    });
    form.addEventListener('change', function () { recalc({ updateUrl: true }); });
    form.addEventListener('input', function () {
      clearTimeout(recalcTimer);
      recalcTimer = setTimeout(function () { recalc({ updateUrl: true }); }, 120);
    });

    var resetBtn = $('#calc-reset');
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        writeFormInput(DEFAULTS);
        recalc({ updateUrl: true });
        showToast('입력을 처음 상태로 되돌렸어요.');
      });
    }

    /* 총급여 빠른 선택 */
    $all('.chip[data-gross]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var el = $('#gross');
        if (el) el.value = btn.getAttribute('data-gross');
        recalc({ updateUrl: true });
      });
    });

    /* 숫자 스테퍼 (+/-) */
    $all('.step-btn[data-step]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var target = document.getElementById(btn.getAttribute('data-step'));
        if (!target) return;
        var delta = Number(btn.getAttribute('data-delta')) || 0;
        var min = Number(target.getAttribute('min'));
        var max = Number(target.getAttribute('max'));
        var v = (Number(target.value) || 0) + delta;
        if (isFinite(min)) v = Math.max(min, v);
        if (isFinite(max)) v = Math.min(max, v);
        target.value = v;
        recalc({ updateUrl: true });
      });
    });

    /* 공유 */
    var copyBtn = $('#copy-result');
    if (copyBtn) {
      copyBtn.addEventListener('click', function () {
        var r = lastResult || calculate(readFormInput());
        copyText(buildShareText(r, buildShareUrl())).then(function (ok) {
          showToast(ok ? '결과를 복사했어요. 단톡방·커뮤니티에 붙여넣어 보세요!' : '복사에 실패했어요. 결과 영역을 길게 눌러 복사해 주세요.');
        });
      });
    }
    var linkBtn = $('#copy-link');
    if (linkBtn) {
      linkBtn.addEventListener('click', function () {
        copyText(buildShareUrl()).then(function (ok) {
          showToast(ok ? '결과 링크를 복사했어요. 같은 조건으로 다시 계산할 수 있어요!' : '링크 복사에 실패했어요.');
        });
      });
    }
    var nativeBtn = $('#share-native');
    if (nativeBtn) {
      if (navigator.share) {
        nativeBtn.hidden = false;
        nativeBtn.addEventListener('click', function () {
          var r = lastResult || calculate(readFormInput());
          navigator.share({ title: document.title, text: buildShareText(r, ''), url: buildShareUrl() }).catch(function () { /* 취소 */ });
        });
      } else {
        nativeBtn.hidden = true;
      }
    }

    recalc({ updateUrl: false });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initUI);
  } else {
    initUI();
  }

  /* 테스트·확장용 공개 API */
  window.TaxCalc = {
    version: '1.0.0',
    POLICY: POLICY,
    DEFAULTS: DEFAULTS,
    calculate: calculate,
    calculateCore: calculateCore,
    normalizeInput: normalizeInput,
    earnedIncomeDeduction: earnedIncomeDeduction,
    applyBasicRate: applyBasicRate,
    earnedCreditLimit: earnedCreditLimit,
    cardDeduction: calcCardDeduction,
    withholdingEstimate: withholdingEstimate,
    buildShareText: buildShareText,
    paramsFromInput: paramsFromInput,
    inputFromParams: inputFromParams,
    fmtWon: fmtWon,
    fmtMan: fmtMan
  };
})();
