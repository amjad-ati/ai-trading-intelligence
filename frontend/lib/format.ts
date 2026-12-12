// تنسيق موحّد لكل الأرقام في المنصة: أرقام عربية-هندية، فاصل آلاف ٬، فاصل عشري ٫،
// النسبة بالشكل ٪٢٠٫٠١ (علامة النسبة على شمال الرقم)، والإشارة السالبة على الشمال أيضًا.

const AR_DIGITS = ["٠", "١", "٢", "٣", "٤", "٥", "٦", "٧", "٨", "٩"];
const GROUP = "\u066C"; // ٬
const DECIMAL = "\u066B"; // ٫
const ISOLATE_START = "\u2066"; // LRI — يثبّت اتجاه الرقم داخل نص عربي
const ISOLATE_END = "\u2069";

export function toArabicDigits(input: string): string {
  return input.replace(/[0-9]/g, (d) => AR_DIGITS[Number(d)]);
}

/** رقم عادي: ١٬٢٣٤٫٥٦ */
export function fmtNum(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  const n = Number(value);
  const fixed = Math.abs(n).toFixed(digits);
  const [intPart, fracPart] = fixed.split(".");
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, GROUP);
  const body = fracPart ? `${grouped}${DECIMAL}${fracPart}` : grouped;
  const sign = n < 0 ? "\u2212" : "";
  return `${ISOLATE_START}${sign}${toArabicDigits(body)}${ISOLATE_END}`;
}

/** مبلغ: ١٬٢٣٤٫٥٦ ر.س */
export function fmtMoney(value: number | null | undefined, currency = "ر.س"): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `${fmtNum(value, 2)} ${currency}`;
}

/** نسبة: ٪٢٠٫٠١ أو ٪٢٠٫٠١− (علامة النسبة على الشمال) */
export function fmtPct(value: number | null | undefined, digits = 2, withSign = false): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  const n = Number(value);
  const abs = fmtNum(Math.abs(n), digits).replace(ISOLATE_START, "").replace(ISOLATE_END, "");
  const prefix = n < 0 ? "\u2212" : withSign && n > 0 ? "+" : "";
  return `${ISOLATE_START}٪${prefix}${abs}${ISOLATE_END}`;
}

/** عدد صحيح بلا كسور */
export function fmtInt(value: number | null | undefined): string {
  return fmtNum(value, 0);
}

export function fmtDate(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  const date = d.toLocaleDateString("en-GB");
  const time = d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
  return `${ISOLATE_START}${toArabicDigits(date)} ${toArabicDigits(time)}${ISOLATE_END}`;
}

export function fmtDateTime(value?: string | null): string {
  return fmtDate(value);
}
