import { ApprovalStatusBadge } from "@/components/operations/ApprovalStatusBadge";
import type { ApprovalRequestItem } from "@/types/operations";

interface ApprovalRequestCardProps {
  item: ApprovalRequestItem;
  onApprove?: (item: ApprovalRequestItem) => void;
  onReject?: (item: ApprovalRequestItem) => void;
  onProcessWriteOff?: (item: ApprovalRequestItem) => void;
}

export function ApprovalRequestCard({
  item,
  onApprove,
  onReject,
  onProcessWriteOff,
}: ApprovalRequestCardProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs space-y-2.5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-mono text-xs text-slate-500">
            {item.approval_reference} {item.case_reference ? `• ${item.case_reference}` : ""}
          </p>
          <p className="text-base font-semibold text-[#0B1F3A]">
            {item.currency} {Number(item.requested_amount).toFixed(2)}
          </p>
        </div>
        <ApprovalStatusBadge status={item.status} />
      </div>

      <p className="text-sm text-slate-700">{item.reason}</p>
      <p className="text-xs text-slate-500">
        Requested by: {item.requested_by_name ?? "Analyst"} •{" "}
        {new Date(item.created_at).toLocaleString()}
      </p>

      {item.decision_notes && (
        <p className="text-xs bg-slate-50 border border-slate-200 rounded-md p-2 text-slate-700">
          Decision ({item.approved_by_name ?? "Supervisor"}): {item.decision_notes}
        </p>
      )}

      {item.status === "PENDING" && (onApprove || onReject) && (
        <div className="flex gap-2 pt-1">
          {onApprove && (
            <button
              type="button"
              onClick={() => onApprove(item)}
              className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
            >
              Approve
            </button>
          )}
          {onReject && (
            <button
              type="button"
              onClick={() => onReject(item)}
              className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
            >
              Reject
            </button>
          )}
        </div>
      )}

      {item.status === "APPROVED" && !item.write_off_processed_at && onProcessWriteOff && (
        <button
          type="button"
          onClick={() => onProcessWriteOff(item)}
          className="rounded-lg bg-[#0B1F3A] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#123A63]"
        >
          Process Write-Off
        </button>
      )}
    </div>
  );
}
