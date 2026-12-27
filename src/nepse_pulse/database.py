# core/database.py
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import Column, String, Integer, Numeric, Boolean, DateTime, func, select, update
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import * 
from sqlalchemy import UniqueConstraint, JSON
from sqlalchemy.exc import IntegrityError


# ------------------------------------------------------------------
#                   Database Setup
# ------------------------------------------------------------------
Base = declarative_base()

ASYNC_DATABASE_URL = "sqlite+aiosqlite:///data/nepse_pulse.db"
SYNC_DATABASE_URL = "sqlite:///data/nepse_pulse.db"


engine = create_async_engine(ASYNC_DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# ------------------------------------------------------------------
#                         Models
# ------------------------------------------------------------------
class Security(Base):
    __tablename__ = "securities"

    symbol = Column(String(20), primary_key=True)
    exchange_security_id = Column(Integer, nullable=False, unique=True)   
    security_id = Column(Integer, nullable=False, unique=True)           
    last_pre_close = Column(Numeric(10, 2), nullable=True)                
    circuit_price = Column(Numeric(10, 2), nullable=True)
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    


class TradeConfig(Base):
    __tablename__ = "trade_config"

    symbol = Column(String(20), primary_key=True)
    quantity = Column(Integer, nullable=False, default=10)
    enabled = Column(Boolean, default=True)
    notes = Column(String(200), nullable=True)


        
# ------------------------------------------------------------------
# DB Init
# ------------------------------------------------------------------
async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ------------------------------------------------------------------
# Helper Functions (used everywhere)
# ------------------------------------------------------------------
async def get_security(symbol: str) -> Security | None:
    async with AsyncSessionLocal() as db:
        result = await db.get(Security, symbol)
        return result


async def get_trade_config(symbol: str) -> TradeConfig | None:
    async with AsyncSessionLocal() as db:
        result = await db.get(TradeConfig, symbol)
        return result


async def save_or_update_security(symbol: str, exchange_id: int, sec_id: int, pre_close: float | None = None):
    async with AsyncSessionLocal() as db:
        sec = await db.get(Security, symbol)
        if sec:
            sec.exchange_security_id = exchange_id
            sec.security_id = sec_id
            if pre_close is not None:
                sec.last_pre_close = pre_close
        else:
            db.add(Security(
                symbol=symbol,
                exchange_security_id=exchange_id,
                security_id=sec_id,
                last_pre_close=pre_close
            ))
        await db.commit()


async def update_pre_close_and_circuit_price(symbol: str, price: float):
    async with AsyncSessionLocal() as db:
        await db.execute(
            update(Security)
            .where(Security.symbol == symbol)
            .values(
                last_pre_close=price, 
                circuit_price = price * DAILY_CIRCUIT
            )
        )
        await db.commit()


async def save_trade_config(symbol: str, quantity: int, enabled: bool = True, notes: str | None = None):
    async with AsyncSessionLocal() as db:
        cfg = await db.get(TradeConfig, symbol)
        if cfg:
            cfg.quantity = quantity
            cfg.enabled = enabled
            cfg.notes = notes
        else:
            db.add(TradeConfig(symbol=symbol, quantity=quantity, enabled=enabled, notes=notes))
        await db.commit()


async def get_all_enabled_symbols() -> list[dict]:
    """Returns list of dicts with everything we need for the main loop"""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Security, TradeConfig)
            .join(TradeConfig, Security.symbol == TradeConfig.symbol)
            .where(TradeConfig.enabled == True)
        )
        rows = result.all()
        return [
            {
                "symbol": sec.symbol,
                "exchange_security_id": sec.exchange_security_id,
                "security_id": sec.security_id,
                "last_pre_close": float(sec.last_pre_close) if sec.last_pre_close else None,
                "quantity": cfg.quantity,
            }
            for sec, cfg in rows
        ]



async def get_all_trade_config_symbols() -> list[str]:
    """Return all symbols currently present in trade_config table (enabled or not)."""
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(select(TradeConfig.symbol))).scalars().all()
        return list(rows)


async def set_trade_config_enabled(symbol: str, enabled: bool) -> None:
    """Set trade_config.enabled for `symbol`."""
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(TradeConfig).where(TradeConfig.symbol == symbol).values(enabled=enabled)
        )
        await session.commit()
        
        
