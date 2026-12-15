import { Trash2, Upload } from "lucide-react";
import type { EvidenceRequirement, InitialEvidencePayload } from "@/types/portal";

interface EvidenceUploaderProps {
  requirements: EvidenceRequirement[];
  items: InitialEvidencePayload[];
  onAdd: (item: InitialEvidencePayload) => void;
  onRemove: (index: number) => void;
  onError: (msg: string) => void;
}

const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED_MIME = new Set([
  "application/pdf",
  "image/png",
  "image/jpeg",
  "text/plain",
]);

function readFileAsBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || "");
      const base64 = result.includes(",") ? result.split(",")[1] : result;
      resolve(base64);
    };
    reader.onerror = () => reject(new Error("Failed to read file."));
    reader.readAsDataURL(file);
  });
}

export function EvidenceUploader({
  requirements,
  items,
  onAdd,
  onRemove,
  onError,
}: EvidenceUploaderProps) {
  const handleFileChange = async (
    evidenceType: string,
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    if (!ALLOWED_MIME.has(file.type)) {
      onError("Only PDF, PNG, JPG, or TXT files are allowed.");
      return;
    }
    if (file.size > MAX_BYTES || file.size === 0) {
      onError("File size must be between 1 byte and 10 MB.");
      return;
    }

    try {
      const content_base64 = await readFileAsBase64(file);
      onAdd({
        evidence_type: evidenceType,
        file_name: file.name,
        content_type: file.type,
        content_base64,
      });
    } catch {
      onError("Unable to read selected file.");
    }
  };

  const effectiveRequirements: EvidenceRequirement[] =
    requirements.length > 0
      ? requirements
      : [{ type: "SUPPORTING_DOCUMENT", required: false, label: "Supporting Document" }];

  return (
    <div className="space-y-4">
      {effectiveRequirements.map((req) => {
        const uploadedForType = items
          .map((item, idx) => ({ item, idx }))
          .filter((entry) => entry.item.evidence_type === req.type);

        return (
          <div
            key={req.type}
            className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-2"
          >
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="text-sm font-medium text-[#0B1F3A]">
                  {req.label}
                  {req.required && <span className="ml-1 text-rose-600">*</span>}
                </p>
                <p className="text-xs text-slate-500">
                  {req.required ? "Required" : "Optional"} • PDF, PNG, JPG, or TXT (max 10 MB)
                </p>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100">
                <Upload className="h-3.5 w-3.5" />
                Attach File
                <input
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.txt"
                  className="hidden"
                  onChange={(e) => void handleFileChange(req.type, e)}
                />
              </label>
            </div>

            {uploadedForType.length > 0 && (
              <ul className="space-y-1.5 pt-1">
                {uploadedForType.map(({ item, idx }) => (
                  <li
                    key={`${item.file_name}-${idx}`}
                    className="flex items-center justify-between rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs"
                  >
                    <span className="truncate font-medium text-slate-700">{item.file_name}</span>
                    <button
                      type="button"
                      onClick={() => onRemove(idx)}
                      aria-label={`Remove ${item.file_name}`}
                      className="text-rose-600 hover:text-rose-700 p-1"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}
    </div>
  );
}
