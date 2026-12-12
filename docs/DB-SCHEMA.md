# مخطط قاعدة البيانات

> مُولَّد من نماذج SQLAlchemy نفسها (25 جدولًا). أي تغيير في الكود يظهر هنا عند إعادة التوليد.

## audit_logs

| العمود | النوع | قيود |
|---|---|---|
| id | INTEGER | PK, NOT NULL |
| ts | DATETIME | NOT NULL |
| user_id | VARCHAR(40) | — |
| actor | VARCHAR(80) | NOT NULL |
| action | VARCHAR(80) | NOT NULL |
| entity | VARCHAR(60) | NOT NULL |
| entity_id | VARCHAR(60) | — |
| before | JSON | — |
| after | JSON | — |
| ip | VARCHAR(45) | — |
| request_id | VARCHAR(40) | — |

## instruments

| العمود | النوع | قيود |
|---|---|---|
| symbol | VARCHAR(20) | PK, NOT NULL |
| name_ar | VARCHAR(160) | NOT NULL |
| name_en | VARCHAR(160) | NOT NULL |
| market | VARCHAR(10) | NOT NULL |
| sector | VARCHAR(80) | NOT NULL |
| currency | VARCHAR(3) | NOT NULL |
| lot_size | INTEGER | NOT NULL |
| tick_size | FLOAT | NOT NULL |
| is_active | BOOLEAN | NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## news_items

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| symbol | VARCHAR(20) | — |
| title | VARCHAR(300) | NOT NULL |
| source | VARCHAR(120) | NOT NULL |
| source_type | VARCHAR(20) | NOT NULL |
| sentiment | FLOAT | NOT NULL |
| impact | VARCHAR(10) | NOT NULL |
| url | VARCHAR(500) | — |
| published_at | DATETIME | NOT NULL |
| is_synthetic | BOOLEAN | NOT NULL |

## plans

| العمود | النوع | قيود |
|---|---|---|
| code | VARCHAR(30) | PK, NOT NULL |
| name_ar | VARCHAR(80) | NOT NULL |
| name_en | VARCHAR(80) | NOT NULL |
| price_monthly | FLOAT | NOT NULL |
| price_yearly | FLOAT | NOT NULL |
| max_symbols | INTEGER | NOT NULL |
| max_strategies | INTEGER | NOT NULL |
| max_portfolios | INTEGER | NOT NULL |
| allows_signals | BOOLEAN | NOT NULL |
| allows_paper_trading | BOOLEAN | NOT NULL |
| allows_autonomous | BOOLEAN | NOT NULL |
| allows_api_access | BOOLEAN | NOT NULL |
| features | JSON | NOT NULL |
| is_active | BOOLEAN | NOT NULL |
| sort_order | INTEGER | NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## system_settings

| العمود | النوع | قيود |
|---|---|---|
| key | VARCHAR(80) | PK, NOT NULL |
| value | JSON | NOT NULL |
| description | VARCHAR(300) | — |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## users

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| email | VARCHAR(255) | NOT NULL, UNIQUE |
| password_hash | VARCHAR(255) | NOT NULL |
| full_name | VARCHAR(160) | NOT NULL |
| phone | VARCHAR(40) | — |
| role | VARCHAR(20) | NOT NULL |
| locale | VARCHAR(5) | NOT NULL |
| is_active | BOOLEAN | NOT NULL |
| mfa_enabled | BOOLEAN | NOT NULL |
| failed_login_count | INTEGER | NOT NULL |
| locked_until | DATETIME | — |
| last_login_at | DATETIME | — |
| kyc_status | VARCHAR(20) | NOT NULL |
| suitability_status | VARCHAR(20) | NOT NULL |
| risk_profile_answers | JSON | — |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## account_ledger

| العمود | النوع | قيود |
|---|---|---|
| id | INTEGER | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| ts | DATETIME | NOT NULL |
| entry_type | VARCHAR(20) | NOT NULL |
| amount | FLOAT | NOT NULL |
| balance_after | FLOAT | NOT NULL |
| reference | VARCHAR(60) | — |
| note | VARCHAR(200) | — |

## alerts

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| level | VARCHAR(10) | NOT NULL |
| code | VARCHAR(60) | NOT NULL |
| message_ar | TEXT | NOT NULL |
| payload | JSON | NOT NULL |
| is_read | BOOLEAN | NOT NULL |
| created_at | DATETIME | NOT NULL |

## broker_accounts

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| broker_code | VARCHAR(30) | NOT NULL |
| label | VARCHAR(120) | NOT NULL |
| environment | VARCHAR(10) | NOT NULL |
| status | VARCHAR(20) | NOT NULL |
| credentials_enc | TEXT | — |
| credentials_fingerprint | VARCHAR(64) | — |
| permissions | JSON | NOT NULL |
| account_number_masked | VARCHAR(40) | — |
| cash_balance | FLOAT | NOT NULL |
| last_sync_at | DATETIME | — |
| revoked_at | DATETIME | — |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## cycle_runs

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| mode | VARCHAR(12) | NOT NULL |
| status | VARCHAR(20) | NOT NULL |
| trigger | VARCHAR(20) | NOT NULL |
| started_at | DATETIME | NOT NULL |
| finished_at | DATETIME | — |
| universe | JSON | NOT NULL |
| summary | JSON | NOT NULL |
| error | TEXT | — |

