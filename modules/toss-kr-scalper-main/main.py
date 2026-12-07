"""FastAPI app for standalone Toss KR Scalper (http://127.0.0.1:8001/)."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .config import BASE_DIR, save_env_credentials
from .kr_engine import KRScalperEngine, PRESET_KR_NAMES
from .kr_ticks import normalize_kr_symbol
from .models import StrategyConfig, TradingMode

engine = KRScalperEngine()


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await engine.stop()
    await engine.rest.close()
    await engine.news.close()


app = FastAPI(title="Toss KR Scalper", version="1.0.0", lifespan=lifespan)

FRONTEND_INDEX = BASE_DIR / "frontend" / "index.html"


class CredentialsPayload(BaseModel):
    client_id: str
    client_secret: str
    account_seq: str = ""


class BaselinePayload(BaseModel):
    baseline_krw: float


class ManualGuardPayload(BaseModel):
    symbol: str
    stop_price: float = 0.0
    take_profit_pct: float = 0.0
    trailing_activate_pct: float = 0.0
    trailing_drop_pct: float = 0.0
    avg_entry_price: float = 0.0
    force_exit_at: str = ""  # 예: "2026-12-07 15:15:00" 또는 "2026-12-07 19:50:00"


@app.get("/")
async def serve_dashboard() -> FileResponse:
    return FileResponse(FRONTEND_INDEX)


@app.get("/api/status")
async def get_status() -> dict[str, Any]:
    return engine.get_status().model_dump()


@app.post("/api/start")
async def start_engine() -> dict[str, Any]:
    try:
        await engine.start()
        return {"ok": True, "status": engine.get_status().model_dump()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/stop")
async def stop_engine() -> dict[str, Any]:
    await engine.stop()
    return {"ok": True, "status": engine.get_status().model_dump()}


@app.post("/api/panic-sell")
async def panic_sell() -> dict[str, Any]:
    closed = await engine.panic_sell_all()
    return {"ok": True, "closed": closed, "status": engine.get_status().model_dump()}


@app.post("/api/positions/{symbol}/close")
async def close_single_position(symbol: str) -> dict[str, Any]:
    ok = await engine.close_position(normalize_kr_symbol(symbol), "대시보드 수동 청산")
    if not ok:
        raise HTTPException(status_code=404, detail=f"{symbol} 보유 포지션이 없습니다.")
    return {"ok": True, "status": engine.get_status().model_dump()}


@app.post("/api/reset-paper")
async def reset_paper() -> dict[str, Any]:
    engine.reset_paper_account()
    return {"ok": True, "status": engine.get_status().model_dump()}


@app.put("/api/config")
async def update_config(cfg: StrategyConfig) -> dict[str, Any]:
    updated = engine.update_config(cfg)
    if updated.mode == TradingMode.LIVE:
        await engine.sync_live_balance()
    return {"ok": True, "config": updated.model_dump(), "cash_krw": engine.cash_krw}


@app.post("/api/sync-balance")
async def sync_balance() -> dict[str, Any]:
    krw = await engine.sync_live_balance()
    return {"ok": True, "cash_krw": krw, "equity_krw": engine._calc_total_equity_krw()}


@app.post("/api/baseline")
async def set_baseline(payload: BaselinePayload) -> dict[str, Any]:
    if payload.baseline_krw <= 0:
        raise HTTPException(status_code=400, detail="유효한 기준 원금(원)을 입력해 주세요.")
    saved = engine.set_baseline_equity(payload.baseline_krw)
    return {"ok": True, "baseline_equity_krw": saved, "status": engine.get_status().model_dump()}


@app.post("/api/manual-guard")
async def set_manual_guard(payload: ManualGuardPayload) -> dict[str, Any]:
    sym = normalize_kr_symbol(payload.symbol)
    if not (len(sym) == 6 and sym.isdigit()):
        raise HTTPException(status_code=400, detail="국내주식 6자리 종목코드(예: 005930)를 입력해 주세요.")
    try:
        rule = engine.set_manual_exit_rule(
            sym,
            stop_price=payload.stop_price,
            take_profit_pct=payload.take_profit_pct,
            trailing_activate_pct=payload.trailing_activate_pct,
            trailing_drop_pct=payload.trailing_drop_pct,
            avg_entry_price=payload.avg_entry_price,
            force_exit_at=payload.force_exit_at,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "symbol": sym, "rule": rule, "status": engine.get_status().model_dump()}


@app.delete("/api/manual-guard/{symbol}")
async def delete_manual_guard(symbol: str) -> dict[str, Any]:
    removed = engine.clear_manual_exit_rule(normalize_kr_symbol(symbol))
    return {"ok": True, "removed": removed, "status": engine.get_status().model_dump()}


@app.get("/api/analytics")
async def get_analytics() -> dict[str, Any]:
    return engine.get_analytics()


@app.get("/api/themes")
async def get_themes() -> dict[str, Any]:
    return {
        "presets": [{"symbol": k, "name": v[0], "theme": v[1]} for k, v in PRESET_KR_NAMES.items()],
        "priority_symbols": engine.config.priority_symbols,
    }


@app.get("/api/trades.csv")
async def download_trades_csv() -> FileResponse:
    if not engine._trades_csv.exists():
        engine._trades_csv.write_text(
            "datetime,id,mode,session,symbol,name,side,order_type,quantity,price,amount_krw,fee_krw,tax_krw,pnl_krw,pnl_pct,reason,entry_reason,order_id,is_manual\n",
            encoding="utf-8-sig",
        )
    return FileResponse(engine._trades_csv, media_type="text/csv", filename="toss_kr_scalper_trades.csv")


@app.post("/api/credentials")
async def update_credentials(payload: CredentialsPayload) -> dict[str, Any]:
    save_env_credentials(payload.client_id, payload.client_secret, payload.account_seq)
    engine.reload_credentials()
    return {"ok": True, "api_configured": bool(payload.client_id and payload.client_secret)}


@app.websocket("/ws/dashboard")
async def dashboard_ws(ws: WebSocket) -> None:
    await ws.accept()
    try:
        while True:
            await ws.send_json(engine.get_status().model_dump())
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
