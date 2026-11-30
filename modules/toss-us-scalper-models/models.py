from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class TradingMode(str, Enum):
    PAPER = "PAPER"  # 자체 가상 체결 (실시간 토스 시세 또는 시뮬레이터 사용)
    LIVE = "LIVE"    # 토스증권 실계좌 주문


class MarketSession(str, Enum):
    DAY_MARKET = "DAY_MARKET"        # 주간거래 (데이마켓)
    PRE_MARKET = "PRE_MARKET"        # 프리마켓
    REGULAR = "REGULAR"              # 정규장
    AFTER_MARKET = "AFTER_MARKET"    # 애프터마켓
    CLOSED = "CLOSED"


class RangePhase(str, Enum):
    WATCHING = "WATCHING"            # 감시중
    CONSOLIDATING = "CONSOLIDATING"  # 박스권/구간 형성중
    BREAKOUT_READY = "BREAKOUT_READY"  # 돌파 임박
    PULLBACK_ZONE = "PULLBACK_ZONE"    # 눌림목 지지 구간
    HOLDING = "HOLDING"              # 보유중
    COOLDOWN = "COOLDOWN"            # 청산 후 쿨다운


class StrategyConfig(BaseModel):
    # 실행 모드 & 데이터 소스
    mode: TradingMode = TradingMode.PAPER
    use_simulator_if_no_key: bool = True

    # 자금 관리 (기본: 1만원 테스트 세팅)
    budget_krw: float = Field(default=10000.0, ge=1000.0, description="총 테스트/운용 예산 (원)")
    order_amount_krw: float = Field(default=10000.0, ge=1000.0, description="1회 진입 금액 (원)")
    max_positions: int = Field(default=1, ge=1, le=10, description="최대 동시 보유 종목 수")
    daily_loss_limit_pct: float = Field(default=5.0, ge=0.5, le=50.0, description="일일 최대 손실 한도 (%)")

    # 거래 시간대 (모두 포함 기본값)
    trade_pre_market: bool = True
    trade_regular_market: bool = True
    trade_after_market: bool = True
    trade_day_market: bool = True

    # 스캐너 필터
    scan_interval_sec: int = Field(default=15, ge=5, le=120)
    max_watch_symbols: int = Field(default=15, ge=3, le=40)
    min_price_usd: float = Field(default=0.5, ge=0.05)
    max_price_usd: float = Field(default=500.0, ge=1.0)
    min_change_rate_pct: float = Field(default=3.0, description="최소 등락률 (%)")
    max_spread_pct: float = Field(default=0.6, ge=0.05, le=5.0, description="최대 허용 호가 스프레드 (%)")
    exclude_investment_caution: bool = True

    # 구간 포착 스캘핑 파라미터
    bar_seconds: int = Field(default=10, ge=3, le=60, description="초봉 단위 (초)")
    range_lookback_bars: int = Field(default=8, ge=4, le=30, description="단기 구간(박스권) 계산 봉 수")
    volume_spike_ratio: float = Field(default=1.8, ge=1.1, le=10.0, description="거래량 급증 배수")
    breakout_buffer_pct: float = Field(default=0.12, ge=0.01, le=2.0, description="저항 돌파 확인 버퍼 (%)")
    pullback_vwap_band_pct: float = Field(default=0.45, ge=0.1, le=3.0, description="VWAP 눌림목 허용 폭 (%)")
    min_buy_pressure_ratio: float = Field(default=1.15, ge=0.5, le=5.0, description="매수 체결/호가 우위 비율")

    # 청산 & 리스크 관리
    stop_loss_pct: float = Field(default=0.8, ge=0.2, le=10.0, description="손절 라인 (%)")
    take_profit_pct: float = Field(default=1.4, ge=0.3, le=20.0, description="1차 목표 익절 / 트레일링 발동 (%)")
    trailing_stop_pct: float = Field(default=0.45, ge=0.1, le=5.0, description="고점 대비 트레일링 스탑 (%)")
    time_stop_sec: int = Field(default=150, ge=30, le=1800, description="모멘텀 소멸 시간 손절 (초)")
    cooldown_sec: int = Field(default=45, ge=5, le=600, description="동일 종목 재진입 쿨다운 (초)")
    fee_rate_pct: float = Field(default=0.1, ge=0.0, le=1.0, description="편도 수수료율 (%) - 1만원 이하 소액은 0% 조정 가능")
    enable_server_oco: bool = Field(default=False, description="LIVE 정수 주문 시 토스 OCO 조건주문 연동")


class MiniBar(BaseModel):
    ts: float
    open: float
    high: float
    low: float
    close: float
    volume: float


class TickerSnapshot(BaseModel):
    symbol: str
    last_price: float
    change_rate_pct: float = 0.0
    trading_amount: float = 0.0
    trading_volume: float = 0.0
    vwap: float = 0.0
    range_high: float = 0.0
    range_low: float = 0.0
    spread_pct: float = 0.0
    volume_ratio: float = 1.0
    buy_pressure: float = 1.0
    phase: RangePhase = RangePhase.WATCHING
    signal_note: str = ""
    updated_at: str = ""
    sparkline: list[float] = Field(default_factory=list)


class Position(BaseModel):
    symbol: str
    quantity: float
    is_fractional: bool = False
    entry_price: float
    current_price: float
    peak_price: float
    stop_price: float
    target_price: float
    trailing_active: bool = False
    entry_time: float
    entry_reason: str = ""
    order_id: str = ""
    oco_order_id: str = ""

    @property
    def market_value_usd(self) -> float:
        return self.quantity * self.current_price

    @property
    def cost_usd(self) -> float:
        return self.quantity * self.entry_price

    @property
    def unrealized_pnl_usd(self) -> float:
        return (self.current_price - self.entry_price) * self.quantity

    @property
    def unrealized_pnl_pct(self) -> float:
        if self.entry_price <= 0:
            return 0.0
        return ((self.current_price - self.entry_price) / self.entry_price) * 100.0


class TradeRecord(BaseModel):
    id: str
    timestamp: str
    mode: TradingMode
    symbol: str
    side: Literal["BUY", "SELL"]
    order_type: str
    quantity: float
    price: float
    amount_usd: float
    fee_usd: float = 0.0
    pnl_usd: Optional[float] = None
    pnl_pct: Optional[float] = None
    reason: str = ""
    order_id: str = ""


class EngineStatus(BaseModel):
    running: bool
    mode: TradingMode
    data_source: str  # "TOSS_LIVE" | "SIMULATOR"
    session: MarketSession
    fx_rate: float
    kill_switch_triggered: bool
    kill_switch_reason: str = ""
    api_configured: bool
    account_seq: str = ""
    cash_usd: float
    equity_usd: float
    realized_pnl_usd: float
    unrealized_pnl_usd: float
    total_trades: int
    win_trades: int
    loss_trades: int
    win_rate_pct: float
    watched_count: int
    positions: list[dict[str, Any]]
    watchlist: list[TickerSnapshot]
    recent_trades: list[TradeRecord]
    logs: list[str]
    config: StrategyConfig
    server_time: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
