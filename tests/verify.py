#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2027 연말정산 환급액 & 절세 체크 계산기 — 로컬 Playwright 전수 검증

실행 (프로젝트 루트 기준):
    python3 tests/verify.py

검증 항목:
  1) 정적/SEO: title·description·keywords·OG/Twitter·canonical·JSON-LD FAQPage(10문항)·WebApplication·
     robots.txt·sitemap.xml·면책 문구(요구 문구 정확 일치)·공식 링크(홈택스 등)·출처
  2) config.js: siteUrl · aiFinderBanner 라이브 활성(대표님 지정 배지·제목·CTA·링크) ·
     coupangBanner 라이브 활성(enabled:true · 1팀 전달 단축 링크·제목·설명) + 공식 대가성 문구 포함
  3) 계산 로직: Python 독립 구현 + 손계산 리터럴 기대값으로 40여 케이스 원 단위 대조
     (근로소득공제·인적공제·4대보험 추정·신용카드 등 소득공제·월세·전세대출·연금계좌·
      근로소득세액공제 한도·자녀세액공제·기본세율·지방소득세·기납부세액(간이세액표) 추정)
  4) DOM E2E: 실시간 입력 반영·기납부 직접 입력/추정 전환·총급여 7,000만 원 경계(문화체육 숨김)·
     스테퍼·초기화·공유 링크 복원·FAQ 토글
  5) 슬롯: 기본 상태 AI 부수익 진단기 배너 활성(위) + 쿠팡 배너 활성(아래) / 공식
     대가성 문구·스폰서 링크·위아래 스택(겹침 없음)
  6) 레이아웃: 데스크톱 1280px·모바일 390px 가로 스크롤 0, 콘솔/페이지/네트워크 에러 0
  7) 스크린샷(previews/*.png)과 OG 이미지(1200×630) 저장, 결과를 tests/report.json에 기록
"""

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PREVIEWS = os.path.join(ROOT, "previews")
REPORT_PATH = os.path.join(HERE, "report.json")
TODAY = "2026-12-20"
DEPLOY_URL = "https://koreansumilim.github.io/year-end-tax-calc/"
OFFICIAL_COUPANG_DISCLOSURE = "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
# 하단 쿠팡 배너 (2026년 귀속 핵심 연말정산실무)
COUPANG_URL = "https://link.coupang.com/a/jCZx1RdDwa?subid=webtool"
COUPANG_TITLE = "2026년 귀속 연말정산, 실무 기준으로 꼼꼼히 확인하기"
COUPANG_DESC = "2026년 귀속 핵심 연말정산실무 (삼일인포마인) — 개정 세법과 실무 사례를 담은 연말정산 참고서"
# 중간 쿠팡 추천 카드 (인디고 2027 가계부 · 입력 폼 바로 아래 네이티브 팁 카드)
MID_COUPANG_URL = "https://link.coupang.com/a/jCZvX2IVjM?subid=webtool"
MID_COUPANG_KICKER = "💡 연말정산 준비하며 같이 보기"
MID_COUPANG_TITLE = "2027년 가계부, 한 권으로 지출 정리부터 시작해 보세요"
MID_COUPANG_DESC = "인디고 2027 기본 날짜형 1년 가계부 (아이보리) — 카드 사용액·의료비처럼 연말정산에 쓰는 항목을 한눈에 모아 보기 좋아요."
MID_COUPANG_CTA = "가계부 살펴보기"
# 함께 보면 좋은 실전 가이드 (2팀 임출판 크몽 전자책 · 결과 영역 아래)
EBOOK_GUIDE_URL = "https://kmong.com/gig/918787"
EBOOK_GUIDE_TITLE = "5060도 따라하는 2026 연말정산 환급 가이드"
EBOOK_GUIDE_PRICE = "10,000원"
EBOOK_GUIDE_CTA = "가이드 살펴보기"
REQUIRED_DISCLAIMER = "본 계산기는 참고용 모의계산이며 실제 환급액은 국세청 홈택스(연말정산 간소화) 및 개인별 공제 요건에 따라 달라질 수 있습니다."

# Chromium이 요구하는 시스템 라이브러리(작업 환경에 번들된 경로). 없으면 무시.
BUNDLED_LIBS = "/workspace/.local/chromium-deps/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(BUNDLED_LIBS):
    cur = os.environ.get("LD_LIBRARY_PATH", "")
    if BUNDLED_LIBS not in cur:
        os.environ["LD_LIBRARY_PATH"] = BUNDLED_LIBS + (":" + cur if cur else "")

from playwright.sync_api import sync_playwright  # noqa: E402

KST = timezone(timedelta(hours=9))

NO_SMOOTH_SCROLL = (
    "document.addEventListener('DOMContentLoaded', () => {"
    "  const s = document.createElement('style');"
    "  s.textContent = 'html{scroll-behavior:auto !important}';"
    "  document.head.appendChild(s);"
    "});"
)

results = []
metrics = {}


def check(cid, name, cond, detail=""):
    ok = bool(cond)
    results.append({"id": cid, "name": name, "ok": ok, "detail": str(detail)})
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {cid} — {name}" + (f" :: {detail}" if detail else ""))
    return ok


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait_port(port, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.1)
    return False


class ConsoleTracker:
    """콘솔 에러·페이지 에러·외부 요청 기록"""

    def __init__(self, base_origin):
        self.base_origin = base_origin
        self.console_errors = []
        self.page_errors = []
        self.external_requests = []
        self.failed_requests = []

    def attach(self, page, label=""):
        def on_console(msg):
            if msg.type == "error":
                self.console_errors.append(f"{label}: {msg.text}")

        def on_pageerror(err):
            self.page_errors.append(f"{label}: {err}")

        def on_request(req):
            url = req.url
            if url.startswith("data:") or url.startswith("blob:"):
                return
            if not url.startswith(self.base_origin):
                (self.external_requests.append(f"{label}: {url}") if ("goatcounter" not in url and "gc.zgo.at" not in url) else None)

        def on_failed(req):
            if req.url.startswith("data:"):
                return
            self.failed_requests.append(f"{label}: {req.url} ({req.failure})")

        page.on("console", on_console)
        page.on("pageerror", on_pageerror)
        page.on("request", on_request)
        page.on("requestfailed", on_failed)


def overflow_info(page):
    return page.evaluate(
        """() => {
            const de = document.documentElement;
            const win = window.innerWidth;
            const offenders = [];
            document.querySelectorAll('body *').forEach(el => {
                const cs = getComputedStyle(el);
                if (cs.display === 'none' || cs.visibility === 'hidden') return;
                const r = el.getBoundingClientRect();
                if (r.width > 0 && (r.right > win + 1 || r.left < -1)) {
                    offenders.push({tag: el.tagName, cls: el.className && String(el.className).slice(0, 60), left: Math.round(r.left), right: Math.round(r.right)});
                }
            });
            return {docScrollWidth: de.scrollWidth, bodyScrollWidth: document.body.scrollWidth, innerWidth: win, offenders: offenders.slice(0, 8)};
        }"""
    )


def wait_amount(page, direction, won, timeout=5000):
    page.wait_for_function(
        "(a) => { const c = document.querySelector('#result-card'); const el = document.querySelector('#result-amount'); return c && el && c.getAttribute('data-direction') === a.dir && el.getAttribute('data-won') === String(a.won); }",
        arg={"dir": direction, "won": won},
        timeout=timeout,
    )


def hide_toast(page):
    page.evaluate("() => { const t = document.querySelector('#toast'); if (t) t.hidden = true; }")


def make_og_image(browser, path):
    """1200x630 Open Graph 공유 카드 이미지 생성 (브라우저 렌더링)"""
    html = """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>
      * { box-sizing: border-box; margin: 0; padding: 0; }
      body { width: 1200px; height: 630px; overflow: hidden; font-family: "Noto Sans CJK KR", sans-serif; background: #FBF9F4; }
      .wrap { position: relative; width: 100%; height: 100%; padding: 56px 68px; display: flex; flex-direction: column; justify-content: space-between;
        background: radial-gradient(620px 420px at 96% 0%, #D6EAF9, transparent 66%), radial-gradient(620px 420px at 0% 100%, #D4F0E3, transparent 66%),
                    radial-gradient(560px 380px at 70% 100%, #E3DDF7, transparent 68%), linear-gradient(140deg, #FCFBF7, #F7F4EC); }
      .brand { display: flex; align-items: center; gap: 14px; font-weight: 800; font-size: 25px; color: #15233D; }
      .mark { width: 54px; height: 54px; border-radius: 14px; background: #15233D; display: flex; align-items: center; justify-content: center; }
      .eyebrow { display: inline-block; margin-top: 16px; padding: 9px 18px; border-radius: 999px; background: #FFFFFF; border: 1px solid #DCEEE5; color: #14604A; font-weight: 800; font-size: 21px; }
      h1 { font-weight: 900; font-size: 62px; line-height: 1.22; letter-spacing: -3px; color: #15233D; margin-top: 16px; }
      h1 em { font-style: normal; color: #14604A; background: linear-gradient(180deg, transparent 58%, #D4F0E3 58%, #D6EAF9 96%); padding: 0 6px; border-radius: 5px; }
      p.sub { margin-top: 14px; font-size: 24px; color: #44526A; font-weight: 600; }
      .chips { display: flex; gap: 11px; margin-top: 22px; flex-wrap: wrap; }
      .chips span { font-size: 19px; font-weight: 700; padding: 9px 17px; border-radius: 999px; border: 1px solid #E7E3DA; background: #FFFFFF; color: #2C3B57; }
      .chips span:nth-child(1) { background: #E6F7F0; border-color: #BFE6D5; color: #14604A; }
      .chips span:nth-child(2) { background: #E7F3FC; border-color: #C3DDF2; color: #1B5A8E; }
      .chips span:nth-child(3) { background: #F0EDFB; border-color: #D6CDF1; color: #4F3F8F; }
      .chips span:nth-child(4) { background: #FCF5D8; border-color: #EEDD9F; color: #6F5508; }
      .num { position: absolute; right: 60px; top: 34px; font-size: 128px; font-weight: 900; color: rgba(21,35,61,0.08); letter-spacing: -5px; }
    </style></head><body><div class="wrap">
      <div class="num">2027</div>
      <div>
        <div class="brand"><span class="mark"><svg width="36" height="36" viewBox="0 0 40 40"><rect x="9" y="7" width="22" height="26" rx="5" fill="#E6F7F0"/><path d="M14 16h12M14 21h7" stroke="#15233D" stroke-width="2.4" stroke-linecap="round"/><path d="M22 24l2.4 2.4 4.6-5" fill="none" stroke="#17936B" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></span>연말정산 계산기</div>
        <div class="eyebrow">2026년 귀속 · 2027년 1~2월 연말정산 · 무료</div>
        <h1>2027 연말정산,<br>나는 얼마나 <em>돌려받을까?</em></h1>
        <p class="sub">근로소득공제 · 인적공제 · 카드 · 월세 · 연금저축 · 기납부세액(간이세액표 추정)</p>
      </div>
      <div class="chips"><span>예상 환급액 바로 계산</span><span>체크카드 30%</span><span>연금저축 최대 148.5만</span><span>월세 세액공제 17%</span></div>
    </div></body></html>"""
    page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
    page.set_content(html, wait_until="load")
    page.wait_for_timeout(150)
    page.screenshot(path=path)
    page.close()


# ============================================================================
# Python 독립 구현 (app.js와 별개로 법령 산식을 그대로 옮긴 대조용)
# ============================================================================
def p_earned(g):
    if g <= 0:
        return 0
    if g <= 5000000:
        amt = g * 0.70
    elif g <= 15000000:
        amt = 3500000 + (g - 5000000) * 0.40
    elif g <= 45000000:
        amt = 7500000 + (g - 15000000) * 0.15
    elif g <= 100000000:
        amt = 12000000 + (g - 45000000) * 0.05
    else:
        amt = 14750000 + (g - 100000000) * 0.02
    return min(20000000, int(amt))


def p_rate(taxable):
    BR = [(14000000, 0.06, 0, "6%"), (50000000, 0.15, 1260000, "15%"), (88000000, 0.24, 5760000, "24%"),
          (150000000, 0.35, 15440000, "35%"), (300000000, 0.38, 19940000, "38%"),
          (500000000, 0.40, 25940000, "40%"), (1000000000, 0.42, 35940000, "42%"),
          (float("inf"), 0.45, 65940000, "45%")]
    if taxable <= 0:
        return 0, 0.0, "0%"
    for up, rate, ded, label in BR:
        if taxable <= up:
            return max(0, int(taxable * rate - ded)), rate, label
    return 0, 0.0, "0%"


def p_credit_limit(g):
    if g <= 33000000:
        return 740000
    if g <= 70000000:
        return max(660000, int(740000 - (g - 33000000) * 0.008))
    if g <= 120000000:
        return max(500000, int(660000 - (g - 70000000) * 0.5))
    return max(200000, int(500000 - (g - 120000000) * 0.5))


def p_card(g, credit, debit, traditional, transit, culture, c20):
    low = g <= 70000000
    culture = culture if low else 0
    total = credit + debit + traditional + transit + culture
    threshold = int(g * 0.25)
    credit_part = max(0, total - traditional - transit - debit - culture)
    if low:
        base_limit = 3000000 + (500000 if c20 == 1 else (1000000 if c20 >= 2 else 0))
    else:
        base_limit = 2500000 + (250000 if c20 == 1 else (500000 if c20 >= 2 else 0))
    add_limit = 3000000 if low else 2000000
    out = {"total": total, "threshold": threshold, "baseLimit": base_limit, "raw": 0, "deduction": 0, "addBasis": 0}
    if g <= 0 or total <= threshold:
        return out
    if low:
        base_parts = credit_part * 0.15 + debit * 0.30 + culture * 0.30 + traditional * 0.40 + transit * 0.40
        if threshold <= credit_part:
            min_part = threshold * 0.15
        elif threshold <= credit_part + debit + culture:
            min_part = credit_part * 0.15 + (threshold - credit_part) * 0.30
        else:
            min_part = credit_part * 0.15 + (debit + culture) * 0.30 + (threshold - credit_part - debit - culture) * 0.40
        add_basis = traditional * 0.40 + transit * 0.40 + culture * 0.30
    else:
        base_parts = credit_part * 0.15 + debit * 0.30 + traditional * 0.40 + transit * 0.40
        if threshold <= credit_part:
            min_part = threshold * 0.15
        elif threshold <= credit_part + debit:
            min_part = credit_part * 0.15 + (threshold - credit_part) * 0.30
        else:
            min_part = credit_part * 0.15 + debit * 0.30 + (threshold - credit_part - debit) * 0.40
        add_basis = traditional * 0.40 + transit * 0.40
    raw = max(0, int(base_parts) - int(min_part))
    ded = min(raw, base_limit)
    if raw > base_limit:
        ded += min(raw - base_limit, min(int(add_basis), add_limit))
    out.update({"raw": raw, "deduction": int(ded), "addBasis": int(add_basis)})
    return out


def p_withholding(gross, family, children):
    monthly = gross // 12
    out = {"monthlySalary": monthly, "monthlyTax": 0, "childMonthly": 0, "monthlyLocal": 0, "annual": 0}
    if monthly < 770000:
        return out
    if monthly < 1500000:
        mid = ((monthly - 770000) // 5000) * 5000 + 770000 + 2500
    elif monthly < 3000000:
        mid = ((monthly - 1500000) // 10000) * 10000 + 1500000 + 5000
    elif monthly < 10000000:
        mid = ((monthly - 3000000) // 20000) * 20000 + 3000000 + 10000
    else:
        mid = monthly
    annual = mid * 12
    earned = p_earned(annual)
    basic = 1500000 * family
    pension = int(min(mid, 4490000) * 0.045) // 10 * 10 * 12
    if family <= 1:
        if annual <= 30000000:
            special = 3100000 + annual * 0.04
        elif annual <= 45000000:
            special = 3100000 + annual * 0.04 - (annual - 30000000) * 0.05
        elif annual <= 70000000:
            special = 3100000 + annual * 0.015
        else:
            special = 3100000 + annual * 0.005
    elif family == 2:
        if annual <= 30000000:
            special = 3600000 + annual * 0.04
        elif annual <= 45000000:
            special = 3600000 + annual * 0.04 - (annual - 30000000) * 0.05
        elif annual <= 70000000:
            special = 3600000 + annual * 0.02
        else:
            special = 3600000 + annual * 0.01
    else:
        if annual <= 30000000:
            special = 5000000 + annual * 0.07
        elif annual <= 45000000:
            special = 5000000 + annual * 0.07 - (annual - 30000000) * 0.05
        elif annual <= 70000000:
            special = 5000000 + annual * 0.05
        else:
            special = 5000000 + annual * 0.03
        if annual > 40000000:
            special += (annual - 40000000) * 0.04
    special = int(special)
    taxable = max(0, annual - earned - basic - pension - special)
    calc, _, _ = p_rate(taxable)
    if calc <= 500000:
        credit_calc = calc * 0.55
    else:
        credit_calc = 275000 + (calc - 500000) * 0.30
    cap = 660000 if gross <= 55000000 else (630000 if gross <= 70000000 else 500000)
    credit = min(int(credit_calc), cap)
    monthly_tax = max(0, calc - credit) // 12 // 10 * 10
    if children >= 3:
        child = 45830 + 33330 * (children - 2)
    elif children == 2:
        child = 45830
    elif children == 1:
        child = 20830
    else:
        child = 0
    monthly_tax = max(0, monthly_tax - child)
    local = int(monthly_tax * 0.10)
    out.update({"monthlyTax": monthly_tax, "childMonthly": child, "monthlyLocal": local, "annual": (monthly_tax + local) * 12})
    return out


def p_calc(raw):
    g = int(raw.get("gross", 0))
    f = max(1, min(11, int(raw.get("family", 1))))
    c20 = max(0, min(10, int(raw.get("children20", 0))))
    c9 = max(0, min(10, int(raw.get("children9", 0))))
    if c9 > c20:
        c9 = c20
    if c20 > f - 1:
        c20 = max(0, f - 1)
    if c9 > c20:
        c9 = c20
    credit = int(raw.get("credit", 0))
    debit = int(raw.get("debit", 0))
    traditional = int(raw.get("traditional", 0))
    transit = int(raw.get("transit", 0))
    culture = int(raw.get("culture", 0))
    rent = int(raw.get("rent", 0))
    jeonse = int(raw.get("jeonse", 0))
    ps = int(raw.get("pensionSavings", 0))
    irp = int(raw.get("irp", 0))
    other = int(raw.get("otherCredit", 0))

    monthly = g // 12

    def t10(x):
        return int(x) // 10 * 10

    pen_h1 = t10(min(monthly, 6370000) * 0.0475)
    pen_h2 = t10(min(monthly, 6590000) * 0.0475)
    national_pension = pen_h1 * 6 + pen_h2 * 6
    health_m = t10(monthly * 0.03595)
    ltc_m = t10(health_m * (0.9448 / 7.19))
    employ_m = t10(monthly * 0.009)
    social = (health_m + ltc_m + employ_m) * 12

    earned = p_earned(g)
    basic = 1500000 * f
    card = p_card(g, credit, debit, traditional, transit, culture, c20)
    jeonse_ded = min(int(jeonse * 0.40), 4000000)
    other_ded = card["deduction"] + jeonse_ded
    add_back = max(0, other_ded - 25000000)
    ded_total = earned + basic + national_pension + social + other_ded
    taxable = max(0, g - earned - basic - national_pension - social - other_ded + add_back)
    calc, rate, label = p_rate(taxable)

    if calc <= 1300000:
        ec_formula = int(calc * 0.55)
    else:
        ec_formula = int(715000 + (calc - 1300000) * 0.30)
    ec = min(ec_formula, p_credit_limit(g))

    if c9 == 1:
        child = 250000
    elif c9 == 2:
        child = 550000
    elif c9 >= 3:
        child = 550000 + 400000 * (c9 - 2)
    else:
        child = 0

    p_elig = min(min(ps, 6000000) + irp, 9000000)
    p_rate_ = 0.15 if g <= 55000000 else 0.12
    p_credit = int(p_elig * p_rate_)

    if g <= 80000000 and rent > 0:
        rent_base = min(rent, 10000000)
        rent_rate = 0.17 if g <= 55000000 else 0.15
        rent_credit = int(rent_base * rent_rate)
    else:
        rent_base, rent_rate, rent_credit = 0, 0.0, 0

    credits_total = ec + child + p_credit + rent_credit + other
    used = min(credits_total, calc)
    nat = max(0, calc - used)
    local = int(nat * 0.10)
    det = nat + local

    wh = p_withholding(g, f, c9)
    mode = raw.get("prepaidMode", "estimate")
    prepaid = int(raw.get("prepaidManual", 0)) if mode == "manual" else wh["annual"]
    diff = prepaid - det
    return {
        "earned": earned, "basic": basic, "nationalPension": national_pension, "socialInsurance": social,
        "card": card["deduction"], "cardRaw": card["raw"], "cardBaseLimit": card["baseLimit"], "cardAddBasis": card["addBasis"],
        "jeonse": jeonse_ded, "dedTotal": ded_total, "taxable": taxable, "calc": calc, "rate": rate, "label": label,
        "ec": ec, "child": child, "pElig": p_elig, "pCredit": p_credit, "rentBase": rent_base, "rentRate": rent_rate,
        "rentCredit": rent_credit, "other": other, "creditsTotal": credits_total, "used": used,
        "nat": nat, "local": local, "det": det, "prepaid": prepaid, "diff": diff,
        "direction": "refund" if diff > 0 else ("extra" if diff < 0 else "even"),
        "whMonthlyTax": wh["monthlyTax"], "whAnnual": wh["annual"],
        "_normalized": {"family": f, "children20": c20, "children9": c9},
    }


def pure_cases():
    cases = []

    def add(cid, name, inp, expect=None):
        cases.append({"id": cid, "name": name, "input": inp, "expect": expect})

    # 1) 기본값 (손계산 리터럴 검증)
    add("default",
        "기본값(총급여 5,000만·가족 3·자녀 1·카드 1,600만·월세 480만·연금저축 400만) = 환급 863,067원",
        {"gross": 50000000, "family": 3, "children20": 1, "children9": 1, "credit": 12000000, "debit": 4000000,
         "rent": 4800000, "pensionSavings": 4000000},
        {"earned": 12250000, "basic": 4500000, "nationalPension": 2374920, "socialInsurance": 2483520,
         "card": 1050000, "dedTotal": 22658440, "taxable": 27341560, "calc": 2841234, "ec": 660000,
         "child": 250000, "pCredit": 600000, "rentCredit": 816000, "creditsTotal": 2326000,
         "nat": 515234, "local": 51523, "det": 566757, "prepaid": 1429824, "diff": 863067,
         "direction": "refund", "whMonthlyTax": 108320})

    # 2) 근로소득공제 구간 5개 (경계값)
    add("earned.low", "근로소득공제: 총급여 400만 원 = 70% 2,800,000원",
        {"gross": 4000000, "family": 1},
        {"earned": 2800000})
    add("earned.5m", "근로소득공제: 총급여 500만 원 = 3,500,000원",
        {"gross": 5000000, "family": 1}, {"earned": 3500000})
    add("earned.15m", "근로소득공제: 총급여 1,500만 원 = 7,500,000원",
        {"gross": 15000000, "family": 1}, {"earned": 7500000})
    add("earned.45m", "근로소득공제: 총급여 4,500만 원 = 12,000,000원",
        {"gross": 45000000, "family": 1}, {"earned": 12000000})
    add("earned.100m", "근로소득공제: 총급여 1억 원 = 14,750,000원",
        {"gross": 100000000, "family": 1}, {"earned": 14750000})
    add("earned.cap", "근로소득공제 한도: 총급여 5억 원 = 20,000,000원 (2% 구간·한도)",
        {"gross": 500000000, "family": 1}, {"earned": 20000000})

    # 3) 4대보험 추정
    add("ins.50m", "4대보험 추정(총급여 5,000만): 국민연금 2,374,920 · 건강+장기요양+고용 2,483,520",
        {"gross": 50000000, "family": 1},
        {"nationalPension": 2374920, "socialInsurance": 2483520})
    add("ins.cap", "4대보험 상한(월 1,000만): 국민연금 3,693,540 (2026.1~6월 637만·7월~ 659만 상한)",
        {"gross": 120000000, "family": 1},
        {"nationalPension": 3693540})

    # 4) 신용카드 등 소득공제
    add("card.below", "카드: 총급여 25%(1,250만) 이하 → 공제 0원",
        {"gross": 50000000, "family": 1, "credit": 10000000, "debit": 2000000},
        {"card": 0})
    add("card.credit", "카드: 신용 2,000만(15%) → 7,500,000×15% = 1,125,000원",
        {"gross": 50000000, "family": 1, "credit": 20000000},
        {"card": 1125000})
    add("card.debit", "카드: 체크·현금 2,000만(30%) → 7,500,000×30% = 2,250,000원",
        {"gross": 50000000, "family": 1, "debit": 20000000},
        {"card": 2250000})
    add("card.mixed_cap", "카드: 신용 1,500만+체크 1,000만 → 산식 3,375,000 → 기본한도 300만 원",
        {"gross": 50000000, "family": 1, "credit": 15000000, "debit": 10000000},
        {"card": 3000000, "cardRaw": 3375000, "cardBaseLimit": 3000000})
    add("card.child1", "카드: 자녀등 1명 → 기본한도 350만 원 (총급여 7,000만 이하)",
        {"gross": 50000000, "family": 2, "children20": 1, "credit": 40000000},
        {"card": 3500000, "cardBaseLimit": 3500000})
    add("card.child2", "카드: 자녀등 2명 이상 → 기본한도 400만 원",
        {"gross": 50000000, "family": 3, "children20": 2, "credit": 40000000},
        {"card": 4000000, "cardBaseLimit": 4000000})
    add("card.high_none", "카드: 총급여 8,000만(7,000만 초과)·자녀 없음 → 기본한도 250만 원",
        {"gross": 80000000, "family": 1, "credit": 30000000},
        {"card": 1500000, "cardBaseLimit": 2500000})
    add("card.high_child1", "카드: 총급여 8,000만·자녀등 1명 → 기본한도 275만 원",
        {"gross": 80000000, "family": 2, "children20": 1, "credit": 40000000},
        {"card": 2750000, "cardBaseLimit": 2750000})
    add("card.high_child2", "카드: 총급여 8,000만·자녀등 2명 이상 → 기본한도 300만 원",
        {"gross": 80000000, "family": 3, "children20": 2, "credit": 50000000},
        {"card": 3000000, "cardBaseLimit": 3000000})
    add("card.addon", "카드: 전통시장 1,000만·대중교통 500만(40%) 추가한도 300만 원 → 기본 300 + 추가 300 = 600만 원",
        {"gross": 50000000, "family": 1, "credit": 20000000, "traditional": 10000000, "transit": 5000000},
        {"card": 6000000, "cardRaw": 7125000, "cardAddBasis": 6000000})
    add("card.culture", "카드: 문화체육 1,000만(30%, 총급여 7,000만 이하) → 2,250,000원",
        {"gross": 50000000, "family": 1, "credit": 10000000, "culture": 10000000},
        {"card": 2250000})
    add("card.culture_ignored_high", "카드: 총급여 8,000만 초과 시 문화체육 30% 미적용(문화 입력 무시)",
        {"gross": 80000000, "family": 1, "credit": 30000000, "culture": 10000000},
        {"card": 1500000})

    # 5) 월세 세액공제
    add("rent.17", "월세: 총급여 5,000만(5,500만 이하) → 1,000만 한도 × 17% = 1,700,000원",
        {"gross": 50000000, "family": 1, "rent": 12000000},
        {"rentBase": 10000000, "rentCredit": 1700000})
    add("rent.15", "월세: 총급여 6,000만(5,500만 초과) → 월세 400만 × 15% = 600,000원",
        {"gross": 60000000, "family": 1, "rent": 4000000},
        {"rentBase": 4000000, "rentCredit": 600000})
    add("rent.boundary55", "월세: 총급여 정확히 5,500만 원 → 17% 적용",
        {"gross": 55000000, "family": 1, "rent": 10000000},
        {"rentCredit": 1700000, "rentRate": 0.17})
    add("rent.boundary55p", "월세: 총급여 5,500만+1원 → 15% 적용",
        {"gross": 55000001, "family": 1, "rent": 10000000},
        {"rentCredit": 1500000, "rentRate": 0.15})
    add("rent.over80", "월세: 총급여 8,000만 원 초과 → 월세 세액공제 0원",
        {"gross": 80000001, "family": 1, "rent": 8000000},
        {"rentCredit": 0})
    add("rent.boundary80", "월세: 총급여 정확히 8,000만 원 → 15% 적용(대상)",
        {"gross": 80000000, "family": 1, "rent": 8000000},
        {"rentCredit": 1200000})
    add("rent.zero", "월세: 입력 없으면 0원",
        {"gross": 50000000, "family": 1, "rent": 0},
        {"rentCredit": 0})

    # 6) 전세대출 원리금 소득공제
    add("jeonse.cap", "전세대출: 원리금 1,200만 → 40% 480만 → 한도 400만 원",
        {"gross": 50000000, "family": 1, "jeonse": 12000000},
        {"jeonse": 4000000})
    add("jeonse.half", "전세대출: 원리금 500만 → 40% = 2,000,000원",
        {"gross": 50000000, "family": 1, "jeonse": 5000000},
        {"jeonse": 2000000})

    # 7) 연금계좌 세액공제
    add("pension.savings_only", "연금: 연금저축 900만 → 600만 한도 × 15% = 900,000원",
        {"gross": 50000000, "family": 1, "pensionSavings": 9000000},
        {"pElig": 6000000, "pCredit": 900000})
    add("pension.full", "연금: 연금저축 400만 + IRP 500만 → 합산 900만 한도 × 15% = 1,350,000원",
        {"gross": 50000000, "family": 1, "pensionSavings": 4000000, "irp": 5000000},
        {"pElig": 9000000, "pCredit": 1350000})
    add("pension.high", "연금: 총급여 6,000만(5,500만 초과) → 900만 × 12% = 1,080,000원",
        {"gross": 60000000, "family": 1, "pensionSavings": 6000000, "irp": 3000000},
        {"pElig": 9000000, "pCredit": 1080000})
    add("pension.irp_only", "연금: IRP만 900만 → 900만 전액 인정 × 15% = 1,350,000원",
        {"gross": 50000000, "family": 1, "irp": 9000000},
        {"pElig": 9000000, "pCredit": 1350000})
    add("pension.boundary55", "연금: 총급여 정확히 5,500만 원 → 15%",
        {"gross": 55000000, "family": 1, "pensionSavings": 6000000},
        {"pElig": 6000000, "pCredit": 900000})
    add("pension.over55", "연금: 총급여 5,500만+1원 → 12%",
        {"gross": 55000001, "family": 1, "pensionSavings": 6000000},
        {"pCredit": 720000})

    # 8) 자녀세액공제
    add("child.1", "자녀세액공제: 1명 250,000원", {"gross": 50000000, "family": 2, "children20": 1, "children9": 1}, {"child": 250000})
    add("child.2", "자녀세액공제: 2명 550,000원", {"gross": 50000000, "family": 3, "children20": 2, "children9": 2}, {"child": 550000})
    add("child.3", "자녀세액공제: 3명 550,000 + 400,000 = 950,000원", {"gross": 50000000, "family": 4, "children20": 3, "children9": 3}, {"child": 950000})
    add("child.4", "자녀세액공제: 4명 550,000 + 800,000 = 1,350,000원", {"gross": 50000000, "family": 5, "children20": 4, "children9": 4}, {"child": 1350000})
    add("child.none", "자녀세액공제: 대상 없음 → 0원", {"gross": 50000000, "family": 1, "children20": 0, "children9": 0}, {"child": 0})

    # 9) 근로소득세액공제 한도 (총급여 구간별)
    add("ec.limit33", "근로소득세액공제 한도: 총급여 3,300만 원 = 740,000원",
        {"gross": 33000000, "family": 1}, {"ec": 740000})
    add("ec.limit50", "근로소득세액공제 한도: 총급여 5,000만 원 = 740,000−(1,700만×0.008)=604,000 < 최저 66만 → 660,000원",
        {"gross": 50000000, "family": 1}, {"ec": 660000})
    add("ec.limit70", "근로소득세액공제 한도: 총급여 7,000만 원 = 660,000원",
        {"gross": 70000000, "family": 1}, {"ec": 660000})
    add("ec.limit80", "근로소득세액공제 한도: 총급여 8,000만 원 = 660,000−(1,000만×0.5) → 최저 500,000원",
        {"gross": 80000000, "family": 1}, {"ec": 500000})
    add("ec.limit120", "근로소득세액공제 한도: 총급여 1억 2,000만 원 = 500,000원",
        {"gross": 120000000, "family": 1}, {"ec": 500000})
    add("ec.limit130", "근로소득세액공제 한도: 총급여 1억 3,000만 원 = 500,000−(1,000만×0.5) → 최저 200,000원",
        {"gross": 130000000, "family": 1}, {"ec": 200000})
    add("ec.limit180", "근로소득세액공제 한도: 총급여 1억 8,000만 원 = 최저 200,000원",
        {"gross": 180000000, "family": 1}, {"ec": 200000})

    # 10) 기본세율 구간 경계
    add("rate.6", "기본세율 6%: 과세표준 1,400만 원 이하", {"gross": 20000000, "family": 1}, {"label": "6%"})
    add("rate.15", "기본세율 15% 구간: 총급여 5,000만 원", {"gross": 50000000, "family": 1}, {"label": "15%"})
    add("rate.24", "기본세율 24% 구간: 총급여 1억 원", {"gross": 100000000, "family": 1}, {"label": "24%"})
    add("rate.35", "기본세율 35% 구간: 총급여 1억 5,000만 원", {"gross": 150000000, "family": 1}, {"label": "35%"})
    add("rate.38", "기본세율 38% 구간: 총급여 3억 원", {"gross": 300000000, "family": 1}, {"label": "38%"})
    add("rate.40", "기본세율 40% 구간: 총급여 4억 5,000만 원", {"gross": 450000000, "family": 1}, {"label": "40%"})
    add("rate.42", "기본세율 42% 구간: 총급여 7억 원", {"gross": 700000000, "family": 1}, {"label": "42%"})
    add("rate.45", "기본세율 45% 구간: 총급여 12억 원", {"gross": 1200000000, "family": 1}, {"label": "45%"})

    # 11) 기납부세액: 직접 입력 / 간이세액표 추정
    add("prepaid.manual", "기납부 직접 입력 1,000,000원 → 차액 = 1,000,000 − 결정세액",
        {"gross": 50000000, "family": 1, "prepaidMode": "manual", "prepaidManual": 1000000},
        {"prepaid": 1000000, "direction": "extra"})
    add("prepaid.estimate_1fam", "간이세액표 추정(총급여 5,000만·가족 1명): 월 217,320+21,732 → 연 2,868,624원",
        {"gross": 50000000, "family": 1, "children20": 0, "children9": 0},
        {"prepaid": 2868624, "whMonthlyTax": 217320})
    add("prepaid.estimate_child", "간이세액표 자녀 차감: 가족 4명·자녀 2명(월 351만 예시) → 월 49,340−45,830 = 3,510원",
        {"gross": 42120000, "family": 4, "children20": 2, "children9": 2},
        {"whMonthlyTax": 3510, "whAnnual": 46332})
    add("prepaid.estimate_1child", "간이세액표 자녀 1명: 가족 4명·자녀 1명(월 351만) → 49,340−20,830 = 28,510원",
        {"gross": 42120000, "family": 4, "children20": 1, "children9": 1},
        {"whMonthlyTax": 28510})
    add("prepaid.estimate_3child", "간이세액표 자녀 3명: 45,830+33,330 = 79,160원 차감 → 0원(음수 방지)",
        {"gross": 42120000, "family": 5, "children20": 3, "children9": 3},
        {"whMonthlyTax": 0})
    add("prepaid.estimate_3250k", "간이세액표 예시(월 325만·가족 1명) → 월 95,430원",
        {"gross": 39000000, "family": 1, "children20": 0, "children9": 0},
        {"whMonthlyTax": 95430})
    add("prepaid.estimate_low", "간이세액표: 월 77만 원 미만은 원천징수 0원",
        {"gross": 9000000, "family": 1, "children20": 0, "children9": 0},
        {"prepaid": 0})

    # 12) 그 밖의 세액공제·정규화
    add("other.credit", "그 밖의 세액공제 100,000원 → 세액공제 합계 +100,000원",
        {"gross": 50000000, "family": 1, "otherCredit": 100000},
        {"other": 100000})
    add("normalize.children", "정규화: 자녀세액공제 대상(9세)이 20세 이하 자녀 수를 넘으면 보정",
        {"gross": 50000000, "family": 3, "children20": 1, "children9": 3},
        {"child": 250000})

    return cases


def main():
    os.makedirs(PREVIEWS, exist_ok=True)
    port = free_port()
    base_url = f"http://127.0.0.1:{port}/"
    base_origin = f"http://127.0.0.1:{port}"
    srv = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1", "--directory", ROOT],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    started_at = datetime.now(KST).isoformat(timespec="seconds")
    tracker = ConsoleTracker(base_origin)

    try:
        if not wait_port(port):
            raise RuntimeError("local http server did not start")

        # ------------------------------------------------------------------
        # 0. 로컬 서버 정적 파일 확인
        # ------------------------------------------------------------------
        with urllib.request.urlopen(base_url, timeout=5) as r:
            html = r.read().decode("utf-8", "ignore")
        check("server.serves", "로컬 HTTP 서버가 index.html 서빙",
              "2027 연말정산" in html and 'id="calc-form"' in html and 'id="result-card"' in html, base_url)

        with urllib.request.urlopen(base_url + "config.js", timeout=5) as r:
            config_js = r.read().decode("utf-8", "ignore")
        ai_m = re.search(r"aiFinderBanner:\s*\{([\s\S]*?)\n\s*\}", config_js)
        ai_block = ai_m.group(1) if ai_m else ""
        check("config.aiFinder_active",
              "config.js aiFinderBanner 라이브 활성(enabled:true) + 지정 배지·제목·CTA·링크·noopener",
              bool(ai_block) and "enabled: true" in ai_block
              and "badge: 'N잡·연말정산 절세 다음 스텝'" in ai_block
              and "title: '본업 외 월 50만 원, 나에게 맞는 AI 부수익 루트 1분 진단'" in ai_block
              and "ctaLabel: '1분 무료 진단 해보기'" in ai_block
              and "url: 'https://koreansumilim.github.io/ai-income-finder/'" in ai_block
              and "rel: 'noopener'" in ai_block and "sponsored" not in ai_block,
              "aiFinderBanner → ai-income-finder")
        cm_m = re.search(r"coupangMidBanner:\s*\{([\s\S]*?)\n\s*\}", config_js)
        cm_block = cm_m.group(1) if cm_m else ""
        check("config.coupang_mid_active",
              "config.js coupangMidBanner 라이브 활성(enabled:true) + 지정 kicker·제목·설명·단축 링크·공식 대가성 문구",
              bool(cm_block) and "enabled: true" in cm_block
              and ("kicker: '" + MID_COUPANG_KICKER + "'") in cm_block
              and ("title: '" + MID_COUPANG_TITLE + "'") in cm_block
              and ("description: '" + MID_COUPANG_DESC + "'") in cm_block
              and ("disclosure: '" + OFFICIAL_COUPANG_DISCLOSURE + "'") in cm_block
              and ("url: '" + MID_COUPANG_URL + "'") in cm_block
              and ("ctaLabel: '" + MID_COUPANG_CTA + "'") in cm_block
              and "badge:" not in cm_block,
              "coupangMidBanner → " + MID_COUPANG_URL)
        cp_m = re.search(r"coupangBanner:\s*\{([\s\S]*?)\n\s*\}", config_js)
        cp_block = cp_m.group(1) if cp_m else ""
        check("config.coupang_active",
              "config.js coupangBanner 라이브 활성(enabled:true) + 지정 제목·설명·단축 링크·공식 대가성 문구",
              bool(cp_block) and "enabled: true" in cp_block
              and ("title: '" + COUPANG_TITLE + "'") in cp_block
              and ("description: '" + COUPANG_DESC + "'") in cp_block
              and ("disclosure: '" + OFFICIAL_COUPANG_DISCLOSURE + "'") in cp_block
              and ("url: '" + COUPANG_URL + "'") in cp_block
              and "ctaLabel: '쿠팡에서 보기'" in cp_block,
              "coupangBanner → " + COUPANG_URL)
        check("config.siteUrl",
              "config.js siteUrl이 배포 주소(koreansumilim.github.io/year-end-tax-calc/)로 설정",
              re.search(r"siteUrl:\s*'https://koreansumilim\.github\.io/year-end-tax-calc/'", config_js) is not None,
              "siteUrl OK")
        eg_m = re.search(r"ebookGuide:\s*\{([\s\S]*?)\n\s*\}", config_js)
        eg_block = eg_m.group(1) if eg_m else ""
        check("config.ebook_guide_active",
              "config.js ebookGuide 라이브 활성(enabled:true) + 2팀 전자책 제목·가격·링크·CTA·noopener(비스폰서)",
              bool(eg_block) and "enabled: true" in eg_block
              and ("title: '" + EBOOK_GUIDE_TITLE + "'") in eg_block
              and ("price: '" + EBOOK_GUIDE_PRICE + "'") in eg_block
              and ("url: '" + EBOOK_GUIDE_URL + "'") in eg_block
              and ("ctaLabel: '" + EBOOK_GUIDE_CTA + "'") in eg_block
              and "rel: 'noopener'" in eg_block and "sponsored" not in eg_block
              and "disclosure:" not in eg_block,
              "ebookGuide → " + EBOOK_GUIDE_URL)
        with urllib.request.urlopen(base_url + "robots.txt", timeout=5) as r:
            robots_txt = r.read().decode("utf-8", "ignore")
        check("static.robots", "robots.txt 존재 · 크롤링 허용 + Sitemap 주소",
              "User-agent" in robots_txt and "Allow: /" in robots_txt
              and "Sitemap: https://koreansumilim.github.io/year-end-tax-calc/sitemap.xml" in robots_txt,
              robots_txt.strip().replace("\n", " | ")[:120])
        with urllib.request.urlopen(base_url + "sitemap.xml", timeout=5) as r:
            sitemap_xml = r.read().decode("utf-8", "ignore")
        check("static.sitemap", "sitemap.xml 존재 · <loc> 배포 주소·lastmod 2026-12-20",
              "<loc>https://koreansumilim.github.io/year-end-tax-calc/</loc>" in sitemap_xml
              and "<lastmod>2026-12-20</lastmod>" in sitemap_xml and "<urlset" in sitemap_xml,
              "sitemap OK")
        check("static.nojekyll", ".nojekyll 파일 존재", os.path.exists(os.path.join(ROOT, ".nojekyll")), ".nojekyll")

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])

            # ================================================================
            # A. 데스크톱 1280 — 랜딩 · SEO · 초기 상태
            # ================================================================
            ctx_d = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
            ctx_d.add_init_script(NO_SMOOTH_SCROLL)
            ctx_d.grant_permissions(["clipboard-read", "clipboard-write"], origin=base_origin)
            page = ctx_d.new_page()
            tracker.attach(page, "desktop")
            page.goto(base_url, wait_until="networkidle")

            seo = page.evaluate(
                """() => {
                    const m = (sel) => { const el = document.querySelector(sel); return el ? (el.getAttribute('content') || el.getAttribute('href') || el.textContent) : null; };
                    const ld = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(s => { try { return JSON.parse(s.textContent); } catch(e) { return null; } }).filter(Boolean);
                    const faqLd = ld.find(x => x['@type'] === 'FAQPage');
                    const appLd = ld.find(x => x['@type'] === 'WebApplication');
                    return {
                        lang: document.documentElement.lang,
                        title: document.title,
                        desc: m('meta[name="description"]'),
                        keywords: m('meta[name="keywords"]'),
                        ogTitle: m('meta[property="og:title"]'),
                        ogDesc: m('meta[property="og:description"]'),
                        ogImage: m('meta[property="og:image"]'),
                        ogUrl: m('meta[property="og:url"]'),
                        ogType: m('meta[property="og:type"]'),
                        ogLocale: m('meta[property="og:locale"]'),
                        twCard: m('meta[name="twitter:card"]'),
                        twTitle: m('meta[name="twitter:title"]'),
                        canonical: m('link[rel="canonical"]'),
                        viewport: m('meta[name="viewport"]'),
                        faqCount: faqLd ? faqLd.mainEntity.length : 0,
                        faqValid: faqLd ? faqLd.mainEntity.every(q => q['@type'] === 'Question' && q.name && q.acceptedAnswer && q.acceptedAnswer['@type'] === 'Answer' && q.acceptedAnswer.text.length > 30) : false,
                        faqQuestions: faqLd ? faqLd.mainEntity.map(q => q.name) : [],
                        appLd: !!appLd,
                        appLdName: appLd ? appLd.name : '',
                        appLdUrl: appLd ? appLd.url : '',
                        ldCount: ld.length,
                        h1: document.querySelector('h1') ? document.querySelector('h1').innerText.replace(/\\s+/g, ' ') : '',
                        faqDetails: document.querySelectorAll('.faq-item').length,
                        faqSummaryTexts: Array.from(document.querySelectorAll('.faq-item summary')).map(s => s.textContent.trim()),
                        disclaimer: document.querySelector('#disclaimer-text') ? document.querySelector('#disclaimer-text').textContent.trim() : '',
                        officialLinks: Array.from(document.querySelectorAll('#disclaimer .official-links a')).map(a => a.href),
                        sourceItems: document.querySelectorAll('.source-list li').length,
                        sourceText: document.querySelector('#sources') ? document.querySelector('#sources').innerText.replace(/\\s+/g, ' ') : '',
                        footerText: document.querySelector('.site-footer') ? document.querySelector('.site-footer').innerText.replace(/\\s+/g, ' ') : '',
                        guideText: document.querySelector('#guide') ? document.querySelector('#guide').innerText.replace(/\\s+/g, ' ') : '',
                        aiSlotHidden: document.getElementById('ai-finder-slot').hidden,
                        aiSlotState: document.getElementById('ai-finder-slot').getAttribute('data-slot-state'),
                        aiBadge: document.querySelector('.promo-ai .promo-badge') ? document.querySelector('.promo-ai .promo-badge').textContent : '',
                        aiTitle: document.querySelector('.promo-ai .promo-title') ? document.querySelector('.promo-ai .promo-title').textContent : '',
                        aiDesc: document.querySelector('.promo-ai .promo-desc') ? document.querySelector('.promo-ai .promo-desc').textContent : '',
                        aiNote: document.querySelector('.promo-ai .promo-note') ? document.querySelector('.promo-ai .promo-note').textContent : '',
                        aiHref: document.getElementById('ai-finder-cta') ? document.getElementById('ai-finder-cta').getAttribute('href') : '',
                        aiTarget: document.getElementById('ai-finder-cta') ? document.getElementById('ai-finder-cta').getAttribute('target') : '',
                        aiRel: document.getElementById('ai-finder-cta') ? document.getElementById('ai-finder-cta').getAttribute('rel') : '',
                        aiCta: document.getElementById('ai-finder-cta') ? document.getElementById('ai-finder-cta').textContent.trim() : '',
                        aiRect: document.querySelector('.promo-ai') ? (() => { const r = document.querySelector('.promo-ai').getBoundingClientRect(); return {x: Math.round(r.x), top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}; })() : null,
                        cpHidden: document.getElementById('coupang-banner-slot').hidden,
                        cpState: document.getElementById('coupang-banner-slot').getAttribute('data-slot-state'),
                        cpBadge: document.querySelector('.promo-coupang .promo-badge') ? document.querySelector('.promo-coupang .promo-badge').textContent : '',
                        cpTitle: document.querySelector('.promo-coupang .promo-title') ? document.querySelector('.promo-coupang .promo-title').textContent : '',
                        cpDesc: document.querySelector('.promo-coupang .promo-desc') ? document.querySelector('.promo-coupang .promo-desc').textContent : '',
                        cpDisclosure: document.getElementById('coupang-disclosure') ? document.getElementById('coupang-disclosure').textContent : '',
                        cpHref: document.getElementById('coupang-cta') ? document.getElementById('coupang-cta').getAttribute('href') : '',
                        cpTarget: document.getElementById('coupang-cta') ? document.getElementById('coupang-cta').getAttribute('target') : '',
                        cpRel: document.getElementById('coupang-cta') ? document.getElementById('coupang-cta').getAttribute('rel') : '',
                        cpCta: document.getElementById('coupang-cta') ? document.getElementById('coupang-cta').textContent.trim() : '',
                        cpRect: document.querySelector('.promo-coupang') ? (() => { const r = document.querySelector('.promo-coupang').getBoundingClientRect(); return {x: Math.round(r.x), top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}; })() : null,
                        cmHidden: document.getElementById('coupang-mid-slot').hidden,
                        cmState: document.getElementById('coupang-mid-slot').getAttribute('data-slot-state'),
                        cmTag: document.querySelector('#coupang-mid-card') ? document.querySelector('#coupang-mid-card').tagName : '',
                        cmKicker: document.querySelector('.tip-pick .tip-pick-kicker') ? document.querySelector('.tip-pick .tip-pick-kicker').textContent : '',
                        cmTitle: document.querySelector('.tip-pick .tip-pick-title') ? document.querySelector('.tip-pick .tip-pick-title').textContent : '',
                        cmDesc: document.querySelector('.tip-pick .tip-pick-desc') ? document.querySelector('.tip-pick .tip-pick-desc').textContent : '',
                        cmDisclosure: document.getElementById('coupang-mid-disclosure') ? document.getElementById('coupang-mid-disclosure').textContent : '',
                        cmHref: document.getElementById('coupang-mid-card') ? document.getElementById('coupang-mid-card').getAttribute('href') : '',
                        cmTarget: document.getElementById('coupang-mid-card') ? document.getElementById('coupang-mid-card').getAttribute('target') : '',
                        cmRel: document.getElementById('coupang-mid-card') ? document.getElementById('coupang-mid-card').getAttribute('rel') : '',
                        cmCta: document.getElementById('coupang-mid-cta') ? document.getElementById('coupang-mid-cta').textContent.trim() : '',
                        cmPartner: document.getElementById('coupang-mid-card') ? document.getElementById('coupang-mid-card').textContent.includes('쿠팡 파트너스') : false,
                        cmBadgeCount: document.querySelectorAll('#coupang-mid-card .promo-badge').length,
                        egHidden: document.getElementById('ebook-guide-slot').hidden,
                        egState: document.getElementById('ebook-guide-slot').getAttribute('data-slot-state'),
                        egTag: document.querySelector('#ebook-guide-card') ? document.querySelector('#ebook-guide-card').tagName : '',
                        egKicker: document.querySelector('#ebook-guide-card .book-guide-kicker') ? document.querySelector('#ebook-guide-card .book-guide-kicker').textContent : '',
                        egTitle: document.querySelector('#ebook-guide-title') ? document.querySelector('#ebook-guide-title').textContent : '',
                        egDesc: document.querySelector('#ebook-guide-card .book-guide-desc') ? document.querySelector('#ebook-guide-card .book-guide-desc').textContent : '',
                        egPoints: Array.from(document.querySelectorAll('#ebook-guide-card .book-guide-points li')).map(x => x.textContent),
                        egPrice: document.querySelector('#ebook-guide-card .book-guide-price') ? document.querySelector('#ebook-guide-card .book-guide-price').textContent : '',
                        egNote: document.querySelector('#ebook-guide-card .book-guide-note') ? document.querySelector('#ebook-guide-card .book-guide-note').textContent : '',
                        egCta: document.getElementById('ebook-guide-cta') ? document.getElementById('ebook-guide-cta').textContent.trim() : '',
                        egHref: document.getElementById('ebook-guide-cta') ? document.getElementById('ebook-guide-cta').getAttribute('href') : '',
                        egTarget: document.getElementById('ebook-guide-cta') ? document.getElementById('ebook-guide-cta').getAttribute('target') : '',
                        egRel: document.getElementById('ebook-guide-cta') ? document.getElementById('ebook-guide-cta').getAttribute('rel') : '',
                        egText: document.getElementById('ebook-guide-card') ? document.getElementById('ebook-guide-card').textContent : '',
                        egRect: document.querySelector('#ebook-guide-card') ? (() => { const r = document.querySelector('#ebook-guide-card').getBoundingClientRect(); return {x: Math.round(r.x), top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}; })() : null,
                        calcGridRect: (() => { const r = document.querySelector('.calc-grid').getBoundingClientRect(); return {x: Math.round(r.x), top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}; })(),
                        tipsRect: (() => { const r = document.querySelector('#tips').getBoundingClientRect(); return {top: Math.round(r.top + window.scrollY)}; })(),
                        cmFootFont: document.querySelector('.tip-pick-foot') ? getComputedStyle(document.querySelector('.tip-pick-foot')).fontSize : '',
                        formCardRect: (() => { const r = document.querySelector('.form-card').getBoundingClientRect(); return {x: Math.round(r.x), top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}; })(),
                        resultCardRect: (() => { const r = document.getElementById('result-card').getBoundingClientRect(); return {x: Math.round(r.x), top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}; })(),
                        cmRect: document.querySelector('.tip-pick') ? (() => { const r = document.querySelector('.tip-pick').getBoundingClientRect(); return {x: Math.round(r.x), top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}; })() : null
                    };
                }"""
            )
            metrics["seo"] = seo
            check("seo.lang_title", "lang=ko · title에 2027·연말정산·계산기·환급·절세 포함",
                  seo["lang"] == "ko" and all(k in (seo["title"] or "") for k in ["2027", "연말정산", "계산기", "환급", "절세"]),
                  seo["title"])
            check("seo.description", "meta description 80~180자 · 핵심 키워드 포함",
                  80 <= len(seo["desc"] or "") <= 180 and all(k in (seo["desc"] or "") for k in ["2026년 귀속", "연말정산", "환급", "간이세액표"]),
                  f"{len(seo['desc'] or '')}자")
            check("seo.keywords", "meta keywords에 주요 검색어 포함",
                  all(k in (seo["keywords"] or "") for k in ["2027 연말정산 계산기", "연말정산 환급액", "월세 세액공제", "연금저축", "IRP", "신용카드 소득공제"]),
                  (seo["keywords"] or "")[:70])
            check("seo.og", "OG(type·title·description·image·locale·url) + Twitter 카드 + canonical",
                  seo["ogType"] == "website" and seo["ogTitle"] and seo["ogDesc"] and seo["ogImage"]
                  and seo["ogLocale"] == "ko_KR" and seo["ogUrl"] == DEPLOY_URL and seo["canonical"] == DEPLOY_URL
                  and seo["twCard"] == "summary_large_image" and seo["twTitle"],
                  f"{seo['ogTitle'][:36]} / {seo['ogImage']}")
            check("seo.viewport", "viewport 메타 존재", "width=device-width" in (seo["viewport"] or ""), seo["viewport"])
            check("seo.h1", "h1에 2027 연말정산·돌려받을까 문구", "2027 연말정산" in seo["h1"] and "돌려받을까" in seo["h1"], seo["h1"])
            check("seo.faq_jsonld", "JSON-LD FAQPage 10문항 + Question/Answer 구조 유효 + WebApplication",
                  seo["faqCount"] == 10 and seo["faqValid"] and seo["appLd"] and seo["appLdUrl"] == DEPLOY_URL,
                  f"FAQ {seo['faqCount']}문항 · LD {seo['ldCount']}개")
            check("seo.faq_match", "화면 FAQ(details) 10문항 질문이 JSON-LD와 정확히 일치",
                  seo["faqDetails"] == seo["faqCount"] and seo["faqSummaryTexts"] == seo["faqQuestions"],
                  f"화면 {seo['faqDetails']} / LD {seo['faqCount']}")
            check("content.disclaimer", "면책 문구가 요구 문구와 정확히 일치",
                  seo["disclaimer"] == REQUIRED_DISCLAIMER, seo["disclaimer"][:44] + "…")
            check("content.official_links", "국세청 홈택스 공식 링크 포함(홈택스·국세청·국세상담센터·정부24)",
                  any(h.startswith("https://www.hometax.go.kr") for h in seo["officialLinks"])
                  and any(h.startswith("https://www.nts.go.kr") for h in seo["officialLinks"])
                  and any(h.startswith("https://call.nts.go.kr") for h in seo["officialLinks"])
                  and any(h.startswith("https://www.gov.kr") for h in seo["officialLinks"]),
                  ", ".join(seo["officialLinks"]))
            check("content.sources", "출처 6건 · 기준일(2026년 12월 20일) · 소득세법·조세특례제한법 §126의2·§95의2·별표 2 명시",
                  seo["sourceItems"] == 6 and "2026년 12월 20일" in seo["sourceText"] and "제126조의2" in seo["sourceText"]
                  and "제95조의2" in seo["sourceText"] and "별표 2" in seo["sourceText"] and "기준일 2026.12.20" in seo["footerText"],
                  f"출처 {seo['sourceItems']}건")
            check("content.guide_2026", "가이드에 2026년 귀속 변경(자녀 카드 한도·월세 주말부부·2027년 시행 개정 구분) 명시",
                  "자녀 1명 350만" in seo["guideText"] and "주말부부" in seo["guideText"]
                  and "2027년 귀속(2028년 초 연말정산)" in seo["guideText"],
                  "guide OK")
            check("slots.default_ai_active", "기본 상태에서 aiFinderBanner 활성: 지정 배지·제목·CTA·링크(_blank/noopener·비스폰서)",
                  seo["aiSlotHidden"] is False and seo["aiSlotState"] == "active"
                  and seo["aiBadge"] == "N잡·연말정산 절세 다음 스텝"
                  and seo["aiTitle"] == "본업 외 월 50만 원, 나에게 맞는 AI 부수익 루트 1분 진단"
                  and seo["aiCta"] == "1분 무료 진단 해보기"
                  and seo["aiHref"] == "https://koreansumilim.github.io/ai-income-finder/"
                  and seo["aiTarget"] == "_blank" and "noopener" in seo["aiRel"] and "sponsored" not in seo["aiRel"]
                  and len(seo["aiDesc"]) > 20 and "무료" in seo["aiNote"],
                  f"{seo['aiTitle']} · {seo['aiHref']}")
            check("slots.default_coupang_active",
                  "기본 상태에서 coupangBanner 활성: 지정 배지·제목·설명·CTA·단축링크(_blank/noopener sponsored)·공식 대가성 문구",
                  seo["cpHidden"] is False and seo["cpState"] == "active"
                  and seo["cpBadge"] == "쿠팡 파트너스"
                  and seo["cpTitle"] == COUPANG_TITLE and seo["cpDesc"] == COUPANG_DESC
                  and seo["cpCta"] == "쿠팡에서 보기"
                  and seo["cpHref"] == COUPANG_URL and seo["cpTarget"] == "_blank"
                  and "noopener" in seo["cpRel"] and "sponsored" in seo["cpRel"]
                  and seo["cpDisclosure"] == OFFICIAL_COUPANG_DISCLOSURE,
                  f"{seo['cpTitle']} · {seo['cpHref']} · {seo['cpRel']}")
            check("slots.default_coupang_mid_active",
                  "기본 상태에서 coupangMidBanner 활성(입력 폼 바로 아래 · 첫 로드부터 노출): 지정 문구·카드 전체 링크(_blank/noopener sponsored)·공식 대가성 문구·11px 고지",
                  seo["cmHidden"] is False and seo["cmState"] == "active"
                  and seo["cmTag"] == "A"
                  and seo["cmKicker"] == MID_COUPANG_KICKER
                  and seo["cmTitle"] == MID_COUPANG_TITLE and seo["cmDesc"] == MID_COUPANG_DESC
                  and seo["cmCta"] == MID_COUPANG_CTA + " →"
                  and seo["cmHref"] == MID_COUPANG_URL and seo["cmTarget"] == "_blank"
                  and "noopener" in seo["cmRel"] and "sponsored" in seo["cmRel"]
                  and seo["cmPartner"] is True and seo["cmBadgeCount"] == 0
                  and seo["cmFootFont"] == "11px"
                  and seo["cmDisclosure"] == OFFICIAL_COUPANG_DISCLOSURE,
                  f"{seo['cmTitle']} · {seo['cmHref']} · {seo['cmRel']}")
            check("slots.default_coupang_mid_position",
                  "중간 쿠팡 팁 카드는 입력 폼 바로 아래(form-card bottom ≤ mid top ≤ +40px) · 같은 폭",
                  seo["formCardRect"] and seo["cmRect"]
                  and seo["cmRect"]["top"] >= seo["formCardRect"]["bottom"] - 1
                  and seo["cmRect"]["top"] - seo["formCardRect"]["bottom"] <= 40
                  and seo["cmRect"]["w"] == seo["formCardRect"]["w"],
                  f"form bottom={seo['formCardRect']['bottom'] if seo['formCardRect'] else None} / mid={seo['cmRect']}")
            check("slots.default_stack",
                  "기본 상태 두 배너 위아래 스택(겹침 없음): AI 진단기 위 · 쿠팡 배너 아래, 같은 폭",
                  seo["aiRect"] and seo["cpRect"]
                  and seo["aiRect"]["bottom"] <= seo["cpRect"]["top"]
                  and seo["aiRect"]["x"] == seo["cpRect"]["x"]
                  and seo["aiRect"]["w"] == seo["cpRect"]["w"]
                  and seo["cpRect"]["h"] > 80,
                  f"ai={seo['aiRect']} cp={seo['cpRect']}")
            check("slots.ebook_guide_active",
                  "기본 상태에서 ebookGuide(2팀 전자책) 활성: 카드형<article> · 지정 kicker·제목·가격·구성칩·CTA · 새 창 noopener(비스폰서) · 쿠팡 파트너스 문구 없음",
                  seo["egHidden"] is False and seo["egState"] == "active" and seo["egTag"] == "ARTICLE"
                  and seo["egKicker"] == "함께 보면 좋은 실전 가이드"
                  and seo["egTitle"] == EBOOK_GUIDE_TITLE and len(seo["egDesc"]) > 40
                  and seo["egPoints"] == ["실제 홈택스 화면 순서", "숨은 공제 7가지", "인쇄용 체크리스트"]
                  and seo["egPrice"] == EBOOK_GUIDE_PRICE and "크몽 전자책" in seo["egNote"]
                  and seo["egCta"] == EBOOK_GUIDE_CTA and seo["egHref"] == EBOOK_GUIDE_URL
                  and seo["egTarget"] == "_blank" and seo["egRel"] == "noopener"
                  and "쿠팡 파트너스" not in seo["egText"],
                  f"{seo['egTitle']} · {seo['egHref']} · {seo['egRel']}")
            check("slots.ebook_guide_position",
                  "전자책 가이드 카드는 계산기 그리드(결과 영역) 바로 아래·절세 체크리스트(#tips) 위 · 광고 슬롯과 분리",
                  seo["egRect"] and seo["calcGridRect"]
                  and seo["egRect"]["top"] >= seo["calcGridRect"]["bottom"] - 1
                  and seo["egRect"]["top"] - seo["calcGridRect"]["bottom"] <= 60
                  and seo["egRect"]["bottom"] <= seo["tipsRect"]["top"]
                  and seo["egRect"]["x"] == seo["calcGridRect"]["x"] and seo["egRect"]["w"] == seo["calcGridRect"]["w"]
                  and seo["egRect"]["h"] > 120,
                  f"grid bottom={seo['calcGridRect']['bottom']} / ebook top={seo['egRect']['top']} / tips top={seo['tipsRect']['top']}")

            # ---- 초기 화면/폼 기본값 ----
            init = page.evaluate(
                """() => {
                    const q = (s) => document.querySelector(s);
                    return {
                        direction: q('#result-card').getAttribute('data-direction'),
                        label: q('#result-label').textContent,
                        amountWon: q('#result-amount').getAttribute('data-won'),
                        amountText: q('#result-amount').textContent,
                        sub: q('#result-sub').textContent,
                        sumDet: q('#sum-determined').getAttribute('data-won'),
                        sumPre: q('#sum-prepaid').getAttribute('data-won'),
                        sumDiff: q('#sum-diff').getAttribute('data-won'),
                        chips: Array.from(document.querySelectorAll('#result-scenario .scenario-chip')).map(x => x.textContent),
                        dedRows: Array.from(document.querySelectorAll('#deduction-tbody tr')).map(tr => tr.getAttribute('data-key')),
                        dedAmounts: Array.from(document.querySelectorAll('#deduction-tbody tr td.amount-cell')).map(td => Number(td.getAttribute('data-won'))),
                        dedTotal: q('#deduction-total').getAttribute('data-won'),
                        taxbase: q('#taxbase-value').getAttribute('data-won'),
                        taxrate: q('#tax-rate-value').textContent,
                        calcTax: q('#calculated-tax').getAttribute('data-won'),
                        credRows: Array.from(document.querySelectorAll('#credit-tbody tr')).map(tr => tr.getAttribute('data-key')),
                        credAmounts: Array.from(document.querySelectorAll('#credit-tbody tr td.amount-cell')).map(td => Number(td.getAttribute('data-won'))),
                        credTotal: q('#credit-total').getAttribute('data-won'),
                        nat: q('#determined-national').getAttribute('data-won'),
                        local: q('#determined-local').getAttribute('data-won'),
                        det: q('#determined-total').getAttribute('data-won'),
                        prepaid: q('#result-prepaid').getAttribute('data-won'),
                        prepaidNote: q('#prepaid-note').textContent,
                        estPreview: q('#prepaid-estimate-preview').textContent,
                        tips: Array.from(document.querySelectorAll('#tips-list .tip-item')).map(li => li.textContent),
                        notices: Array.from(document.querySelectorAll('#result-notices .notice-item')).map(x => x.textContent),
                        gross: q('#gross').value,
                        family: q('#family').value,
                        children20: q('#children20').value,
                        children9: q('#children9').value,
                        rent: q('#rent').value,
                        ps: q('#pension-savings').value,
                        cultureFieldHidden: q('#culture-field').hidden,
                        manualWrapHidden: q('#prepaid-manual-wrap').hidden,
                        estWrapHidden: q('#prepaid-estimate-wrap').hidden,
                        copyBtn: !!q('#copy-result'), linkBtn: !!q('#copy-link')
                    };
                }"""
            )
            metrics["initial"] = init
            check("default.result", "기본 상태: 예상 환급액 863,067원 · direction=refund · 라벨 '예상 환급액'",
                  init["direction"] == "refund" and init["label"] == "예상 환급액"
                  and init["amountWon"] == "863067" and init["amountText"] == "863,067",
                  f"{init['amountText']}원 · {init['sub']}")
            check("default.summary", "요약 3칸: 결정세액 566,757 · 기납부 1,429,824 · 차액 +863,067",
                  init["sumDet"] == "566757" and init["sumPre"] == "1429824" and init["sumDiff"] == "863067",
                  f"{init['sumDet']} / {init['sumPre']} / {init['sumDiff']}")
            check("default.deduction_table", "소득공제 표 6행(earned·basic·pension·insurance·card·jeonse), 합계 22,658,440 · 과세표준 27,341,560 · 산출세액 2,841,234(15% 구간)",
                  init["dedRows"] == ["earned", "basic", "pension", "insurance", "card", "jeonse"]
                  and init["dedAmounts"] == [12250000, 4500000, 2374920, 2483520, 1050000, 0]
                  and init["dedTotal"] == "22658440" and init["taxbase"] == "27341560"
                  and init["calcTax"] == "2841234" and "15%" in init["taxrate"],
                  f"{init['dedRows']} · {init['taxrate']}")
            check("default.credit_table", "세액공제 표 5행(근로660,000·자녀250,000·연금600,000·월세816,000·기타0), 합계 2,326,000 · 결정세액 566,757",
                  init["credRows"] == ["earnedCredit", "childCredit", "pensionCredit", "rentCredit", "otherCredit"]
                  and init["credAmounts"] == [660000, 250000, 600000, 816000, 0]
                  and init["credTotal"] == "2326000" and init["nat"] == "515234" and init["local"] == "51523" and init["det"] == "566757",
                  f"{init['credAmounts']} → {init['det']}")
            check("default.prepaid_estimate", "기납부 간이세액표 추정 1,429,824원(월 108,320 → 지방세 포함 119,152×12)",
                  init["prepaid"] == "1429824" and "간이세액표" in init["prepaidNote"]
                  and "추정 기납부세액 1,429,824원" in init["estPreview"],
                  init["estPreview"])
            check("default.tips", "기본 상태 절세 팁: 연금·월세 등 동적 팁 노출(2건 이상)",
                  len(init["tips"]) >= 2 and any("연금저축" in t for t in init["tips"]),
                  f"{len(init['tips'])}건 · {init['tips'][0][:50] if init['tips'] else ''}")
            check("default.form", "폼 기본값: 총급여 50,000,000 · 가족 3 · 자녀(20세 이하) 1 · 자녀세액 1 · 월세 4,800,000 · 연금저축 4,000,000 · 추정 모드",
                  init["gross"] == "50000000" and init["family"] == "3" and init["children20"] == "1"
                  and init["children9"] == "1" and init["rent"] == "4800000" and init["ps"] == "4000000"
                  and init["manualWrapHidden"] is True and init["estWrapHidden"] is False
                  and init["cultureFieldHidden"] is False and init["copyBtn"] and init["linkBtn"],
                  f"gross {init['gross']} / family {init['family']}")

            # ================================================================
            # B. 계산 로직 정확도 (Python 독립 구현 + 리터럴 기대값)
            # ================================================================
            cases = pure_cases()
            payload = [{"id": c["id"], "input": c["input"]} for c in cases]
            raw_results = page.evaluate(
                """(payload) => {
                    const out = {};
                    for (const c of payload) {
                        const r = window.TaxCalc.calculate(c.input);
                        out[c.id] = {
                            earned: r.deductions.earned, basic: r.deductions.basic,
                            nationalPension: r.deductions.nationalPension, socialInsurance: r.deductions.socialInsurance,
                            card: r.deductions.card, cardRaw: r.deductions.cardDetail.raw,
                            cardBaseLimit: r.deductions.cardDetail.baseLimit, cardAddBasis: r.deductions.cardDetail.addBasis,
                            jeonse: r.deductions.jeonse, dedTotal: r.deductions.total,
                            taxable: r.taxableBase, calc: r.calculatedTax, rate: r.taxRate, label: r.taxRateLabel,
                            ec: r.credits.earned, child: r.credits.child, pElig: r.credits.pensionEligible,
                            pCredit: r.credits.pension, rentBase: r.credits.rentBase, rentRate: r.credits.rentRate,
                            rentCredit: r.credits.rent, other: r.credits.other, creditsTotal: r.credits.total,
                            used: r.credits.used, nat: r.determined.national, local: r.determined.local,
                            det: r.determined.total, prepaid: r.prepaid.amount, diff: r.diff, direction: r.direction,
                            whMonthlyTax: r.prepaid.estimate.monthlyTax, whAnnual: r.prepaid.estimate.annual,
                            normFamily: r.input.family, normChildren20: r.input.children20, normChildren9: r.input.children9
                        };
                    }
                    return out;
                }""",
                payload,
            )
            metrics["pure_cases"] = len(cases)
            failed_pure = []
            for c in cases:
                got = raw_results.get(c["id"], {})
                exp = p_calc(c["input"])
                diffs = []
                # Python 독립 구현과 전 필드 대조
                for key in ["earned", "basic", "nationalPension", "socialInsurance", "card", "cardRaw",
                            "cardBaseLimit", "cardAddBasis", "jeonse", "dedTotal", "taxable", "calc", "label",
                            "ec", "child", "pElig", "pCredit", "rentBase", "rentCredit", "other", "creditsTotal",
                            "used", "nat", "local", "det", "prepaid", "diff", "direction", "whMonthlyTax", "whAnnual"]:
                    if got.get(key) != exp.get(key):
                        diffs.append(f"{key} {got.get(key)} != {exp.get(key)}")
                # 손계산 리터럴 기대값 추가 대조
                for key, val in (c["expect"] or {}).items():
                    if got.get(key) != val:
                        diffs.append(f"literal {key} {got.get(key)} != {val}")
                if diffs:
                    failed_pure.append(f"{c['id']}: {'; '.join(diffs[:4])}")
                check(f"calc.{c['id']}", c["name"], not diffs, "일치" if not diffs else " | ".join(diffs[:4]))
            metrics["pure_failed"] = failed_pure

            # 회계 검산 (전 케이스)
            consistency = page.evaluate(
                """(payload) => {
                    const bad = [];
                    for (const c of payload) {
                        const r = window.TaxCalc.calculate(c.input);
                        const d = r.deductions;
                        const sumDed = d.earned + d.basic + d.nationalPension + d.socialInsurance + d.card + d.jeonse;
                        if (Math.abs(sumDed - d.total) > 0) bad.push(c.id + ' dedSum');
                        const c2 = r.credits;
                        const sumCred = c2.earned + c2.child + c2.pension + c2.rent + c2.other;
                        if (sumCred !== c2.total) bad.push(c.id + ' credSum');
                        if (Math.max(0, r.calculatedTax - Math.min(c2.total, r.calculatedTax)) !== r.determined.national) bad.push(c.id + ' nat');
                        if (r.determined.national + r.determined.local !== r.determined.total) bad.push(c.id + ' detTotal');
                        if (r.prepaid.amount - r.determined.total !== r.diff) bad.push(c.id + ' diff');
                        const dir = r.diff > 0 ? 'refund' : (r.diff < 0 ? 'extra' : 'even');
                        if (dir !== r.direction) bad.push(c.id + ' dir');
                        if (r.taxableBase > Math.max(0, r.input.gross - d.total + d.addBack)) bad.push(c.id + ' taxable');
                    }
                    return bad;
                }""",
                payload,
            )
            check("calc.consistency", "전 케이스 회계 검산: 소득공제 합=합계 · 세액공제 합=합계 · 결정세액=산출−공제 · 차액=기납부−결정세액",
                  len(consistency) == 0, ", ".join(consistency[:5]) or f"{len(cases)}건 모두 일치")

            # 연금계좌 공제율(지방세 포함) 안내·표시 확인
            rate_info = page.evaluate(
                """() => {
                    const r1 = window.TaxCalc.calculate({gross: 55000000, family: 1, pensionSavings: 6000000, irp: 3000000});
                    const r2 = window.TaxCalc.calculate({gross: 55000001, family: 1, pensionSavings: 6000000, irp: 3000000});
                    return {lowRate: r1.credits.pensionRate, lowCredit: r1.credits.pension, highRate: r2.credits.pensionRate, highCredit: r2.credits.pension};
                }"""
            )
            check("calc.pension_rates", "연금계좌 세액공제율: 5,500만 이하 15%(지방세 포함 16.5%)·초과 12%(13.2%)",
                  rate_info == {"lowRate": 0.15, "lowCredit": 1350000, "highRate": 0.12, "highCredit": 1080000},
                  json.dumps(rate_info, ensure_ascii=False))

            # 공유 텍스트 빌더
            share_text = page.evaluate(
                """() => {
                    const r = window.TaxCalc.calculate({gross: 50000000, family: 3, children20: 1, children9: 1, credit: 12000000, debit: 4000000, rent: 4800000, pensionSavings: 4000000});
                    return window.TaxCalc.buildShareText(r, 'https://example.com/tax/?g=50000000');
                }"""
            )
            check("share.text_builder", "공유 텍스트: 환급액·결정세액·기납부·과세표준·공제 내역·절세 팁·기준일·링크·해시태그 포함",
                  all(k in share_text for k in ["863,067원", "결정세액", "566,757원", "기납부세액", "1,429,824원", "과세표준", "27,341,560원",
                                                "신용카드", "월세", "2026-12-20", "https://example.com/tax/?g=50000000", "#2027연말정산"]),
                  share_text.split("\n")[0] + " … " + str(len(share_text)) + "자")

            # ================================================================
            # C. DOM 입력 → 결과 반영 E2E
            # ================================================================
            # C1. 총급여 빠른 선택 칩: 8,000만 원 → 문화체육 필드 숨김 + 값 재계산
            page.click('.chip[data-gross="80000000"]')
            page.wait_for_function("() => document.querySelector('#gross').value === '80000000' && document.querySelector('#culture-field').hidden === true")
            page.wait_for_timeout(250)
            c1 = page.evaluate(
                """() => ({
                    gross: document.querySelector('#gross').value,
                    cultureHidden: document.querySelector('#culture-field').hidden,
                    cultureNoteHidden: document.querySelector('#culture-limit-note').hidden,
                    amountWon: document.querySelector('#result-amount').getAttribute('data-won'),
                    direction: document.querySelector('#result-card').getAttribute('data-direction'),
                    taxrate: document.querySelector('#tax-rate-value').textContent,
                    calcTax: document.querySelector('#calculated-tax').getAttribute('data-won'),
                    notice: document.querySelector('#result-notices').innerText.replace(/\\s+/g, ' ')
                })"""
            )
            check("dom.gross_chip_80m", "DOM: 8,000만 원 칩 클릭 → 총급여 반영 · 총급여 7,000만 초과로 문화체육 입력 숨김 안내",
                  c1["gross"] == "80000000" and c1["cultureHidden"] is True and c1["cultureNoteHidden"] is False,
                  f"{c1['direction']} {c1['amountWon']} · {c1['taxrate']}")
            exp80 = page.evaluate("() => { const r = window.TaxCalc.calculate({gross: 80000000, family: 3, children20: 1, children9: 1, credit: 12000000, debit: 4000000, rent: 4800000, pensionSavings: 4000000}); return {amt: Math.abs(r.diff), dir: r.direction, calc: r.calculatedTax}; }")
            check("dom.gross_chip_80m_value", "DOM: 8,000만 원 결과가 계산 엔진과 일치",
                  c1["amountWon"] == str(exp80["amt"]) and c1["direction"] == exp80["dir"] and c1["calcTax"] == str(exp80["calc"]),
                  f"{c1['amountWon']} = {exp80}")

            # C2. 초기화 → 기본값 복귀 (환급 863,067원)
            page.click("#calc-reset")
            wait_amount(page, "refund", 863067)
            c2 = page.evaluate(
                """() => ({
                    gross: document.querySelector('#gross').value,
                    family: document.querySelector('#family').value,
                    rent: document.querySelector('#rent').value,
                    cultureHidden: document.querySelector('#culture-field').hidden,
                    toast: document.querySelector('#toast').textContent,
                    mode: document.querySelector('input[name="prepaidMode"]:checked').value
                })"""
            )
            check("dom.reset", "DOM: 초기화 → 기본값 복귀(5,000만·가족 3·월세 480만·문화체육 표시·추정 모드) + 토스트",
                  c2["gross"] == "50000000" and c2["family"] == "3" and c2["rent"] == "4800000"
                  and c2["cultureHidden"] is False and c2["mode"] == "estimate" and "되돌렸어요" in c2["toast"],
                  f"{c2['gross']} / {c2['toast']}")

            # C3. 스테퍼: 부양가족 +1 → 4명
            page.click('.step-btn[data-step="family"][data-delta="1"]')
            page.wait_for_timeout(250)
            c3 = page.evaluate("() => ({family: document.querySelector('#family').value, basic: document.querySelector('#deduction-tbody tr[data-key=\\'basic\\'] td').getAttribute('data-won')})")
            check("dom.stepper_family", "DOM: 부양가족 스테퍼 +1 → 4명 · 인적공제 6,000,000원",
                  c3["family"] == "4" and c3["basic"] == "6000000", c3)
            page.click('.step-btn[data-step="family"][data-delta="-1"]')
            page.wait_for_timeout(250)

            # C4. 기납부세액 직접 입력 전환 → 0원 입력 → 추가납부 방향
            page.check('input[name="prepaidMode"][value="manual"]')
            page.wait_for_timeout(200)
            c4a = page.evaluate("() => ({manualHidden: document.querySelector('#prepaid-manual-wrap').hidden, estHidden: document.querySelector('#prepaid-estimate-wrap').hidden})")
            page.fill("#prepaid-amount", "0")
            page.wait_for_timeout(300)
            c4 = page.evaluate(
                """() => ({
                    label: document.querySelector('#result-label').textContent,
                    direction: document.querySelector('#result-card').getAttribute('data-direction'),
                    amount: document.querySelector('#result-amount').getAttribute('data-won'),
                    det: document.querySelector('#determined-total').getAttribute('data-won'),
                    note: document.querySelector('#prepaid-note').textContent,
                    prepaid: document.querySelector('#result-prepaid').getAttribute('data-won')
                })"""
            )
            check("dom.prepaid_manual_toggle", "DOM: 기납부 '직접 입력' 전환 시 입력칸 표시·추정칸 숨김",
                  c4a["manualHidden"] is False and c4a["estHidden"] is True, c4a)
            check("dom.prepaid_manual_zero", "DOM: 기납부 0원 직접 입력 → '예상 추가납부액' = 결정세액 566,757원",
                  c4["label"] == "예상 추가납부액" and c4["direction"] == "extra"
                  and c4["amount"] == "566757" and c4["det"] == "566757" and c4["prepaid"] == "0",
                  f"{c4['label']} {c4['amount']} ({c4['note']})")
            # 직접 입력: 1,000,000원 → 환급 433,243원
            page.fill("#prepaid-amount", "1000000")
            page.wait_for_timeout(300)
            c5 = page.evaluate("() => ({label: document.querySelector('#result-label').textContent, amount: document.querySelector('#result-amount').getAttribute('data-won'), direction: document.querySelector('#result-card').getAttribute('data-direction')})")
            check("dom.prepaid_manual_refund", "DOM: 기납부 1,000,000원 직접 입력 → 예상 환급액 433,243원",
                  c5["label"] == "예상 환급액" and c5["amount"] == "433243" and c5["direction"] == "refund", c5)
            page.check('input[name="prepaidMode"][value="estimate"]')
            page.wait_for_timeout(250)

            # C6. 월세 0 · 연금 0 · 카드만 있는 차선 결과(추가납부) — 시나리오 입력
            page.fill("#rent", "0")
            page.fill("#pension-savings", "0")
            page.wait_for_timeout(300)
            c6 = page.evaluate("() => ({diff: document.querySelector('#result-amount').getAttribute('data-won'), dir: document.querySelector('#result-card').getAttribute('data-direction'), label: document.querySelector('#result-label').textContent})")
            check("dom.no_rent_pension", "DOM: 월세·연금 0 입력 → 기납부 1,429,824 < 결정세액 → '추가납부' 방향 전환",
                  c6["label"] == "예상 추가납부액" and c6["dir"] == "extra", c6)
            page.click("#calc-reset")
            wait_amount(page, "refund", 863067)

            # C7. 문화체육 입력 (총급여 5,000만 이하) → 카드 공제 반영 확인
            page.fill("#culture", "10000000")
            page.fill("#credit", "10000000")
            page.fill("#debit", "0")
            page.wait_for_timeout(300)
            c7 = page.evaluate("() => ({card: document.querySelector('#deduction-tbody tr[data-key=\\'card\\'] td').getAttribute('data-won'), hint: document.querySelector('#deduction-tbody tr[data-key=\\'card\\'] .row-hint').textContent})")
            check("dom.culture_input", "DOM: 문화체육 1,000만 입력(신용 1,000만) → 카드 소득공제 2,250,000원",
                  c7["card"] == "2250000", f"{c7['card']} · {c7['hint']}")
            page.click("#calc-reset")
            wait_amount(page, "refund", 863067)

            # ================================================================
            # D. 공유 기능
            # ================================================================
            page.click("#copy-result")
            page.wait_for_timeout(250)
            copied = page.evaluate("() => navigator.clipboard.readText()")
            toast1 = page.evaluate("() => ({hidden: document.querySelector('#toast').hidden, text: document.querySelector('#toast').textContent})")
            check("share.copy_result", "결과 복사: 클립보드에 환급액·결정세액·기납부·과세표준·해시태그·링크 포함 + 토스트",
                  "863,067원" in copied and "566,757원" in copied and "1,429,824원" in copied
                  and "27,341,560원" in copied and "#2027연말정산" in copied
                  and (DEPLOY_URL + "?") in copied and "g=50000000" in copied
                  and toast1["hidden"] is False and "복사했어요" in toast1["text"],
                  f"{len(copied)}자 · {copied.splitlines()[0]}")
            metrics["copied_text"] = copied

            page.click("#copy-link")
            page.wait_for_timeout(250)
            shared_url = page.evaluate("() => navigator.clipboard.readText()").strip()
            check("share.copy_link", "결과 링크 복사: 현재 조건이 쿼리로 담긴 절대 URL",
                  shared_url.startswith(DEPLOY_URL + "?") and "g=50000000" in shared_url and "f=3" in shared_url
                  and "c20=1" in shared_url and "c9=1" in shared_url and "rent=4800000" in shared_url
                  and "ps=4000000" in shared_url and "pm=estimate" in shared_url,
                  shared_url)

            # 공유 링크 재진입: 다른 조건(총급여 6,000만·월세 600만·연금저축 600만)으로 링크 복사 → 새 페이지 복원
            page.fill("#gross", "60000000")
            page.fill("#rent", "6000000")
            page.fill("#pension-savings", "6000000")
            page.wait_for_timeout(300)
            before = page.evaluate("() => ({diff: document.querySelector('#result-amount').getAttribute('data-won'), dir: document.querySelector('#result-card').getAttribute('data-direction')})")
            page.click("#copy-link")
            page.wait_for_timeout(250)
            shared_url2 = page.evaluate("() => navigator.clipboard.readText()").strip()
            local_shared = base_url + "?" + shared_url2.split("?", 1)[1]
            page2 = ctx_d.new_page()
            tracker.attach(page2, "share-restore")
            page2.goto(local_shared, wait_until="networkidle")
            page2.wait_for_timeout(250)
            restored = page2.evaluate(
                """() => ({
                    gross: document.querySelector('#gross').value, rent: document.querySelector('#rent').value,
                    ps: document.querySelector('#pension-savings').value,
                    diff: document.querySelector('#result-amount').getAttribute('data-won'),
                    dir: document.querySelector('#result-card').getAttribute('data-direction'),
                    label: document.querySelector('#result-label').textContent
                })"""
            )
            check("share.link_restore", "공유 링크 재진입: 입력값(총급여 6,000만·월세 600만·연금 600만)과 결과 완전 복원",
                  restored["gross"] == "60000000" and restored["rent"] == "6000000" and restored["ps"] == "6000000"
                  and restored["diff"] == before["diff"] and restored["dir"] == before["dir"],
                  json.dumps(restored, ensure_ascii=False))
            page2.close()

            # FAQ 토글
            page.click("#calc-reset")
            wait_amount(page, "refund", 863067)
            faq_toggle = page.evaluate(
                """() => {
                    const items = Array.from(document.querySelectorAll('.faq-item'));
                    const second = items[1];
                    const before = second.open;
                    second.querySelector('summary').click();
                    const after = second.open;
                    return {before, after, firstOpen: items[0].open};
                }"""
            )
            check("faq.toggle", "FAQ 아코디언 토글 동작(클릭 시 열림)", faq_toggle["before"] is False and faq_toggle["after"] is True, faq_toggle)

            # ================================================================
            # E. 레이아웃(데스크톱 1280) + 스크린샷
            # ================================================================
            page.evaluate("() => window.scrollTo(0, 0)")
            hide_toast(page)
            page.wait_for_timeout(150)
            ov_d = overflow_info(page)
            metrics["overflow_desktop_initial"] = ov_d
            check("layout.desktop_initial", "데스크톱 1280px 초기: 가로 스크롤 0",
                  ov_d["docScrollWidth"] <= ov_d["innerWidth"] and ov_d["bodyScrollWidth"] <= ov_d["innerWidth"] and not ov_d["offenders"],
                  f"scrollWidth {ov_d['docScrollWidth']} / {ov_d['innerWidth']}")
            page.screenshot(path=os.path.join(PREVIEWS, "landing.png"))

            # 대표 결과 캡처: 화면의 계산 섹션
            page.evaluate("() => document.querySelector('#calc').scrollIntoView({block: 'start'})")
            page.evaluate("() => window.scrollBy(0, -70)")
            page.wait_for_timeout(150)
            page.screenshot(path=os.path.join(PREVIEWS, "result.png"))
            # 결과 카드 전체 캡처 (sticky 헤더 해제 후)
            page.evaluate("() => { const h = document.querySelector('.site-header'); h.style.position = 'static'; }")
            page.locator("#result-card").screenshot(path=os.path.join(PREVIEWS, "result_full.png"))
            page.evaluate("() => { const h = document.querySelector('.site-header'); h.style.position = ''; }")
            ov_d2 = overflow_info(page)
            check("layout.desktop_result", "데스크톱 1280px 결과 화면: 가로 스크롤 0",
                  ov_d2["docScrollWidth"] <= ov_d2["innerWidth"] and not ov_d2["offenders"],
                  f"scrollWidth {ov_d2['docScrollWidth']} / {ov_d2['innerWidth']}")

            # 하단 기본 슬롯(진단기 배너 활성 · 쿠팡 배너 활성) 캡처
            page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
            hide_toast(page)
            page.wait_for_timeout(150)
            page.screenshot(path=os.path.join(PREVIEWS, "slots_default.png"))

            # ================================================================
            # F. config.js 슬롯 활성화 테스트 (aiFinderBanner + coupangBanner 스택)
            # ================================================================
            cfg_js = """
            window.TAX_CALC_CONFIG = {
              siteName: '2027 연말정산 환급액 계산기',
              siteUrl: 'https://example.github.io/year-end-tax-calc/',
              aiFinderBanner: { enabled: true, badge: 'N잡·연말정산 절세 다음 스텝', title: '본업 외 월 50만 원, 나에게 맞는 AI 부수익 루트 1분 진단', description: '테스트 설명', bullets: [], note: '무료 · 회원가입 없음', ctaLabel: '1분 무료 진단 해보기', url: 'https://koreansumilim.github.io/ai-income-finder/', rel: 'noopener' },
              coupangBanner: { enabled: true, badge: '쿠팡 파트너스', title: '연말정산 준비물 · 절세 가계부 바로 보기', description: '테스트 배너 설명', imageUrl: '', ctaLabel: '쿠팡에서 보기', url: 'https://link.coupang.com/example', disclosure: '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.' }
            };
            """
            ctx_cfg = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
            ctx_cfg.add_init_script(NO_SMOOTH_SCROLL)
            ctx_cfg.route("**/config.js", lambda route: route.fulfill(status=200, content_type="application/javascript; charset=utf-8", body=cfg_js))
            page_cfg = ctx_cfg.new_page()
            tracker.attach(page_cfg, "config-active")
            page_cfg.goto(base_url, wait_until="networkidle")
            cfg = page_cfg.evaluate(
                """() => {
                    const ai = document.querySelector('#ai-finder-slot');
                    const cp = document.querySelector('#coupang-banner-slot');
                    const a = document.querySelector('#ai-finder-cta');
                    const b = document.querySelector('#coupang-cta');
                    const ar = document.querySelector('.promo-ai').getBoundingClientRect();
                    const cr = document.querySelector('.promo-coupang').getBoundingClientRect();
                    return {
                        aiHidden: ai.hidden, aiState: ai.getAttribute('data-slot-state'),
                        cpHidden: cp.hidden, cpState: cp.getAttribute('data-slot-state'),
                        aiTitle: document.querySelector('.promo-ai .promo-title').textContent,
                        aiHref: a.getAttribute('href'), aiTarget: a.getAttribute('target'), aiRel: a.getAttribute('rel'), aiText: a.textContent.trim(),
                        cpTitle: document.querySelector('.promo-coupang .promo-title').textContent,
                        cpHref: b.getAttribute('href'), cpTarget: b.getAttribute('target'), cpRel: b.getAttribute('rel'), cpText: b.textContent.trim(),
                        cpDisclosure: document.querySelector('#coupang-disclosure').textContent,
                        aiRect: {x: Math.round(ar.x), top: Math.round(ar.top), bottom: Math.round(ar.bottom), w: Math.round(ar.width), h: Math.round(ar.height)},
                        cpRect: {x: Math.round(cr.x), top: Math.round(cr.top), bottom: Math.round(cr.bottom), w: Math.round(cr.width), h: Math.round(cr.height)},
                        midHidden: document.querySelector('#coupang-mid-slot').hidden,
                        midState: document.querySelector('#coupang-mid-slot').getAttribute('data-slot-state'),
                        egHidden: document.getElementById('ebook-guide-slot').hidden,
                        egState: document.getElementById('ebook-guide-slot').getAttribute('data-slot-state'),
                        canonical: document.querySelector('link[rel="canonical"]').getAttribute('href'),
                        ogUrl: document.querySelector('meta[property="og:url"]').getAttribute('content'),
                        ogImage: document.querySelector('meta[property="og:image"]').getAttribute('content'),
                        appLdUrl: JSON.parse(Array.from(document.querySelectorAll('script[type="application/ld+json"]')).find(s => JSON.parse(s.textContent)['@type'] === 'WebApplication').textContent).url,
                        overflow: document.documentElement.scrollWidth + '/' + window.innerWidth
                    };
                }"""
            )
            metrics["config_active"] = cfg
            check("slots.ai_active", "config.js aiFinderBanner 활성 시 배너 노출(제목·CTA·새 창 noopener 링크)",
                  cfg["aiHidden"] is False and cfg["aiState"] == "active" and cfg["aiTitle"] == "본업 외 월 50만 원, 나에게 맞는 AI 부수익 루트 1분 진단"
                  and cfg["aiHref"] == "https://koreansumilim.github.io/ai-income-finder/" and cfg["aiTarget"] == "_blank"
                  and cfg["aiRel"] == "noopener" and cfg["aiText"] == "1분 무료 진단 해보기",
                  f"{cfg['aiTitle']} · {cfg['aiHref']}")
            check("slots.coupang_active", "config.js coupangBanner 활성화 시 배너 + 공식 대가성 문구 + sponsored 링크 노출",
                  cfg["cpHidden"] is False and cfg["cpState"] == "active" and cfg["cpTitle"] == "연말정산 준비물 · 절세 가계부 바로 보기"
                  and cfg["cpHref"] == "https://link.coupang.com/example" and cfg["cpTarget"] == "_blank"
                  and "noopener" in cfg["cpRel"] and "sponsored" in cfg["cpRel"]
                  and cfg["cpDisclosure"] == OFFICIAL_COUPANG_DISCLOSURE and cfg["cpText"] == "쿠팡에서 보기",
                  cfg["cpDisclosure"][:40] + "…")
            check("slots.custom_config_mid_off", "coupangMidBanner 미설정 시 중간 슬롯은 숨겨짐(slot-state=off)",
                  cfg["midHidden"] is True and cfg["midState"] == "off",
                  f"hidden={cfg['midHidden']} state={cfg['midState']}")
            check("slots.custom_config_ebook_off", "ebookGuide 미설정 시 전자책 가이드 슬롯은 숨겨짐(slot-state=off)",
                  cfg["egHidden"] is True and cfg["egState"] == "off",
                  f"hidden={cfg['egHidden']} state={cfg['egState']}")
            check("slots.stack_order", "두 배너가 위아래로 쌓이고 겹침 없음(진단기 배너 위 · 쿠팡 배너 아래, 같은 너비·분리 간격)",
                  cfg["aiRect"]["bottom"] <= cfg["cpRect"]["top"] and cfg["aiRect"]["x"] == cfg["cpRect"]["x"]
                  and cfg["aiRect"]["w"] == cfg["cpRect"]["w"] and cfg["aiRect"]["h"] > 80 and cfg["cpRect"]["h"] > 80,
                  f"ai={cfg['aiRect']} cp={cfg['cpRect']}")
            check("config.siteUrl_meta", "siteUrl 설정 시 canonical·og:url·og:image·JSON-LD url 절대 주소로 반영",
                  cfg["canonical"] == "https://example.github.io/year-end-tax-calc/"
                  and cfg["ogUrl"] == "https://example.github.io/year-end-tax-calc/"
                  and cfg["ogImage"] == "https://example.github.io/year-end-tax-calc/previews/og.png"
                  and cfg["appLdUrl"] == "https://example.github.io/year-end-tax-calc/",
                  cfg["ogImage"])
            check("slots.active_overflow", "슬롯 활성화 상태에서도 데스크톱 가로 스크롤 0", cfg["overflow"] == "1280/1280", cfg["overflow"])
            page_cfg.evaluate("() => document.querySelector('#coupang-banner-slot').scrollIntoView({block: 'center'})")
            hide_toast(page_cfg)
            page_cfg.wait_for_timeout(120)
            page_cfg.screenshot(path=os.path.join(PREVIEWS, "slots_active.png"))
            ctx_cfg.close()

            # ================================================================
            # G. 모바일 390px
            # ================================================================
            ctx_m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            ctx_m.add_init_script(NO_SMOOTH_SCROLL)
            ctx_m.grant_permissions(["clipboard-read", "clipboard-write"], origin=base_origin)
            pm = ctx_m.new_page()
            tracker.attach(pm, "mobile")
            pm.goto(base_url, wait_until="networkidle")
            wait_amount(pm, "refund", 863067)
            ov_m0 = overflow_info(pm)
            metrics["overflow_mobile_initial"] = ov_m0
            check("layout.mobile_initial", "모바일 390px 초기: 가로 스크롤 0 · 예상 환급액 863,067원",
                  ov_m0["docScrollWidth"] <= ov_m0["innerWidth"] and ov_m0["bodyScrollWidth"] <= ov_m0["innerWidth"]
                  and not ov_m0["offenders"],
                  f"scrollWidth {ov_m0['docScrollWidth']} / {ov_m0['innerWidth']} · offenders {ov_m0['offenders']}")
            hide_toast(pm)
            pm.evaluate("() => window.scrollTo(0, 0)")
            pm.wait_for_timeout(120)
            pm.screenshot(path=os.path.join(PREVIEWS, "mobile_landing.png"))

            pm.evaluate("() => document.querySelector('#calc').scrollIntoView({block: 'start'})")
            pm.evaluate("() => window.scrollBy(0, -60)")
            pm.wait_for_timeout(120)
            pm.screenshot(path=os.path.join(PREVIEWS, "mobile.png"))
            ov_m1 = overflow_info(pm)
            check("layout.mobile_calc", "모바일 390px 계산기 화면: 가로 스크롤 0",
                  ov_m1["docScrollWidth"] <= ov_m1["innerWidth"] and not ov_m1["offenders"],
                  f"scrollWidth {ov_m1['docScrollWidth']} / {ov_m1['innerWidth']}")

            # 모바일에서 값 변경 → 결과 반영
            pm.fill("#credit", "30000000")
            pm.fill("#rent", "10000000")
            pm.fill("#pension-savings", "6000000")
            pm.fill("#irp", "3000000")
            pm.wait_for_timeout(350)
            mob = pm.evaluate(
                """() => ({
                    amount: document.querySelector('#result-amount').getAttribute('data-won'),
                    dir: document.querySelector('#result-card').getAttribute('data-direction'),
                    credit: document.querySelector('#credit-tbody tr[data-key=\\'pensionCredit\\'] td').getAttribute('data-won'),
                    rent: document.querySelector('#credit-tbody tr[data-key=\\'rentCredit\\'] td').getAttribute('data-won')
                })"""
            )
            exp_mob = pm.evaluate("() => { const r = window.TaxCalc.calculate({gross: 50000000, family: 3, children20: 1, children9: 1, credit: 30000000, debit: 4000000, rent: 10000000, pensionSavings: 6000000, irp: 3000000}); return {amt: Math.abs(r.diff), dir: r.direction, pension: r.credits.pension, rent: r.credits.rent}; }")
            check("dom.mobile_recalc", "모바일 390px 입력 변경(신용 3,000만·월세 1,000만·연금 900만) → 결과·세액공제 실시간 반영",
                  mob["amount"] == str(exp_mob["amt"]) and mob["dir"] == exp_mob["dir"]
                  and mob["credit"] == str(exp_mob["pension"]) == "1350000" and mob["rent"] == str(exp_mob["rent"]) == "1700000",
                  f"{mob['dir']} {mob['amount']} · 연금 {mob['credit']} · 월세 {mob['rent']}")
            ov_m2 = overflow_info(pm)
            check("layout.mobile_result", "모바일 390px 결과 변경 후: 가로 스크롤 0",
                  ov_m2["docScrollWidth"] <= ov_m2["innerWidth"] and not ov_m2["offenders"],
                  f"scrollWidth {ov_m2['docScrollWidth']} / {ov_m2['innerWidth']} · offenders {ov_m2['offenders']}")

            # 모바일 터치 타깃·표 구조
            mobile_ui = pm.evaluate(
                """() => {
                    const steps = Array.from(document.querySelectorAll('.step-btn')).map(x => Math.round(x.getBoundingClientRect().height));
                    const segs = Array.from(document.querySelectorAll('.seg-face')).map(x => Math.round(x.getBoundingClientRect().height));
                    const btns = Array.from(document.querySelectorAll('.btn')).filter(x => x.offsetParent !== null && x.getBoundingClientRect().width > 0).map(x => Math.round(x.getBoundingClientRect().height));
                    const tbl = document.querySelector('.data-table');
                    return {minStep: Math.min(...steps), minSeg: Math.min(...segs), minBtn: Math.min(...btns), tableWidth: Math.round(tbl.getBoundingClientRect().width), resultCardWidth: Math.round(document.querySelector('#result-card').getBoundingClientRect().width)};
                }"""
            )
            check("layout.mobile_touch", "모바일 390px: 스테퍼·선택 버튼 높이 44px 이상 · 결과 카드 폭 390px 이내",
                  mobile_ui["minStep"] >= 44 and mobile_ui["minSeg"] >= 44 and mobile_ui["minBtn"] >= 44
                  and mobile_ui["resultCardWidth"] <= 390,
                  json.dumps(mobile_ui, ensure_ascii=False))

            hide_toast(pm)
            pm.evaluate("() => window.scrollTo(0, 0)")
            pm.wait_for_timeout(120)
            pm.screenshot(path=os.path.join(PREVIEWS, "mobile_full.png"), full_page=True)

            mob_banner = pm.evaluate(
                """() => {
                    const a = document.querySelector('.promo-ai');
                    if (!a) return null;
                    const r = a.getBoundingClientRect();
                    return {w: Math.round(r.width), h: Math.round(r.height), href: document.querySelector('#ai-finder-cta').getAttribute('href')};
                }"""
            )
            check("slots.mobile_banner", "모바일 390px: AI 부수익 진단기 배너 노출(폭 390px 이내 · 링크 유지)",
                  mob_banner and mob_banner["w"] <= 390 and mob_banner["h"] > 100
                  and mob_banner["href"] == "https://koreansumilim.github.io/ai-income-finder/",
                  mob_banner)
            mob_mid = pm.evaluate(
                """() => {
                    const a = document.querySelector('.tip-pick');
                    if (!a) return null;
                    const r = a.getBoundingClientRect();
                    return {w: Math.round(r.width), h: Math.round(r.height), href: document.getElementById('coupang-mid-card').getAttribute('href'), overflow: document.documentElement.scrollWidth};
                }"""
            )
            check("slots.mobile_coupang_mid", "모바일 390px: 중간 쿠팡 카드 노출(폭 390px 이내 · 링크 유지 · 가로 스크롤 0)",
                  mob_mid and mob_mid["w"] <= 390 and mob_mid["h"] > 80
                  and mob_mid["href"] == MID_COUPANG_URL and mob_mid["overflow"] <= 390,
                  mob_mid)
            mob_ebook = pm.evaluate(
                """() => {
                    const a = document.querySelector('#ebook-guide-card');
                    if (!a) return null;
                    const r = a.getBoundingClientRect();
                    return {w: Math.round(r.width), h: Math.round(r.height), href: document.getElementById('ebook-guide-cta').getAttribute('href'), overflow: document.documentElement.scrollWidth};
                }"""
            )
            check("slots.mobile_ebook_guide", "모바일 390px: 전자책 가이드 카드 노출(폭 390px 이내 · 링크 유지 · 가로 스크롤 0)",
                  mob_ebook and mob_ebook["w"] <= 390 and mob_ebook["h"] > 200
                  and mob_ebook["href"] == EBOOK_GUIDE_URL and mob_ebook["overflow"] <= 390,
                  mob_ebook)
            ctx_m.close()

            # ================================================================
            # H. OG 이미지 생성 + 최종 콘솔/네트워크 점검
            # ================================================================
            make_og_image(browser, os.path.join(PREVIEWS, "og.png"))
            check("preview.og", "OG 공유 이미지 previews/og.png 생성(1200x630)",
                  os.path.exists(os.path.join(PREVIEWS, "og.png")) and os.path.getsize(os.path.join(PREVIEWS, "og.png")) > 5000,
                  f"{os.path.getsize(os.path.join(PREVIEWS, 'og.png'))} bytes")
            for f in ["landing.png", "result.png", "result_full.png", "mobile.png", "mobile_landing.png", "mobile_full.png", "slots_default.png", "slots_active.png"]:
                fp = os.path.join(PREVIEWS, f)
                check(f"preview.{f}", f"스크린샷 previews/{f} 저장", os.path.exists(fp) and os.path.getsize(fp) > 5000,
                      f"{os.path.getsize(fp) if os.path.exists(fp) else 0} bytes")

            check("console.errors0", "전체 테스트 세션 콘솔 에러 0건", len(tracker.console_errors) == 0, tracker.console_errors[:5] or "0")
            check("console.pageerrors0", "전체 테스트 세션 페이지 에러(예외) 0건", len(tracker.page_errors) == 0, tracker.page_errors[:5] or "0")
            check("network.external0", "외부 요청 0건 (100% 로컬 정적 리소스)", len(tracker.external_requests) == 0, tracker.external_requests[:5] or "0")
            check("network.failed0", "로컬 리소스 로드 실패 0건", len(tracker.failed_requests) == 0, tracker.failed_requests[:5] or "0")
            metrics["console_errors"] = tracker.console_errors
            metrics["page_errors"] = tracker.page_errors
            metrics["external_requests"] = tracker.external_requests
            metrics["failed_requests"] = tracker.failed_requests

            browser.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()

    passed = sum(1 for r in results if r["ok"])
    failed = [r for r in results if not r["ok"]]
    report = {
        "project": "projects/year-end-tax-calc",
        "title": "2027 연말정산 환급액 & 절세 체크 계산기",
        "policy_standard_date": TODAY,
        "started_at": started_at,
        "finished_at": datetime.now(KST).isoformat(timespec="seconds"),
        "base_url": base_url,
        "summary": {"total": len(results), "passed": passed, "failed": len(failed)},
        "checks": results,
        "metrics": {k: v for k, v in metrics.items() if k not in ("copied_text",)},
        "copied_text_preview": metrics.get("copied_text", "")[:700],
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print(f"결과: {passed}/{len(results)} 통과 · 실패 {len(failed)}건 · 리포트: {REPORT_PATH}")
    if failed:
        for r in failed:
            print(f"  FAIL {r['id']} :: {r['detail']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