## fundamental_snapshots

| العمود | النوع | قيود |
|---|---|---|
| id | INTEGER | PK, NOT NULL |
| symbol | VARCHAR(20) | FK → instruments.symbol, NOT NULL |
| as_of | DATETIME | NOT NULL |
| revenue_growth_pct | FLOAT | — |
| net_margin_pct | FLOAT | — |
| eps_growth_pct | FLOAT | — |
| debt_to_equity | FLOAT | — |
| free_cash_flow | FLOAT | — |
| pe | FLOAT | — |
| pb | FLOAT | — |
| dividend_yield_pct | FLOAT | — |
| sector_perf_pct | FLOAT | — |
| flags | JSON | NOT NULL |
| source | VARCHAR(40) | NOT NULL |

## portfolio_snapshots

| العمود | النوع | قيود |
|---|---|---|
| id | INTEGER | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| ts | DATETIME | NOT NULL |
| equity | FLOAT | NOT NULL |
| cash | FLOAT | NOT NULL |
| market_value | FLOAT | NOT NULL |
| exposure_pct | FLOAT | NOT NULL |
| drawdown_pct | FLOAT | NOT NULL |
| open_positions | INTEGER | NOT NULL |

## price_bars

| العمود | النوع | قيود |
|---|---|---|
| id | INTEGER | PK, NOT NULL |
| symbol | VARCHAR(20) | FK → instruments.symbol, NOT NULL |
| timeframe | VARCHAR(10) | NOT NULL |
| ts | DATETIME | NOT NULL |
| open | FLOAT | NOT NULL |
| high | FLOAT | NOT NULL |
| low | FLOAT | NOT NULL |
| close | FLOAT | NOT NULL |
| volume | FLOAT | NOT NULL |
| source | VARCHAR(40) | NOT NULL |

## refresh_tokens

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| token_hash | VARCHAR(128) | NOT NULL, UNIQUE |
| expires_at | DATETIME | NOT NULL |
| revoked_at | DATETIME | — |
| created_at | DATETIME | NOT NULL |

## risk_profiles

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL, UNIQUE |
| capital_allocated | FLOAT | NOT NULL |
| max_risk_per_trade_pct | FLOAT | NOT NULL |
| max_daily_loss_pct | FLOAT | NOT NULL |
| max_weekly_loss_pct | FLOAT | NOT NULL |
| max_drawdown_pct | FLOAT | NOT NULL |
| max_open_positions | INTEGER | NOT NULL |
| max_single_stock_pct | FLOAT | NOT NULL |
| max_sector_pct | FLOAT | NOT NULL |
| max_portfolio_risk_pct | FLOAT | NOT NULL |
| max_correlation | FLOAT | NOT NULL |
| min_daily_value | FLOAT | NOT NULL |
| max_slippage_bps | FLOAT | NOT NULL |
| allow_gap_risk | BOOLEAN | NOT NULL |
| max_gap_pct | FLOAT | NOT NULL |
| block_high_news_risk | BOOLEAN | NOT NULL |
| max_holding_days | INTEGER | NOT NULL |
| commission_bps | FLOAT | NOT NULL |
| trading_mode | VARCHAR(12) | NOT NULL |
| auto_trading_enabled | BOOLEAN | NOT NULL |
| kill_switch | BOOLEAN | NOT NULL |
| kill_switch_reason | VARCHAR(255) | — |
| kill_switch_at | DATETIME | — |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## strategy_configs

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id |
| name | VARCHAR(120) | NOT NULL |
| is_active | BOOLEAN | NOT NULL |
| weights | JSON | NOT NULL |
| thresholds | JSON | NOT NULL |
| universe | JSON | NOT NULL |
| timeframes | JSON | NOT NULL |
| version | INTEGER | NOT NULL |
| notes | TEXT | — |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## subscriptions

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL, UNIQUE |
| plan_code | VARCHAR(30) | FK → plans.code, NOT NULL |
| status | VARCHAR(20) | NOT NULL |
| billing_cycle | VARCHAR(10) | NOT NULL |
| started_at | DATETIME | NOT NULL |
| current_period_end | DATETIME | — |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## agent_runs

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| cycle_id | VARCHAR(40) | FK → cycle_runs.id, NOT NULL |
| agent_code | VARCHAR(40) | NOT NULL |
| status | VARCHAR(20) | NOT NULL |
| started_at | DATETIME | NOT NULL |
| duration_ms | INTEGER | NOT NULL |
| input_summary | JSON | NOT NULL |
| output | JSON | NOT NULL |
| rationale_ar | TEXT | — |
| data_sources | JSON | NOT NULL |

