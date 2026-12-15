import type { CardSummary } from "@/types/portal";

export interface TransactionFilterValues {
  merchant: string;
  card_id: string;
  date_from: string;
  date_to: string;
  min_amount: string;
  max_amount: string;
  sort_by: string;
  sort_order: string;
}

interface TransactionFiltersProps {
  values: TransactionFilterValues;
  cards: CardSummary[];
  onChange: (next: TransactionFilterValues) => void;
  onReset: () => void;
}

export function TransactionFilters({
  values,
  cards,
  onChange,
  onReset,
}: TransactionFiltersProps) {
  const update = (field: keyof TransactionFilterValues, val: string) => {
    onChange({ ...values, [field]: val });
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs space-y-3">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div>
          <label htmlFor="filter-merchant" className="block text-xs font-medium text-slate-600 mb-1">
            Merchant
          </label>
          <input
            id="filter-merchant"
            type="text"
            placeholder="Search merchant..."
            value={values.merchant}
            onChange={(e) => update("merchant", e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>

        <div>
          <label htmlFor="filter-card" className="block text-xs font-medium text-slate-600 mb-1">
            Card
          </label>
          <select
            id="filter-card"
            value={values.card_id}
            onChange={(e) => update("card_id", e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All cards</option>
            {cards.map((c) => (
              <option key={c.id} value={c.id}>
                {c.card_type} •••• {c.last_four}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="filter-min-amount" className="block text-xs font-medium text-slate-600 mb-1">
            Min Amount
          </label>
          <input
            id="filter-min-amount"
            type="number"
            min="0"
            step="0.01"
            placeholder="0.00"
            value={values.min_amount}
            onChange={(e) => update("min_amount", e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>

        <div>
          <label htmlFor="filter-max-amount" className="block text-xs font-medium text-slate-600 mb-1">
            Max Amount
          </label>
          <input
            id="filter-max-amount"
            type="number"
            min="0"
            step="0.01"
            placeholder="Any"
            value={values.max_amount}
            onChange={(e) => update("max_amount", e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <label htmlFor="filter-date-from" className="sr-only">
              From date
            </label>
            <input
              id="filter-date-from"
              type="date"
              value={values.date_from}
              onChange={(e) => update("date_from", e.target.value)}
              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
            />
          </div>
          <span className="text-xs text-slate-400">to</span>
          <div>
            <label htmlFor="filter-date-to" className="sr-only">
              To date
            </label>
            <input
              id="filter-date-to"
              type="date"
              value={values.date_to}
              onChange={(e) => update("date_to", e.target.value)}
              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
            />
          </div>
        </div>

        <div className="flex items-center gap-2">
          <select
            aria-label="Sort transactions by"
            value={`${values.sort_by}:${values.sort_order}`}
            onChange={(e) => {
              const [sort_by, sort_order] = e.target.value.split(":");
              onChange({ ...values, sort_by, sort_order });
            }}
            className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs bg-white"
          >
            <option value="posting_date:desc">Newest posted</option>
            <option value="posting_date:asc">Oldest posted</option>
            <option value="amount:desc">Highest amount</option>
            <option value="amount:asc">Lowest amount</option>
          </select>

          <button
            type="button"
            onClick={onReset}
            className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            Reset
          </button>
        </div>
      </div>
    </div>
  );
}
