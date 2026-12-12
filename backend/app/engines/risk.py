"""محرك إدارة المخاطر — مستقل تمامًا عن وكلاء التحليل، وله صلاحية رفض أي صفقة.

كل فحص يعيد سجلًا قابلًا للتدقيق (قيمة/حد/نتيجة). لا يوجد مسار في المنصة
يسمح بتنفيذ أمر دون تقييم مخاطر ناجح.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class RiskCheck:
    code: str
    name_ar: str
    status: str  # pass | fail | resize | skip
    detail_ar: str
    value: float | None = None
    limit: float | None = None

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "name_ar": self.name_ar,
            "status": self.status,
            "detail_ar": self.detail_ar,
            "value": self.value,
            "limit": self.limit,
        }


@dataclass
class RiskDecision:
    verdict: str  # APPROVE | RESIZE | REJECT
    approved_quantity: int
    risk_amount: float
    risk_pct_of_capital: float
    portfolio_risk_pct: float
    checks: list[RiskCheck] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "approved_quantity": self.approved_quantity,
            "risk_amount": round(self.risk_amount, 2),
            "risk_pct_of_capital": round(self.risk_pct_of_capital, 3),
            "portfolio_risk_pct": round(self.portfolio_risk_pct, 3),
            "checks": [c.as_dict() for c in self.checks],
            "reasons": self.reasons,
        }


def _corr(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    if n < 5:
        return 0.0
    a, b = a[-n:], b[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    va = math.sqrt(sum((x - ma) ** 2 for x in a))
    vb = math.sqrt(sum((y - mb) ** 2 for y in b))
    if va == 0 or vb == 0:
        return 0.0
    return cov / (va * vb)


class RiskEngine:
    """محرك حتمي بالكامل: نفس المدخلات تعطي نفس القرار."""

    def assess(
        self,
        *,
        profile,
        symbol: str,
        sector: str,
        entry: float,
        stop_loss: float,
        quantity: int,
        portfolio: dict,
        atr_pct: float | None = None,
        spread_bps: float = 0.0,
        news_high_impact: bool = False,
        returns_by_symbol: dict[str, list[float]] | None = None,
        candidate_returns: list[float] | None = None,
    ) -> RiskDecision:
        checks: list[RiskCheck] = []
        reasons: list[str] = []

        def add(code, name, status, detail, value=None, limit=None):
            checks.append(RiskCheck(code, name, status, detail, value, limit))

        # 1) مفتاح إيقاف الطوارئ
        if getattr(profile, "kill_switch", False):
            add("kill_switch", "مفتاح إيقاف الطوارئ", "fail", "التداول موقوف من العميل")
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["مفتاح إيقاف الطوارئ مفعّل: لا تنفيذ."])
        add("kill_switch", "مفتاح إيقاف الطوارئ", "pass", "غير مفعّل")

        capital = float(getattr(profile, "capital_allocated", 0.0) or 0.0)
        equity = float(portfolio.get("equity") or capital)
        cash = float(portfolio.get("cash") or 0.0)
        open_positions = portfolio.get("open_positions", [])
        if equity <= 0:
            add("capital", "رأس المال المخصص", "fail", "رأس المال المخصص صفر أو سالب")
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["لا يوجد رأس مال مخصص للتداول."])

        # 2) صلاحية الأسعار
        if entry <= 0 or stop_loss <= 0 or stop_loss >= entry:
            add("price_validity", "صلاحية نقطة الدخول ووقف الخسارة", "fail",
                f"وقف الخسارة ({stop_loss}) يجب أن يكون أقل من الدخول ({entry}) لصفقة شراء")
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["إعدادات السعر غير صالحة."])
        risk_per_share = entry - stop_loss
        add("price_validity", "صلاحية نقطة الدخول ووقف الخسارة", "pass",
            f"مخاطرة السهم الواحد {round(risk_per_share,2)} ريال", round(risk_per_share, 2))

        # 3) مخاطرة الصفقة الواحدة
        max_risk_pct = float(getattr(profile, "max_risk_per_trade_pct", 1.0))
        risk_budget = equity * max_risk_pct / 100.0
        qty_risk = int(max(0, risk_budget // risk_per_share))
        add("per_trade_risk", "المخاطرة على مستوى الصفقة", "pass" if qty_risk > 0 else "fail",
            f"ميزانية المخاطرة {round(risk_budget,2)} ريال ÷ مخاطرة السهم {round(risk_per_share,2)} = {qty_risk} سهم",
            round(max_risk_pct, 2), max_risk_pct)
        if qty_risk <= 0:
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["ميزانية المخاطرة لا تكفي لشراء سهم واحد."])

        qty = min(int(quantity or 0) or qty_risk, qty_risk)
        resized = qty < int(quantity or 0) and int(quantity or 0) > 0

        # 4) السيولة
        adv = float(portfolio.get("adv_value", 0.0) or 0.0)
        min_daily = float(getattr(profile, "min_daily_value", 1_000_000.0))
        if adv:
            if adv < min_daily:
                add("liquidity", "السيولة المتاحة", "fail",
                    f"متوسط قيمة التداول اليومية {adv:,.0f} أقل من الحد {min_daily:,.0f}", adv, min_daily)
                return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["سيولة السهم أقل من الحد الأدنى."])
            max_by_adv = int((adv * 0.01) // entry)  # لا نستهلك أكثر من 1% من قيمة التداول اليومية
            if max_by_adv < qty:
                resized = True
                qty = max(0, max_by_adv)
            add("liquidity", "السيولة المتاحة", "pass" if qty > 0 else "fail",
                f"سقف 1% من متوسط التداول = {max_by_adv} سهم", adv, min_daily)
        else:
            add("liquidity", "السيولة المتاحة", "skip", "لا توجد بيانات سيولة لهذه الجلسة")

        # 5) عدد الصفقات المفتوحة
        max_open = int(getattr(profile, "max_open_positions", 5))
        if len(open_positions) >= max_open and not any(p["symbol"] == symbol for p in open_positions):
            add("max_open_positions", "الحد الأقصى للصفقات المفتوحة", "fail",
                f"لديك {len(open_positions)} صفقة مفتوحة من أصل {max_open}", len(open_positions), max_open)
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["تجاوزت الحد الأقصى للصفقات المفتوحة."])
        add("max_open_positions", "الحد الأقصى للصفقات المفتوحة", "pass",
            f"{len(open_positions)} / {max_open}", len(open_positions), max_open)

        # 6) التركيز في سهم واحد
        max_stock_pct = float(getattr(profile, "max_single_stock_pct", 20.0))
        existing_stock_value = sum(p["quantity"] * p["market_price"] for p in open_positions if p["symbol"] == symbol)
        stock_cap_value = equity * max_stock_pct / 100.0 - existing_stock_value
        qty_stock = int(max(0, stock_cap_value // entry))
        if qty_stock < qty:
            resized = True
            qty = qty_stock
        add("single_stock_concentration", "التركيز في سهم واحد", "pass" if qty > 0 else "fail",
            f"سقف {max_stock_pct}% = {round(equity*max_stock_pct/100,0)} ريال، المتاح {round(max(0,stock_cap_value),0)} ريال",
            round(existing_stock_value, 2), round(equity * max_stock_pct / 100, 2))

        # 7) التركيز القطاعي
        max_sector_pct = float(getattr(profile, "max_sector_pct", 35.0))
        sector_value = sum(p["quantity"] * p["market_price"] for p in open_positions if p["sector"] == sector)
        sector_cap = equity * max_sector_pct / 100.0 - sector_value
        qty_sector = int(max(0, sector_cap // entry))
        if qty_sector < qty:
            resized = True
            qty = qty_sector
        add("sector_concentration", "التركيز في قطاع واحد", "pass" if qty > 0 else "fail",
            f"قطاع «{sector}»: مستخدم {round(sector_value,0)} ريال من سقف {round(equity*max_sector_pct/100,0)} ريال",
            round(sector_value, 2), round(equity * max_sector_pct / 100, 2))

        # 8) النقد المتاح
        commission = float(getattr(profile, "commission_bps", 15.5))
        cost_per_share = entry * (1 + (spread_bps + commission) / 10_000.0)
        qty_cash = int(max(0, cash // cost_per_share)) if cost_per_share > 0 else 0
        if qty_cash < qty:
            resized = True
            qty = qty_cash
        add("cash_available", "السيولة النقدية المتاحة", "pass" if qty > 0 else "fail",
            f"نقد متاح {round(cash,2)} ريال يكفي {qty_cash} سهم", round(cash, 2))

        # 9) الخسارة اليومية والأسبوعية
        daily_limit = float(getattr(profile, "max_daily_loss_pct", 3.0))
        weekly_limit = float(getattr(profile, "max_weekly_loss_pct", 6.0))
        day_pnl_pct = float(portfolio.get("realized_pnl_today", 0.0)) / equity * 100
        week_pnl_pct = float(portfolio.get("realized_pnl_week", 0.0)) / equity * 100
        if day_pnl_pct <= -daily_limit:
            add("daily_loss", "الحد الأقصى للخسارة اليومية", "fail",
                f"خسارة اليوم {round(day_pnl_pct,2)}% تجاوزت الحد {daily_limit}%", round(day_pnl_pct, 2), -daily_limit)
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["تم بلوغ حد الخسارة اليومية؛ التداول متوقف لليوم."])
        add("daily_loss", "الحد الأقصى للخسارة اليومية", "pass", f"خسارة اليوم {round(day_pnl_pct,2)}%",
            round(day_pnl_pct, 2), -daily_limit)
        if week_pnl_pct <= -weekly_limit:
            add("weekly_loss", "الحد الأقصى للخسارة الأسبوعية", "fail",
                f"خسارة الأسبوع {round(week_pnl_pct,2)}% تجاوزت الحد {weekly_limit}%", round(week_pnl_pct, 2), -weekly_limit)
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["تم بلوغ حد الخسارة الأسبوعية."])
        add("weekly_loss", "الحد الأقصى للخسارة الأسبوعية", "pass", f"خسارة الأسبوع {round(week_pnl_pct,2)}%",
            round(week_pnl_pct, 2), -weekly_limit)

        # 10) التراجع من القمة
        peak = float(portfolio.get("peak_equity") or equity)
        drawdown_pct = (peak - equity) / peak * 100 if peak else 0.0
        max_dd = float(getattr(profile, "max_drawdown_pct", 15.0))
        if drawdown_pct >= max_dd:
            add("drawdown", "الحد الأقصى للتراجع", "fail",
                f"التراجع الحالي {round(drawdown_pct,2)}% تجاوز الحد {max_dd}%", round(drawdown_pct, 2), max_dd)
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["تم بلوغ حد التراجع الأقصى؛ التداول الآلي يتوقف."])
        add("drawdown", "الحد الأقصى للتراجع", "pass", f"التراجع الحالي {round(drawdown_pct,2)}%",
            round(drawdown_pct, 2), max_dd)

        # 11) الارتباط مع المراكز المفتوحة
        max_corr = float(getattr(profile, "max_correlation", 0.8))
        worst_corr, worst_symbol = 0.0, None
        for pos in open_positions:
            if pos["symbol"] == symbol or not returns_by_symbol:
                continue
            c = _corr(candidate_returns or [], returns_by_symbol.get(pos["symbol"], []))
            if abs(c) > abs(worst_corr):
                worst_corr, worst_symbol = c, pos["symbol"]
        if worst_symbol and abs(worst_corr) > max_corr:
            add("correlation", "الارتباط بين الأسهم", "fail",
                f"ارتباط {symbol} مع {worst_symbol} = {round(worst_corr,2)} أعلى من الحد {max_corr}",
                round(worst_corr, 2), max_corr)
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=[f"ارتباط مرتفع مع مركز مفتوح ({worst_symbol})."])
        add("correlation", "الارتباط بين الأسهم", "pass",
            f"أعلى ارتباط {round(worst_corr,2)} مع {worst_symbol or 'لا يوجد'}", round(worst_corr, 2), max_corr)

        # 12) الانزلاق السعري المتوقع
        max_slip = float(getattr(profile, "max_slippage_bps", 50.0))
        if spread_bps > max_slip:
            add("slippage", "احتمالية الانزلاق السعري", "fail",
                f"الفارق السعري {round(spread_bps,1)} نقطة أساس أعلى من الحد {max_slip}", round(spread_bps, 1), max_slip)
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["الانزلاق المتوقع مرتفع."])
        add("slippage", "احتمالية الانزلاق السعري", "pass", f"{round(spread_bps,1)} نقطة أساس",
            round(spread_bps, 1), max_slip)

        # 13) مخاطر الفجوات السعرية
        max_gap = float(getattr(profile, "max_gap_pct", 4.0))
        if atr_pct is not None and atr_pct > max_gap and not getattr(profile, "allow_gap_risk", False):
            resized = True
            qty = int(qty * 0.5)
            add("gap_risk", "مخاطر فجوات الأسعار", "resize",
                f"تقلب يومي {round(atr_pct,2)}% أعلى من {max_gap}%: خُفّض الحجم للنصف", round(atr_pct, 2), max_gap)
        else:
            add("gap_risk", "مخاطر فجوات الأسعار", "pass", f"تقلب يومي {round(atr_pct or 0,2)}%",
                round(atr_pct or 0, 2), max_gap)

        # 14) مخاطر الأخبار
        if news_high_impact and getattr(profile, "block_high_news_risk", True):
            add("news_risk", "مخاطر الأخبار", "fail", "يوجد خبر عالي التأثير غير مُقيَّم بشريًا")
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0, portfolio_risk_pct=0.0, checks=checks, reasons=["خبر عالي التأثير: التنفيذ الآلي ممنوع حتى المراجعة."])
        add("news_risk", "مخاطر الأخبار", "pass", "لا يوجد خبر عالي التأثير")

        # 15) إجمالي مخاطرة المحفظة
        current_risk = float(portfolio.get("open_risk_amount", 0.0) or 0.0)
        new_risk = qty * risk_per_share
        portfolio_risk_pct = (current_risk + new_risk) / equity * 100
        max_portfolio_risk = float(getattr(profile, "max_portfolio_risk_pct", 6.0))
        if portfolio_risk_pct > max_portfolio_risk:
            allowed_new = max(0.0, equity * max_portfolio_risk / 100.0 - current_risk)
            qty = int(allowed_new // risk_per_share)
            resized = True
            portfolio_risk_pct = (current_risk + qty * risk_per_share) / equity * 100
        add("portfolio_risk", "المخاطرة الإجمالية للمحفظة", "pass" if qty > 0 else "fail",
            f"مخاطرة المحفظة بعد الصفقة {round(portfolio_risk_pct,2)}% من الحد {max_portfolio_risk}%",
            round(portfolio_risk_pct, 2), max_portfolio_risk)

        # النتيجة النهائية
        if qty <= 0:
            return RiskDecision(verdict="REJECT", approved_quantity=0, risk_amount=0.0, risk_pct_of_capital=0.0,
                                portfolio_risk_pct=round(portfolio_risk_pct, 3), checks=checks,
                                reasons=["بعد تطبيق كل الحدود لم يتبقَّ حجم صالح للتنفيذ."])

        risk_amount = qty * risk_per_share
        risk_pct = risk_amount / equity * 100
        verdict = "RESIZE" if resized else "APPROVE"
        if verdict == "RESIZE":
            reasons.append(f"تم تعديل الحجم من {quantity} إلى {qty} سهم ليطابق حدود المخاطر.")
        reasons.append(f"حجم معتمد {qty} سهم بمخاطرة {round(risk_amount,2)} ريال ({round(risk_pct,2)}% من رأس المال).")
        return RiskDecision(verdict=verdict, approved_quantity=qty, risk_amount=risk_amount, risk_pct_of_capital=risk_pct,
                            portfolio_risk_pct=round(portfolio_risk_pct, 3), checks=checks, reasons=reasons)
