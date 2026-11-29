import { Check, MessageSquarePlus, Pencil, Trash2, X } from 'lucide-react';
import Button from '../common/Button';
import Card from '../common/Card';

/** Sidebar listing saved AI assistant conversations and active context grounding chips. */
export default function ConversationSidebar({
  mobileHistoryOpen,
  contextSummary,
  loadingInit,
  conversations,
  activeConvId,
  editingId,
  editingTitle,
  onNewConversation,
  onSelectConversation,
  onStartEdit,
  onChangeEditingTitle,
  onSaveRename,
  onCancelEdit,
  onDeleteConversation,
}) {
  return (
    <Card
      as="aside"
      aria-label="Conversation history and active context"
      className={`xl:col-span-4 flex flex-col gap-md ${
        mobileHistoryOpen ? 'flex' : 'hidden xl:flex'
      }`}
    >
      <Button variant="primary" className="w-full" onClick={onNewConversation}>
        <MessageSquarePlus className="w-4 h-4 shrink-0" aria-hidden="true" />
        <span>New conversation</span>
      </Button>

      {contextSummary.length > 0 && (
        <div className="rounded-lg border border-outline-variant bg-surface p-md space-y-xs">
          <p className="font-label text-label-sm uppercase tracking-wider text-on-surface-variant">
            Active Context Grounding
          </p>
          <div className="flex flex-wrap gap-xs">
            {contextSummary.map((item) => (
              <span
                key={item}
                className="rounded-sm border border-outline-variant bg-surface-container-lowest px-sm py-0.5 font-body text-body-sm text-on-surface-variant break-words"
              >
                {item}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="flex flex-col gap-xs">
        <span className="font-label text-label-sm text-on-surface-variant px-xs">
          Saved Conversations
        </span>

        {loadingInit ? (
          <p className="px-sm py-md font-body text-body-sm text-on-surface-variant">
            Loading conversation history...
          </p>
        ) : conversations.length === 0 ? (
          <p className="px-sm py-md font-body text-body-sm text-on-surface-variant">
            Ask any air quality or routine question to begin your first saved thread.
          </p>
        ) : (
          <div className="flex flex-col gap-xs max-h-[420px] overflow-y-auto pr-xs">
            {conversations.map((conv) => {
              const isActive = activeConvId === conv.id;
              const isEditing = editingId === conv.id;

              return (
                <div
                  key={conv.id}
                  className={`rounded-md border p-sm transition-colors ${
                    isActive
                      ? 'border-tertiary bg-primary-container/60'
                      : 'border-transparent hover:bg-surface'
                  }`}
                >
                  {isEditing ? (
                    <div className="flex items-center gap-xs">
                      <input
                        type="text"
                        value={editingTitle}
                        onChange={(e) => onChangeEditingTitle(e.target.value)}
                        aria-label="Rename conversation title"
                        className="flex-1 min-w-0 min-h-[44px] lg:min-h-[38px] rounded border border-outline-variant bg-surface-container-lowest px-sm text-body-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                      />
                      <button
                        type="button"
                        onClick={() => onSaveRename(conv.id)}
                        aria-label="Save title"
                        className="min-h-[44px] min-w-[44px] lg:min-h-[38px] lg:min-w-[38px] flex items-center justify-center rounded bg-secondary text-on-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                      >
                        <Check className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={onCancelEdit}
                        aria-label="Cancel rename"
                        className="min-h-[44px] min-w-[44px] lg:min-h-[38px] lg:min-w-[38px] flex items-center justify-center rounded border border-outline-variant bg-surface-container-lowest focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-start justify-between gap-xs">
                      <button
                        type="button"
                        onClick={() => onSelectConversation(conv.id)}
                        className="min-h-[44px] flex-1 min-w-0 text-left flex flex-col justify-center rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                      >
                        <span
                          className={`truncate font-title text-title-md ${
                            isActive ? 'text-primary' : 'text-on-surface'
                          }`}
                        >
                          {conv.title}
                        </span>
                        <span className="truncate font-body text-body-sm text-on-surface-variant">
                          {conv.location_name} · {conv.message_count} msg
                        </span>
                      </button>

                      <div className="flex items-center gap-xs shrink-0">
                        <button
                          type="button"
                          onClick={() => onStartEdit(conv)}
                          aria-label={`Rename ${conv.title}`}
                          className="min-h-[44px] min-w-[44px] lg:min-h-[36px] lg:min-w-[36px] flex items-center justify-center rounded text-on-surface-variant hover:text-primary hover:bg-surface-container-lowest focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onDeleteConversation(conv.id)}
                          aria-label={`Delete ${conv.title}`}
                          className="min-h-[44px] min-w-[44px] lg:min-h-[36px] lg:min-w-[36px] flex items-center justify-center rounded text-on-surface-variant hover:text-critical-red hover:bg-surface-container-lowest focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </Card>
  );
}
