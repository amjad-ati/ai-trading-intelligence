"use client";

import { useEffect, useState } from "react";

import { fmtNum } from "@/lib/format";

const AR_TO_LATIN: Record<string, string> = {
  "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
  "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
};

/** يحوّل أي إدخال (عربي أو إنجليزي) إلى رقم لاتيني بسيط قابل للحفظ. */
export function normalizeNumber(input: string): string {
  return input
    .replace(/[٠-٩]/g, (d) => AR_TO_LATIN[d] ?? d)
    .replace(/\u066C/g, "")   // فاصل آلاف
    .replace(/[\u066B،,]/g, ".") // فاصل عشري
    .replace(/[^\d.\-]/g, "");
}

type Props = {
  id?: string;
  value: string | number;
  onChange: (raw: string) => void;
  step?: string | number;
  className?: string;
  disabled?: boolean;
};

/** خانة رقم: تعرض القيمة بأرقام عربية-هندية مع الفواصل، وتقبل العربي والإنجليزي أثناء التحرير. */
export default function NumberInput({ id, value, onChange, step = "1", className, disabled }: Props) {
  const stepStr = String(step);
  const decimals = stepStr.includes(".") ? stepStr.split(".")[1].length : 0;
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState("");

  useEffect(() => {
    if (!editing) setText("");
  }, [value, editing]);

  const raw = value === "" || value === null || value === undefined ? "" : normalizeNumber(String(value));
  const shown = editing ? text : raw === "" ? "" : fmtNum(Number(raw), decimals);

  return (
    <input
      id={id}
      className={className ?? "input tabular-nums"}
      type="text"
      inputMode="decimal"
      dir="ltr"
      style={{ textAlign: "right" }}
      disabled={disabled}
      value={shown}
      onFocus={() => {
        setEditing(true);
        setText(raw);
      }}
      onChange={(e) => {
        const next = e.target.value;
        setText(next);
        onChange(normalizeNumber(next));
      }}
      onBlur={() => {
        setEditing(false);
        setText("");
      }}
    />
  );
}