## positions

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| broker_account_id | VARCHAR(40) | FK → broker_accounts.id |
| symbol | VARCHAR(20) | NOT NULL |
| sector | VARCHAR(80) | NOT NULL |
| quantity | INTEGER | NOT NULL |
| avg_price | FLOAT | NOT NULL |
| market_price | FLOAT | NOT NULL |
| stop_price | FLOAT | — |
| target_price | FLOAT | — |
| unrealized_pnl | FLOAT | NOT NULL |
| realized_pnl | FLOAT | NOT NULL |
| status | VARCHAR(10) | NOT NULL |
| is_paper | BOOLEAN | NOT NULL |
| opened_at | DATETIME | NOT NULL |
| closed_at | DATETIME | — |
| close_reason | VARCHAR(120) | — |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## signals

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| cycle_id | VARCHAR(40) | FK → cycle_runs.id |
| symbol | VARCHAR(20) | NOT NULL |
| company_name | VARCHAR(160) | NOT NULL |
| side | VARCHAR(4) | NOT NULL |
| current_price | FLOAT | NOT NULL |
| trend | VARCHAR(20) | NOT NULL |
| opportunity_type | VARCHAR(40) | NOT NULL |
| entry_price | FLOAT | NOT NULL |
| stop_loss | FLOAT | NOT NULL |
| targets | JSON | NOT NULL |
| risk_reward | FLOAT | NOT NULL |
| confidence | FLOAT | NOT NULL |
| quality_score | FLOAT | NOT NULL |
| holding_period_days | INTEGER | NOT NULL |
| reasons | JSON | NOT NULL |
| reasons_opposing | JSON | NOT NULL |
| invalidation | TEXT | — |
| status | VARCHAR(20) | NOT NULL |
| mode | VARCHAR(12) | NOT NULL |
| data_source | VARCHAR(40) | NOT NULL |
| expires_at | DATETIME | — |
| created_at | DATETIME | NOT NULL |

## decisions

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| signal_id | VARCHAR(40) | FK → signals.id, NOT NULL, UNIQUE |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| action | VARCHAR(8) | NOT NULL |
| score | FLOAT | NOT NULL |
| grade | VARCHAR(4) | NOT NULL |
| components | JSON | NOT NULL |
| weights | JSON | NOT NULL |
| blockers | JSON | NOT NULL |
| reason_ar | TEXT | — |
| created_at | DATETIME | NOT NULL |

## orders

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| broker_account_id | VARCHAR(40) | FK → broker_accounts.id |
| signal_id | VARCHAR(40) | FK → signals.id |
| client_order_id | VARCHAR(64) | NOT NULL, UNIQUE |
| symbol | VARCHAR(20) | NOT NULL |
| side | VARCHAR(4) | NOT NULL |
| order_type | VARCHAR(10) | NOT NULL |
| quantity | INTEGER | NOT NULL |
| limit_price | FLOAT | — |
| filled_quantity | INTEGER | NOT NULL |
| avg_fill_price | FLOAT | NOT NULL |
| fees | FLOAT | NOT NULL |
| slippage_bps | FLOAT | NOT NULL |
| status | VARCHAR(20) | NOT NULL |
| is_paper | BOOLEAN | NOT NULL |
| submitted_at | DATETIME | — |
| filled_at | DATETIME | — |
| canceled_at | DATETIME | — |
| broker_order_id | VARCHAR(64) | — |
| error | TEXT | — |
| origin | VARCHAR(20) | NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## risk_assessments

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| signal_id | VARCHAR(40) | FK → signals.id, NOT NULL, UNIQUE |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| verdict | VARCHAR(10) | NOT NULL |
| approved_quantity | INTEGER | NOT NULL |
| risk_amount | FLOAT | NOT NULL |
| risk_pct_of_capital | FLOAT | NOT NULL |
| portfolio_risk_pct | FLOAT | NOT NULL |
| checks | JSON | NOT NULL |
| reasons | JSON | NOT NULL |
| created_at | DATETIME | NOT NULL |

## trades

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| position_id | VARCHAR(40) | FK → positions.id |
| symbol | VARCHAR(20) | NOT NULL |
| quantity | INTEGER | NOT NULL |
| entry_price | FLOAT | NOT NULL |
| exit_price | FLOAT | NOT NULL |
| fees | FLOAT | NOT NULL |
| pnl | FLOAT | NOT NULL |
| pnl_pct | FLOAT | NOT NULL |
| entry_reason | VARCHAR(300) | — |
| exit_reason | VARCHAR(300) | — |
| opened_at | DATETIME | — |
| closed_at | DATETIME | NOT NULL |
| is_paper | BOOLEAN | NOT NULL |

## executions

| العمود | النوع | قيود |
|---|---|---|
| id | VARCHAR(40) | PK, NOT NULL |
| order_id | VARCHAR(40) | FK → orders.id, NOT NULL |
| user_id | VARCHAR(40) | FK → users.id, NOT NULL |
| quantity | INTEGER | NOT NULL |
| price | FLOAT | NOT NULL |
| fees | FLOAT | NOT NULL |
| executed_at | DATETIME | NOT NULL |
| is_paper | BOOLEAN | NOT NULL |

