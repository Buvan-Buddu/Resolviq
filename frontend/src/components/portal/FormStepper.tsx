interface FormStepperProps {
  steps: string[];
  currentStep: number;
}

export function FormStepper({ steps, currentStep }: FormStepperProps) {
  return (
    <nav aria-label="Dispute submission progress" className="mb-6">
      <ol className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
        {steps.map((label, idx) => {
          const stepNum = idx + 1;
          const isActive = stepNum === currentStep;
          const isCompleted = stepNum < currentStep;
          return (
            <li
              key={label}
              className={`rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
                isActive
                  ? "border-[#0B1F3A] bg-[#0B1F3A] text-white"
                  : isCompleted
                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                    : "border-slate-200 bg-white text-slate-500"
              }`}
            >
              <span className="block text-[10px] uppercase tracking-wider opacity-80">
                Step {stepNum}
              </span>
              <span className="truncate block">{label}</span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
