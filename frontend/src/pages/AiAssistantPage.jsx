import { MessageSquarePlus, Send, Sparkles } from 'lucide-react';
import { useState } from 'react';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import PlaceholderNotice from '../components/common/PlaceholderNotice';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';

const CONVERSATIONS = [
  'Morning outdoor exercise window',
  'Home ventilation during winter smog',
  'Metro vs car commute emissions',
];

const SUGGESTED_PROMPTS = [
  'How can I protect my family today?',
  'How should I ventilate my home?',
  'Which commute option is more sustainable?',
];

export default function AiAssistantPage() {
  const { user } = useAuth();
  const [activeTopic, setActiveTopic] = useState(CONVERSATIONS[0]);
  const [inputValue, setInputValue] = useState('');
  const [userMessages, setUserMessages] = useState([
    'Is it a good time for outdoor exercise?',
  ]);

  const activeLocationName = user?.active_location?.name || 'South Delhi · Hauz Khas';

  const handleSubmit = (event) => {
    event.preventDefault();
    const trimmed = inputValue.trim();
    if (!trimmed) return;
    setUserMessages((prev) => [...prev, trimmed]);
    setInputValue('');
  };

  return (
    <AppShell title="Your Personal Air Quality Assistant">
      <PlaceholderNotice
        phaseLabel="Gemini Integration Next"
        title="AI Assistant Workspace Preview"
        description="Structured response card and chat workspace ready. Grounded Google Gemini synthesis backed by live Python telemetry activates in upcoming phases."
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        {/* Conversation History */}
        <Card className="xl:col-span-4 flex flex-col gap-md">
          <Button
            variant="primary"
            className="w-full"
            onClick={() => {
              setUserMessages(['Is it a good time for outdoor exercise?']);
              setInputValue('');
            }}
          >
            <MessageSquarePlus className="w-4 h-4" aria-hidden="true" />
            <span>New conversation</span>
          </Button>

          <div className="flex flex-col gap-xs">
            <span className="font-label text-label-sm text-on-surface-variant px-sm">
              Recent Conversations
            </span>
            {CONVERSATIONS.map((topic) => (
              <button
                key={topic}
                type="button"
                onClick={() => setActiveTopic(topic)}
                className={[
                  'min-h-[44px] text-left px-md py-sm rounded-md transition-colors duration-state-change',
                  activeTopic === topic
                    ? 'bg-primary-container text-primary font-title text-title-md'
                    : 'hover:bg-surface text-on-surface-variant font-body text-body-md',
                ].join(' ')}
              >
                {topic}
              </button>
            ))}
          </div>
        </Card>

        {/* Chat Workspace */}
        <Card padding="p-0" className="xl:col-span-8 flex flex-col overflow-hidden">
          <div className="p-lg lg:p-xl flex flex-col gap-lg">
            {/* Initial User Prompt */}
            <div className="self-end max-w-lg bg-primary text-on-primary rounded-xl px-lg py-md">
              <p className="font-body text-body-md">{userMessages[0]}</p>
            </div>

            {/* Structured Aervana Intelligence Response */}
            <article className="bg-surface border border-outline-variant rounded-xl p-lg lg:p-xl flex flex-col gap-md">
              <div className="flex items-center justify-between gap-sm flex-wrap">
                <div className="flex items-center gap-xs text-primary">
                  <Sparkles className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
                  <span className="font-title text-title-md">Aervana Intelligence</span>
                </div>
                <StatusBadge tone="sensitive" label="Wait until 2:30 PM" showIcon={false} />
              </div>

              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-primary">Short answer</span>
                <p className="font-body text-body-md text-on-surface">
                  No — postpone vigorous outdoor running or cycling until mid-afternoon (2:30 PM – 4:30 PM).
                </p>
              </div>

              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-primary">
                  Current environmental context
                </span>
                <p className="font-body text-body-sm text-on-surface-variant">
                  {activeLocationName} sample AQI is 138 (Unhealthy for Sensitive Groups) with PM2.5 at 50.4 µg/m³ and light 6.5 km/h winds.
                </p>
              </div>

              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-primary">Recommended actions</span>
                <ul className="list-disc pl-lg font-body text-body-sm text-on-surface-variant flex flex-col gap-xs">
                  <li>Switch morning cardio to indoor stretching or stationary cycling.</li>
                  <li>If walking outdoors, keep intensity light and wear an N95 mask.</li>
                </ul>
              </div>

              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-primary">Why it matters</span>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Deeper breathing during aerobic exercise increases particulate deposition into the lower airways.
                </p>
              </div>

              <footer className="pt-sm border-t border-outline-variant flex items-center justify-between gap-sm flex-wrap">
                <span className="font-mono text-mono-sm text-on-surface-variant">
                  Source: Sample Station · 06:05 AM
                </span>
                <span className="font-label text-label-sm text-on-surface-variant">
                  Sample preview
                </span>
              </footer>
            </article>

            {/* User Preview Follow-ups */}
            {userMessages.slice(1).map((msg, idx) => (
              <div key={`${msg}-${idx}`} className="flex flex-col gap-sm">
                <div className="self-end max-w-lg bg-primary text-on-primary rounded-xl px-lg py-md">
                  <p className="font-body text-body-md">{msg}</p>
                </div>
                <div className="self-start max-w-lg bg-surface border border-outline-variant rounded-xl px-lg py-md">
                  <p className="font-body text-body-sm text-on-surface-variant">
                    Preview mode: live Gemini responses grounded in your real environmental snapshot activate in the AI phase.
                  </p>
                </div>
              </div>
            ))}
          </div>

          {/* Prompt Suggestions & Input */}
          <div className="p-lg bg-surface border-t border-outline-variant flex flex-col gap-md">
            <div className="flex flex-wrap gap-sm">
              {SUGGESTED_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => setInputValue(prompt)}
                  className="min-h-[38px] px-md py-xs rounded-full bg-surface-container-lowest border border-outline-variant hover:border-secondary font-label text-label-sm text-on-surface text-left"
                >
                  {prompt}
                </button>
              ))}
            </div>

            <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row items-stretch sm:items-center gap-sm">
              <label htmlFor="ai-chat-input" className="sr-only">
                Ask about air quality, family safety, or sustainable commutes
              </label>
              <input
                id="ai-chat-input"
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder="Ask about air quality, family safety, or sustainable commutes..."
                className="flex-1 min-h-[44px] px-md py-sm rounded bg-surface-container-lowest border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary focus-visible:ring-2 focus-visible:ring-secondary/40"
              />
              <Button type="submit" variant="primary" className="shrink-0">
                <span>Send</span>
                <Send className="w-4 h-4" aria-hidden="true" />
              </Button>
            </form>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
