import { Sparkles } from 'lucide-react';
import StatusBadge from '../common/StatusBadge';

export default function StructuredAiCard({ message, onSelectFollowUp, disabled = false }) {
  const structured = message?.structured;

  if (!structured) {
    return (
      <div className="self-start max-w-2xl rounded-xl border border-outline-variant bg-surface px-lg py-md">
        <p className="font-body text-body-md text-on-surface break-words">{message?.content}</p>
      </div>
    );
  }

  return (
    <article className="bg-surface border border-outline-variant rounded-xl p-lg lg:p-xl flex flex-col gap-md">
      <div className="flex items-center justify-between gap-sm flex-wrap">
        <div className="flex items-center gap-xs text-primary flex-wrap">
          <Sparkles className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
          <span className="font-title text-title-md">Aervana Intelligence</span>
          {/* <span className="rounded-full bg-surface-container-low px-sm py-0.5 font-label text-label-sm text-on-surface-variant">
            {message.ai_provider_status === 'gemini_validated'
              ? `Gemini${message.ai_model ? ` · ${message.ai_model}` : ''}`
              : 'Deterministic Context'}
          </span> */}
        </div>
        <StatusBadge
          tone={structured.badge_tone || 'info'}
          label={structured.badge}
          showIcon={false}
        />
      </div>

      <div className="flex flex-col gap-xs">
        <span className="font-label text-label-md text-primary">Short answer</span>
        <p className="font-body text-body-md text-on-surface break-words">
          {structured.short_answer}
        </p>
      </div>

      <div className="flex flex-col gap-xs rounded-lg border border-outline-variant bg-surface-container-lowest p-md">
        <span className="font-label text-label-md text-primary">
          Measured environmental context
        </span>
        <p className="font-body text-body-sm text-on-surface-variant break-words">
          {structured.environmental_context}
        </p>
      </div>

      <div className="flex flex-col gap-xs">
        <span className="font-label text-label-md text-primary">Recommended actions</span>
        <ul className="list-disc pl-lg font-body text-body-sm text-on-surface-variant flex flex-col gap-xs">
          {(structured.recommended_actions || []).map((action, idx) => (
            <li key={idx} className="break-words">
              {action}
            </li>
          ))}
        </ul>
      </div>

      <div className="flex flex-col gap-xs">
        <span className="font-label text-label-md text-primary">Why it matters</span>
        <p className="font-body text-body-sm text-on-surface-variant break-words">
          {structured.why_it_matters}
        </p>
      </div>

      {structured.follow_up_suggestions?.length > 0 && (
        <div className="flex flex-wrap gap-xs pt-xs">
          {structured.follow_up_suggestions.map((followUp) => (
            <button
              key={followUp}
              type="button"
              disabled={disabled}
              onClick={() => onSelectFollowUp?.(followUp)}
              className="min-h-[44px] lg:min-h-[38px] rounded-full border border-outline-variant bg-surface-container-lowest px-md py-xs font-label text-label-sm text-primary hover:border-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary transition-colors text-left break-words disabled:opacity-60"
            >
              {followUp}
            </button>
          ))}
        </div>
      )}

      <footer className="pt-sm border-t border-outline-variant flex items-center justify-between gap-sm flex-wrap">
        <span className="font-mono text-body-sm text-on-surface-variant break-words">
          {structured.source_attribution}
        </span>
        <span className="font-label text-label-sm text-on-surface-variant">
          {structured.wellness_disclaimer}
        </span>
      </footer>
    </article>
  );
}
