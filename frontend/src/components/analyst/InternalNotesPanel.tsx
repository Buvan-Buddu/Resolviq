import { useState } from "react";
import { Lock } from "lucide-react";
import type { CaseNote } from "@/types/analyst";

interface InternalNotesPanelProps {
  notes: CaseNote[];
  isClosed: boolean;
  isSubmitting: boolean;
  onAddNote: (content: string) => Promise<void>;
}

export function InternalNotesPanel({
  notes,
  isClosed,
  isSubmitting,
  onAddNote,
}: InternalNotesPanelProps) {
  const [content, setContent] = useState("");
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (content.trim().length < 3) {
      setError("Note must be at least 3 characters.");
      return;
    }
    setError(null);
    await onAddNote(content.trim());
    setContent("");
  };

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Lock className="h-4 w-4 text-amber-700" />
          <h2 className="text-base font-semibold text-[#0B1F3A]">Internal Analyst Notes</h2>
        </div>
        <span className="rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[11px] font-medium text-amber-800">
          Internal Only
        </span>
      </div>

      {notes.length === 0 ? (
        <p className="text-sm text-slate-500">No internal notes recorded yet.</p>
      ) : (
        <ul className="space-y-3">
          {notes.map((n) => (
            <li key={n.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm">
              <div className="flex items-center justify-between text-xs text-slate-500 mb-1">
                <span className="font-semibold text-slate-700">{n.author_name}</span>
                <span>{new Date(n.created_at).toLocaleString()}</span>
              </div>
              <p className="text-slate-800">{n.content}</p>
            </li>
          ))}
        </ul>
      )}

      {!isClosed && (
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-2 pt-2">
          <label htmlFor="internal-note-input" className="block text-xs font-medium text-slate-600">
            Add Internal Note
          </label>
          <textarea
            id="internal-note-input"
            rows={2}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Record internal investigation findings..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          {error && <p className="text-xs text-rose-600">{error}</p>}
          <button
            type="submit"
            disabled={isSubmitting}
            className="rounded-lg bg-[#0B1F3A] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
          >
            {isSubmitting ? "Saving..." : "Add Internal Note"}
          </button>
        </form>
      )}
    </section>
  );
}
