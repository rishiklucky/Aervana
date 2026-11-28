import {
  AlertTriangle,
  Check,
  Loader2,
  MessageSquare,
  MessageSquarePlus,
  Pencil,
  Send,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  createConversation,
  deleteConversation,
  fetchAiSuggestions,
  fetchConversationDetail,
  fetchConversations,
  renameConversation,
  sendAiChatMessage,
} from '../api/aiApi';
import StructuredAiCard from '../components/ai/StructuredAiCard';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';

const DEFAULT_SUGGESTIONS = [
  'How is air quality in my location?',
  'What should my family do today?',
  'Should I plan outdoor exercise?',
  'How can I improve indoor air quality?',
  'What alternatives can I use for commuting?',
  'Why is PM2.5 important?',
  'How should I plan my day during winter smog?',
];

export default function AiAssistantPage() {
  const { user } = useAuth();
  const activeLoc = user?.active_location;
  const activeLocationName = activeLoc?.name || 'South Delhi · Hauz Khas';

  const [conversations, setConversations] = useState([]);
  const [activeConv, setActiveConv] = useState(null);
  const [suggestions, setSuggestions] = useState(DEFAULT_SUGGESTIONS);
  const [contextSummary, setContextSummary] = useState([]);
  const [dataQuality, setDataQuality] = useState('live');

  const [loadingInit, setLoadingInit] = useState(true);
  const [loadingConv, setLoadingConv] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);

  const [inputValue, setInputValue] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [editingTitle, setEditingTitle] = useState('');
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false);

  const composerRef = useRef(null);
  const messagesEndRef = useRef(null);

  const scrollToLatest = () => {
    if (typeof messagesEndRef.current?.scrollIntoView === 'function') {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth', block: 'end' });
    }
  };

  const loadInitialState = useCallback(async () => {
    setLoadingInit(true);
    setError(null);
    try {
      const [convList, suggData] = await Promise.all([
        fetchConversations(25),
        fetchAiSuggestions().catch(() => null),
      ]);
      const normalizedList = Array.isArray(convList) ? convList : [];
      setConversations(normalizedList);

      if (suggData) {
        if (suggData.suggested_questions?.length) {
          setSuggestions(suggData.suggested_questions);
        }
        setContextSummary(suggData.context_summary || []);
        setDataQuality(suggData.data_quality || 'live');
      }

      if (normalizedList.length > 0) {
        const detail = await fetchConversationDetail(normalizedList[0].id);
        setActiveConv(detail);
        if (detail.context_summary?.length) setContextSummary(detail.context_summary);
      } else {
        setActiveConv(null);
      }
    } catch (err) {
      setError(err?.message || 'Unable to load your AI assistant workspace.');
    } finally {
      setLoadingInit(false);
    }
  }, [activeLoc?.lat, activeLoc?.lon, activeLoc?.name]);

  useEffect(() => {
    loadInitialState();
  }, [loadInitialState]);

  const handleSelectConversation = async (conversationId) => {
    setLoadingConv(true);
    setError(null);
    setMobileHistoryOpen(false);
    try {
      const detail = await fetchConversationDetail(conversationId);
      setActiveConv(detail);
      if (detail.suggested_questions?.length) {
        setSuggestions(detail.suggested_questions);
      }
      if (detail.context_summary?.length) {
        setContextSummary(detail.context_summary);
      }
    } catch (err) {
      setError(err?.message || 'Could not load that conversation.');
    } finally {
      setLoadingConv(false);
    }
  };

  const handleNewConversation = async () => {
    setError(null);
    setMobileHistoryOpen(false);
    try {
      const created = await createConversation();
      setActiveConv(created);
      setConversations((prev) => [
        {
          id: created.id,
          title: created.title,
          location_name: created.location_name,
          message_count: 0,
          last_message_preview: 'New conversation',
          created_at: created.created_at,
          updated_at: created.updated_at,
        },
        ...prev,
      ]);
    } catch (err) {
      setError(err?.message || 'Could not start a new conversation.');
    }
  };

  const handleSaveRename = async (conversationId) => {
    const trimmed = editingTitle.trim();
    if (trimmed.length < 2) return;
    setError(null);
    try {
      const updated = await renameConversation(conversationId, trimmed);
      setConversations((prev) =>
        prev.map((c) =>
          c.id === conversationId ? { ...c, title: updated.title, updated_at: updated.updated_at } : c
        )
      );
      if (activeConv?.id === conversationId) {
        setActiveConv((prev) => (prev ? { ...prev, title: updated.title } : prev));
      }
      setEditingId(null);
    } catch (err) {
      setError(err?.message || 'Could not rename conversation.');
    }
  };

  const handleDeleteConversation = async (conversationId) => {
    setError(null);
    try {
      await deleteConversation(conversationId);
      const remaining = conversations.filter((c) => c.id !== conversationId);
      setConversations(remaining);
      if (activeConv?.id === conversationId) {
        if (remaining.length > 0) {
          const nextDetail = await fetchConversationDetail(remaining[0].id);
          setActiveConv(nextDetail);
        } else {
          setActiveConv(null);
        }
      }
    } catch (err) {
      setError(err?.message || 'Could not delete conversation.');
    }
  };

  const sendMessage = async (rawText) => {
    const cleaned = (rawText ?? inputValue).trim();
    if (cleaned.length < 2 || sending) return;

    setSending(true);
    setError(null);
    setInputValue('');

    // Optimistic preview bubble while awaiting grounded backend synthesis
    const tempUserMsg = {
      id: `temp_${Date.now()}`,
      role: 'user',
      content: cleaned,
      created_at: new Date().toISOString(),
    };
    setActiveConv((prev) =>
      prev
        ? { ...prev, messages: [...(prev.messages || []), tempUserMsg] }
        : {
            id: null,
            title: cleaned.slice(0, 54),
            location_name: activeLocationName,
            messages: [tempUserMsg],
          }
    );
    setTimeout(scrollToLatest, 50);

    try {
      const resp = await sendAiChatMessage({
        conversationId: activeConv?.id || undefined,
        message: cleaned,
        lat: activeLoc?.lat,
        lon: activeLoc?.lon,
        locationName: activeLoc?.name,
      });

      const updatedConv = resp.conversation;
      setActiveConv(updatedConv);
      if (resp.suggested_questions?.length) {
        setSuggestions(resp.suggested_questions);
      }
      if (updatedConv.context_summary?.length) {
        setContextSummary(updatedConv.context_summary);
      }

      const lastMsg = updatedConv.messages?.[updatedConv.messages.length - 1];
      const summaryEntry = {
        id: updatedConv.id,
        title: updatedConv.title,
        location_name: updatedConv.location_name,
        message_count: updatedConv.messages?.length || 0,
        last_message_preview: (lastMsg?.content || cleaned).slice(0, 100),
        created_at: updatedConv.created_at,
        updated_at: updatedConv.updated_at,
      };
      setConversations((prev) => [
        summaryEntry,
        ...prev.filter((item) => item.id !== updatedConv.id),
      ]);
      setTimeout(scrollToLatest, 60);
    } catch (err) {
      // Remove optimistic user message back into input so user never loses their prompt
      setActiveConv((prev) =>
        prev
          ? { ...prev, messages: (prev.messages || []).filter((m) => m.id !== tempUserMsg.id) }
          : prev
      );
      setInputValue(cleaned);
      setError(err?.message || 'Unable to generate an answer right now. Please retry.');
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    sendMessage(inputValue);
  };

  const handleInputFocus = () => {
    // Keep input & Send button unobstructed above mobile soft keyboards
    if (typeof composerRef.current?.scrollIntoView === 'function') {
      setTimeout(() => {
        composerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
      }, 150);
    }
  };

  const messages = activeConv?.messages || [];

  return (
    <AppShell title="Your Personal Air Quality Assistant">
      {error && (
        <Card
          variant="ivory"
          role="alert"
          className="border-warning-orange/50 flex flex-col sm:flex-row sm:items-center justify-between gap-md"
        >
          <div className="flex items-start gap-sm">
            <AlertTriangle className="w-5 h-5 text-warning-orange shrink-0 mt-0.5" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-title text-title-md text-on-surface">Assistant notice</p>
              <p className="font-body text-body-sm text-on-surface-variant break-words">{error}</p>
            </div>
          </div>
          <Button variant="secondary" size="sm" onClick={() => setError(null)}>
            Dismiss
          </Button>
        </Card>
      )}

      {/* Mobile / Tablet compact conversation toggle strip */}
      <div className="flex xl:hidden items-center justify-between gap-sm">
        <Button
          variant="secondary"
          size="sm"
          onClick={() => setMobileHistoryOpen((prev) => !prev)}
        >
          <MessageSquare className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>
            {mobileHistoryOpen
              ? 'Hide Conversations'
              : `Conversations (${conversations.length})`}
          </span>
        </Button>
        <Button variant="primary" size="sm" onClick={handleNewConversation}>
          <MessageSquarePlus className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>New Chat</span>
        </Button>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        {/* Conversation History & Grounded Context Panel */}
        <Card
          className={`xl:col-span-4 flex flex-col gap-md ${
            mobileHistoryOpen ? 'flex' : 'hidden xl:flex'
          }`}
        >
          <Button variant="primary" className="w-full" onClick={handleNewConversation}>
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
                  const isActive = activeConv?.id === conv.id;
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
                            onChange={(e) => setEditingTitle(e.target.value)}
                            aria-label="Rename conversation title"
                            className="flex-1 min-w-0 min-h-[44px] lg:min-h-[38px] rounded border border-outline-variant bg-surface-container-lowest px-sm text-body-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                          />
                          <button
                            type="button"
                            onClick={() => handleSaveRename(conv.id)}
                            aria-label="Save title"
                            className="min-h-[44px] min-w-[44px] lg:min-h-[38px] lg:min-w-[38px] flex items-center justify-center rounded bg-secondary text-on-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                          >
                            <Check className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingId(null)}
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
                            onClick={() => handleSelectConversation(conv.id)}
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
                              onClick={() => {
                                setEditingId(conv.id);
                                setEditingTitle(conv.title);
                              }}
                              aria-label={`Rename ${conv.title}`}
                              className="min-h-[44px] min-w-[44px] lg:min-h-[36px] lg:min-w-[36px] flex items-center justify-center rounded text-on-surface-variant hover:text-primary hover:bg-surface-container-lowest focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteConversation(conv.id)}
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

        {/* Main Chat Workspace */}
        <Card padding="p-0" className="xl:col-span-8 flex flex-col overflow-hidden min-w-0">
          {/* Chat Thread Header */}
          <div className="px-lg py-md border-b border-outline-variant bg-surface-container-lowest flex items-center justify-between gap-sm flex-wrap">
            <div className="min-w-0">
              <h2 className="font-headline text-headline-sm text-primary truncate">
                {activeConv?.title || 'Ask Aervana Intelligence'}
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant truncate">
                Grounded in {activeConv?.location_name || activeLocationName}, your family profile & active daily plan
              </p>
            </div>
            <StatusBadge
              tone={
                dataQuality === 'live'
                  ? 'good'
                  : dataQuality === 'stale'
                    ? 'moderate'
                    : dataQuality === 'missing'
                      ? 'sensitive'
                      : 'info'
              }
              label={
                dataQuality === 'missing'
                  ? 'Telemetry Unavailable'
                  : dataQuality === 'stale'
                    ? 'Stale Data Notice'
                    : 'Context Synced'
              }
              showIcon={false}
            />
          </div>

          {/* Messages Stream */}
          <div className="p-lg lg:p-xl flex flex-col gap-lg min-h-[320px] max-h-[60vh] overflow-y-auto">
            {loadingInit || loadingConv ? (
              <div className="flex items-center justify-center py-2xl gap-sm text-on-surface-variant">
                <Loader2 className="w-5 h-5 animate-spin text-secondary" aria-hidden="true" />
                <span className="font-body text-body-md">Loading conversation & context...</span>
              </div>
            ) : messages.length === 0 ? (
              <div className="space-y-md py-md">
                <div className="flex items-center gap-xs text-primary">
                  <Sparkles className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
                  <h3 className="font-title text-title-lg">
                    How can Aervana help your household today?
                  </h3>
                </div>
                <p className="font-body text-body-md text-on-surface-variant">
                  Ask any air quality, winter smog, indoor filtration, outdoor exercise, or sustainable commute question. Responses separate measured environmental facts from personalized suggestions.
                </p>
                <div className="flex flex-wrap gap-sm">
                  {suggestions.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      disabled={sending}
                      onClick={() => sendMessage(prompt)}
                      className="min-h-[44px] lg:min-h-[40px] px-md py-xs rounded-full bg-surface border border-outline-variant hover:border-secondary font-label text-label-sm text-primary text-left transition-colors break-words focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) =>
                msg.role === 'user' ? (
                  <div
                    key={msg.id}
                    className="self-end max-w-xl bg-primary text-on-primary rounded-xl px-lg py-md"
                  >
                    <p className="font-body text-body-md break-words">{msg.content}</p>
                  </div>
                ) : (
                  <StructuredAiCard
                    key={msg.id}
                    message={msg}
                    disabled={sending}
                    onSelectFollowUp={(followUp) => sendMessage(followUp)}
                  />
                )
              )
            )}

            {sending && (
              <div className="self-start flex items-center gap-sm rounded-xl border border-outline-variant bg-surface px-lg py-md text-secondary">
                <Loader2 className="w-4 h-4 animate-spin shrink-0" aria-hidden="true" />
                <span className="font-body text-body-sm">
                  Synthesizing live telemetry, household profile & recommendations...
                </span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Prompt Suggestions & Mobile-Keyboard-Safe Composer */}
          <div
            ref={composerRef}
            className="p-md sm:p-lg pb-lg bg-surface border-t border-outline-variant flex flex-col gap-md scroll-mb-24"
          >
            {messages.length > 0 && (
              <div className="flex flex-wrap gap-xs sm:gap-sm">
                {suggestions.slice(0, 4).map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={sending}
                    onClick={() => sendMessage(prompt)}
                    className="min-h-[44px] lg:min-h-[38px] px-md py-xs rounded-full bg-surface-container-lowest border border-outline-variant hover:border-secondary font-label text-label-sm text-on-surface text-left break-words focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary disabled:opacity-60"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            )}

            <form
              onSubmit={handleSubmit}
              className="flex items-center gap-sm"
            >
              <label htmlFor="ai-chat-input" className="sr-only">
                Ask about air quality, family safety, or sustainable commutes
              </label>
              <input
                id="ai-chat-input"
                type="text"
                enterKeyHint="send"
                autoComplete="off"
                maxLength={1500}
                value={inputValue}
                disabled={sending}
                onFocus={handleInputFocus}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder="Ask about AQI, indoor air, outdoor exercise, or commutes..."
                className="flex-1 min-w-0 min-h-[44px] px-md py-sm rounded-md bg-surface-container-lowest border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary focus-visible:ring-2 focus-visible:ring-secondary/40"
              />
              <Button
                type="submit"
                variant="primary"
                disabled={sending || inputValue.trim().length < 2}
                aria-label="Send message"
                className="shrink-0 min-h-[44px]"
              >
                <span className="hidden sm:inline">Send</span>
                <Send className="w-4 h-4 shrink-0" aria-hidden="true" />
              </Button>
            </form>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
