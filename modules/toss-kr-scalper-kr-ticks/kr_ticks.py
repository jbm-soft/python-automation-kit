"""KRX / NXT 통합 국내주식 호가단위(틱), 상하한가(±30%), 장 세션 & 공휴일 판별."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from enum import Enum
from typing import Optional

# 한국 표준시(KST)는 서머타임이 없어 고정 UTC+9 (Windows tzdata 미설치 환경에서도 안전)
KST = timezone(timedelta(hours=9), name="KST")

# 2026~2027 주요 한국 증시 휴장일 (주말 외)
KR_HOLIDAYS: set[str] = {
    "2026-01-01",
    "2026-02-16", "2026-02-17", "2026-02-18",
    "2026-03-02",
    "2026-05-01", "2026-05-05", "2026-05-25",
    "2026-06-03",
    "2026-08-17",
    "2026-09-24", "2026-09-25",
    "2026-10-05", "2026-10-09",
    "2026-12-25", "2026-12-31",
    "2027-01-01",
}


class KRMarketSession(str, Enum):
    PRE_MARKET = "PRE_MARKET"        # 08:00 ~ 08:50 (NXT 프리마켓, 지정가 전용)
    OPEN_AUCTION = "OPEN_AUCTION"    # 08:50 ~ 09:00 (시가 단일가 / NXT 정지)
    REGULAR = "REGULAR"              # 09:00 ~ 15:30 (KRX/NXT 본장)
    CLOSE_AUCTION = "CLOSE_AUCTION"  # 15:30 ~ 15:40 (장후 정리/종가매매)
    AFTER_MARKET = "AFTER_MARKET"    # 15:40 ~ 20:00 (NXT 15:40~, KRX 16:00~ 실시간 지정가)
    CLOSED = "CLOSED"


def get_kr_tick_size(price: float) -> int:
    """2023~2026 KRX 코스피·코스닥 통합 일반주식 호가단위 (원)."""
    p = max(1, int(round(price)))
    if p < 2_000:
        return 1
    if p < 5_000:
        return 5
    if p < 20_000:
        return 10
    if p < 50_000:
        return 50
    if p < 200_000:
        return 100
    if p < 500_000:
        return 500
    return 1_000


def round_kr_tick(price: float, mode: str = "down") -> int:
    """가격을 KRX 호가단위에 정확히 맞춰 정수 원화로 반환. mode='down'|'up'|'nearest'."""
    if price <= 1:
        return 1
    tick = get_kr_tick_size(price)
    if mode == "up":
        rem = price % tick
        val = int(price) if rem == 0 else int(price - rem + tick)
        # 경계 상향 시 상위 호가단위 재정렬
        up_tick = get_kr_tick_size(val)
        if val % up_tick != 0:
            val = ((val // up_tick) + 1) * up_tick
        return max(1, val)
    if mode == "nearest":
        val = int(round(price / tick) * tick)
        nt = get_kr_tick_size(val)
        if val % nt != 0:
            val = int(round(val / nt) * nt)
        return max(1, val)
    # default: down (절삭)
    val = int((int(price) // tick) * tick)
    return max(1, val)


def step_kr_ticks(price: float, steps: int) -> int:
    """현재가에서 정확히 N호가 위/아래 가격 산출 (경계 구간 호가단위 변화 반영)."""
    cur = round_kr_tick(price, "nearest")
    if steps > 0:
        for _ in range(steps):
            cur += get_kr_tick_size(cur)
    elif steps < 0:
        for _ in range(-steps):
            t_below = get_kr_tick_size(max(1, cur - 1))
            cur = max(1, cur - t_below)
    return cur


def calc_price_limits(prev_close: float) -> tuple[int, int]:
    """전일 종가 기준 국내주식 상한가(+30%) / 하한가(-30%) 계산 (호가단위 절삭)."""
    if prev_close <= 0:
        return 0, 0
    upper = round_kr_tick(prev_close * 1.30, "down")
    lower = round_kr_tick(prev_close * 0.70, "up")
    return upper, lower


def is_kr_holiday(d: Optional[date] = None) -> bool:
    target = d or datetime.now(KST).date()
    return target.weekday() >= 5 or target.isoformat() in KR_HOLIDAYS


def detect_kr_session(now_dt: Optional[datetime] = None) -> KRMarketSession:
    """한국시간(KST) 기준 국내주식 세션 판별 (2026 KRX+NXT 08:00~20:00 체제)."""
    dt = (now_dt or datetime.now(timezone.utc)).astimezone(KST)
    if is_kr_holiday(dt.date()):
        return KRMarketSession.CLOSED
    hm = dt.hour * 60 + dt.minute
    if 8 * 60 <= hm < 8 * 60 + 50:
        return KRMarketSession.PRE_MARKET
    if 8 * 60 + 50 <= hm < 9 * 60:
        return KRMarketSession.OPEN_AUCTION
    if 9 * 60 <= hm < 15 * 60 + 30:
        return KRMarketSession.REGULAR
    if 15 * 60 + 30 <= hm < 15 * 60 + 40:
        return KRMarketSession.CLOSE_AUCTION
    if 15 * 60 + 40 <= hm < 20 * 60:
        return KRMarketSession.AFTER_MARKET
    return KRMarketSession.CLOSED


def is_kr_entry_blocked_window(session: KRMarketSession, kst_hm: int) -> str:
    """변동성 왜곡·동시호가·장마감 직전 신규 매수 차단 구간 판별."""
    if session == KRMarketSession.PRE_MARKET:
        if kst_hm < 8 * 60 + 3:
            return "NXT 프리마켓 초반 3분 안정화 대기 (08:00~08:03)"
        if kst_hm >= 8 * 60 + 44:
            return "프리마켓 마감 직전 신규진입 차단 (08:44~08:50)"
    elif session == KRMarketSession.REGULAR:
        if kst_hm < 9 * 60 + 2:
            return "정규장 시초가 2분 변동성 대기 (09:00~09:02)"
        if kst_hm >= 15 * 60 + 18:
            return "정규장 마감 동시호가 직전 신규진입 차단 (15:18~15:30)"
    elif session == KRMarketSession.AFTER_MARKET:
        if kst_hm >= 19 * 60 + 42:
            return "애프터마켓 마감청산 직전 신규진입 차단 (19:42~20:00)"
    else:
        return f"신규진입 비허용 세션 ({session.value})"
    return ""


# ETF / ETN / SPAC / 리츠 / 우선주 자동 제외 접두어·패턴
_EXCLUDED_NAME_PREFIXES = (
    "KODEX", "TIGER", "KBSTAR", "RISE", "ACE", "SOL", "HANARO",
    "KOSEF", "PLUS", "ARIRANG", "TIMEFOLIO", "KOACT", "WON",
    "KIWOOM", "HK", "FOCUS", "UNICORN", "POWER", "TREX", "SMART",
    "QV ", "TRUE ", "삼성 ", "신한 ", "메리츠 ", "KB ", "NH ", "하나 ", "대신 ", "미래에셋 ", "한국투자 ",
)


def is_excluded_kr_instrument(symbol: str, name: str = "", instrument_type: str = "") -> str:
    """ETF/ETN/스팩/우선주/비일반주식 제외 사유 반환 (통과 시 빈 문자열)."""
    sym = (symbol or "").strip().upper()
    nm = (name or "").strip()
    nm_up = nm.upper()
    it_up = (instrument_type or "").upper()
    if it_up in ("ETF", "ETN", "ELW", "REIT", "WARRANT", "FUND"):
        return f"상품제외({it_up})"
    if not (len(sym) == 6 and sym.isdigit()):
        return "비표준코드"
    if nm_up:
        if "ETF" in nm_up or "ETN" in nm_up or "ELW" in nm_up:
            return "ETF/ETN"
        if "스팩" in nm or "SPAC" in nm_up:
            return "SPAC"
        if nm.endswith("리츠") or "인프라" in nm and "맥쿼리" in nm:
            return "리츠/인프라"
        if any(nm_up.startswith(p) for p in ("KODEX", "TIGER", "KBSTAR", "RISE", "ACE", "SOL", "HANARO", "KOSEF", "PLUS", "ARIRANG", "TIMEFOLIO", "KOACT", "WON", "KIWOOM", "1Q")):
            return "ETF브랜드"
        if "인버스" in nm or "레버리지" in nm or "2X" in nm_up:
            return "레버리지/인버스"
        if nm.endswith(("우", "우B", "우C", "1우", "2우", "3우", "(전환)")):
            return "우선주"
    # KRX 코드 마지막 자리가 0이 아니면 대개 우선주/신주인수권 (5,7,8,9,K,L,M 등)
    if sym.isdigit() and sym[-1] in ("5", "7", "8", "9"):
        return "우선주코드"
    return ""


def normalize_kr_symbol(raw: str) -> str:
    """'A005930' / '005930.KS' / '005930' -> '005930' 표준 6자리 정규화."""
    s = (raw or "").strip().upper()
    if s.startswith("A") and len(s) == 7 and s[1:].isdigit():
        return s[1:]
    if "." in s:
        head = s.split(".", 1)[0]
        if len(head) == 6 and head.isdigit():
            return head
    return s
