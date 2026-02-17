"""Initial schema — all core tables.

Revision ID: 001
Revises: None
Create Date: 2026-02-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- users ---
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False, index=True),
        sa.Column("username", sa.String(50), unique=True, nullable=False, index=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("is_superuser", sa.Boolean(), default=False),
        sa.Column("totp_secret", sa.String(32), nullable=True),
        sa.Column("is_2fa_enabled", sa.Boolean(), default=False),
        sa.Column("allowed_ips", sa.Text(), nullable=True),
        sa.Column("telegram_chat_id", sa.String(50), nullable=True),
        sa.Column("kakao_access_token", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # --- api_keys ---
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("exchange", sa.String(20), default="upbit"),
        sa.Column("label", sa.String(100), nullable=True),
        sa.Column("encrypted_access_key", sa.Text(), nullable=False),
        sa.Column("encrypted_secret_key", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # --- strategies ---
    op.create_table(
        "strategies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("api_key_id", sa.Integer(), sa.ForeignKey("api_keys.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("strategy_type", sa.String(20), nullable=False),
        sa.Column("market", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), default="idle"),
        sa.Column("parameters", sa.Text(), default="{}"),
        sa.Column("max_investment", sa.Float(), default=0),
        sa.Column("stop_loss_pct", sa.Float(), nullable=True),
        sa.Column("take_profit_pct", sa.Float(), nullable=True),
        sa.Column("max_daily_trades", sa.Integer(), nullable=True),
        sa.Column("total_profit", sa.Float(), default=0),
        sa.Column("total_trades", sa.Integer(), default=0),
        sa.Column("win_rate", sa.Float(), default=0),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # --- orders ---
    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("strategy_id", sa.Integer(), sa.ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("upbit_order_id", sa.String(100), nullable=True, unique=True),
        sa.Column("market", sa.String(20), nullable=False),
        sa.Column("side", sa.String(10), nullable=False),
        sa.Column("order_type", sa.String(20), nullable=False),
        sa.Column("price", sa.Float(), nullable=True),
        sa.Column("volume", sa.Float(), nullable=True),
        sa.Column("executed_volume", sa.Float(), default=0),
        sa.Column("avg_price", sa.Float(), nullable=True),
        sa.Column("fee", sa.Float(), default=0),
        sa.Column("status", sa.String(20), default="placed"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # --- trades ---
    op.create_table(
        "trades",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("strategy_id", sa.Integer(), sa.ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("market", sa.String(20), nullable=False),
        sa.Column("side", sa.String(10), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("volume", sa.Float(), nullable=False),
        sa.Column("total_krw", sa.Float(), nullable=False),
        sa.Column("fee", sa.Float(), default=0),
        sa.Column("profit_loss", sa.Float(), nullable=True),
        sa.Column("profit_loss_pct", sa.Float(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # --- portfolio_snapshots ---
    op.create_table(
        "portfolio_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("total_krw", sa.Float(), default=0),
        sa.Column("total_btc_value", sa.Float(), default=0),
        sa.Column("total_asset_value", sa.Float(), default=0),
        sa.Column("holdings", sa.Text(), default="{}"),
        sa.Column("daily_profit_loss", sa.Float(), default=0),
        sa.Column("daily_profit_loss_pct", sa.Float(), default=0),
        sa.Column("cumulative_profit_loss", sa.Float(), default=0),
        sa.Column("cumulative_profit_loss_pct", sa.Float(), default=0),
        sa.Column("snapshot_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # --- alerts ---
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("alert_type", sa.String(30), nullable=False),
        sa.Column("channel", sa.String(20), default="web"),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("market", sa.String(20), nullable=True),
        sa.Column("target_price", sa.Float(), nullable=True),
        sa.Column("is_read", sa.Boolean(), default=False),
        sa.Column("is_triggered", sa.Boolean(), default=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # --- Performance indexes ---
    op.create_index("ix_strategies_status", "strategies", ["status"])
    op.create_index("ix_orders_market_status", "orders", ["market", "status"])
    op.create_index("ix_trades_market_executed", "trades", ["market", "executed_at"])
    op.create_index("ix_alerts_user_read", "alerts", ["user_id", "is_read"])
    op.create_index("ix_portfolio_user_snapshot", "portfolio_snapshots", ["user_id", "snapshot_at"])


def downgrade() -> None:
    op.drop_table("alerts")
    op.drop_table("portfolio_snapshots")
    op.drop_table("trades")
    op.drop_table("orders")
    op.drop_table("strategies")
    op.drop_table("api_keys")
    op.drop_table("users")
