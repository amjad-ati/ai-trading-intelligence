"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, fmtMoney, fmtNum, get } from "@/lib/api";
import { getLang, t } from "@/lib/i18n";
import { Badge, Card, Empty, ErrorBox, Loading, Table } from "@/components/ui";

type Order = { id: string; symbol: string; side: string; order_type: string; quantity: number; limit_price: number | null; filled_quantity: number; avg_fill_price: number; fees: number; slippage_bps: number; status: string; is_paper: boolean; origin: string; broker_order_id: string | null; created_at: string };
type Execution = { id: string; order_id: string; quantity: number; price: number; fees: number; executed_at: string; is_paper: boolean };

export default function OrdersPage() {
  const text = t(getLang());
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [o, e] = await Promise.all([get<{ orders: Order[] }>("/api/orders"), get<{ executions: Execution[] }>("/api/executions")]);
      setOrders(o.orders);
      setExecutions(e.executions);
    } catch (err) {
      setError(err instanceof ApiError ? String(err.detail) : "تعذّر تحميل الأوامر");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (!orders) return error ? <ErrorBox message={error} /> : <Loading />;

  return (
    <div className="space-y-3">
      {error && <ErrorBox message={error} />}
      <Card title={`${text.orders} (${orders.length})`}>
        {orders.length === 0 ? (
          <Empty text="لا توجد أوامر بعد." />
        ) : (
          <Table head={[text.symbol, "الاتجاه", "النوع", "الكمية", "منفَّذ", "متوسط التنفيذ", "الرسوم", "الانزلاق", text.status, "المصدر", "الوقت"]}>
            {orders.map((o) => (
              <tr key={o.id}>
                <td className="font-medium">{o.symbol}</td>
                <td><Badge tone={o.side === "BUY" ? "green" : "red"}>{o.side}</Badge></td>
                <td className="text-slate-400">{o.order_type}</td>
                <td className="tabular-nums">{o.quantity}</td>
                <td className="tabular-nums">{o.filled_quantity}</td>
                <td className="tabular-nums">{fmtNum(o.avg_fill_price)}</td>
                <td className="tabular-nums">{fmtMoney(o.fees)}</td>
                <td className="tabular-nums">{fmtNum(o.slippage_bps)} bps</td>
                <td>
                  <Badge tone={o.status === "filled" ? "green" : o.status === "rejected" ? "red" : "slate"}>{o.status}</Badge>
                </td>
                <td className="text-slate-400">{o.origin === "agent" ? "وكيل" : "يدوي"} · {o.is_paper ? "ورقي" : "—"}</td>
                <td className="text-slate-400">{new Date(o.created_at).toLocaleString("ar-EG")}</td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <Card title={`التنفيذات (${executions.length})`}>
        {executions.length === 0 ? (
          <Empty text="لا توجد تنفيذات بعد." />
        ) : (
          <Table head={["الأمر", text.symbol, "الكمية", "السعر", "الرسوم", "الوقت"]}>
            {executions.map((e) => (
              <tr key={e.id}>
                <td className="text-slate-500">{e.order_id.slice(0, 4) + e.order_id.slice(4, 12)}</td>
                <td className="text-slate-400">{orders.find((o) => o.id === e.order_id)?.symbol ?? "—"}</td>
                <td className="tabular-nums">{e.quantity}</td>
                <td className="tabular-nums">{fmtNum(e.price)}</td>
                <td className="tabular-nums">{fmtMoney(e.fees)}</td>
                <td className="text-slate-400">{new Date(e.executed_at).toLocaleString("ar-EG")}</td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </div>
  );
}
