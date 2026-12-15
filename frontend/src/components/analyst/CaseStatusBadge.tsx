import { DisputeStatusBadge } from "@/components/portal/DisputeStatusBadge";
import type { DisputeStatus } from "@/types/portal";

export function CaseStatusBadge({ status }: { status: DisputeStatus }) {
  return <DisputeStatusBadge status={status} />;
}
