import { CreditCard } from "lucide-react";
import type { CardSummary } from "@/types/portal";

export function CardDisplay({ card }: { card: CardSummary }) {
  const statusBadge =
    card.status === "ACTIVE"
      ? "bg-emerald-400/20 text-emerald-200 border-emerald-400/30"
      : "bg-slate-400/20 text-slate-200 border-slate-400/30";

  return (
    <div className="rounded-xl bg-gradient-to-br from-[#0B1F3A] to-[#123A63] p-5 text-white shadow-sm">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wider text-blue-200">
          {card.card_type}
        </span>
        <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${statusBadge}`}>
          {card.status}
        </span>
      </div>

      <div className="mt-6 flex items-center gap-2 font-mono text-lg tracking-wider">
        <CreditCard className="h-5 w-5 text-blue-300" />
        <span>{card.masked_pan}</span>
      </div>

      <div className="mt-5 flex items-center justify-between text-xs text-blue-200">
        <span>Ending in {card.last_four}</span>
        <span>
          Exp {String(card.expiry_month).padStart(2, "0")}/{card.expiry_year}
        </span>
      </div>
    </div>
  );
}
