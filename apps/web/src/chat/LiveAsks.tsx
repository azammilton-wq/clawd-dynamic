/**
 * What a running Claude Code is waiting on the person for: a tool it was not
 * given (reading Outlook, say), put as Allow once / Always allow for this chat
 * / Deny, and a choice between a few options. The answer goes straight back
 * to the run, which carries on.
 */
import { useEffect, useState } from 'react';
import { Icon } from '../design/icons.tsx';
import { Button, Status } from '../design/primitives.tsx';
import { call } from '../experience/call.ts';

export type LiveAsk = {
  id: string;
  kind: 'permission' | 'choice';
  what: string;
  why: string[];
  options: { id: string; label: string }[];
  free_text: boolean;
  state: 'open' | 'answered' | 'expired';
  answer: string | null;
};

export const liveAsks = {
  list: (conversationId: string) =>
    call<{ asks: LiveAsk[] }>(
      `/claude-code/asks?conversation=${encodeURIComponent(conversationId)}`,
    ),
  answer: (id: string, answer: string) =>
    call<LiveAsk>(`/claude-code/asks/${encodeURIComponent(id)}`, {
      method: 'POST',
      body: { answer },
    }),
};

const POLL_MS = 1_500;

const ANSWERED: Record<string, string> = {
  allow_once: 'Allowed once',
  always: 'Allowed for this chat',
  deny: 'Denied',
};

export function LiveAsks({
  conversationId,
  working,
  onWaiting,
}: {
  conversationId: string | null;
  working: boolean;
  /** Told whether the run is held on the person, so the header can say so. */
  onWaiting?: (waiting: boolean) => void;
}) {
  const [asks, setAsks] = useState<LiveAsk[]>([]);
  const [tick, setTick] = useState(0);
  const waiting = asks.some((ask) => ask.state === 'open');
  useEffect(() => {
    onWaiting?.(waiting);
  }, [waiting, onWaiting]);
  // biome-ignore lint/correctness/useExhaustiveDependencies: each tick is the next look
  useEffect(() => {
    if (!conversationId) {
      setAsks([]);
      return;
    }
    let live = true;
    void liveAsks.list(conversationId).then((result) => {
      if (live && result.data) setAsks(result.data.asks);
    });
    // The run waits on these, so they are looked for often while it works.
    const timer = working ? setTimeout(() => setTick((value) => value + 1), POLL_MS) : undefined;
    return () => {
      live = false;
      if (timer) clearTimeout(timer);
    };
  }, [conversationId, working, tick]);

  const answer = async (ask: LiveAsk, value: string) => {
    setAsks((all) =>
      all.map((one) => (one.id === ask.id ? { ...one, state: 'answered', answer: value } : one)),
    );
    const result = await liveAsks.answer(ask.id, value);
    if (result.data) setAsks((all) => all.map((one) => (one.id === ask.id ? result.data : one)));
    setTick((value) => value + 1);
  };

  if (!asks.length) return null;
  return (
    <div className="col live-asks" style={{ gap: 12 }}>
      {asks.map((ask) =>
        ask.kind === 'permission' ? (
          <PermissionAsk key={ask.id} ask={ask} onAnswer={(value) => void answer(ask, value)} />
        ) : (
          <ChoiceAsk key={ask.id} ask={ask} onAnswer={(value) => void answer(ask, value)} />
        ),
      )}
    </div>
  );
}

function PermissionAsk({ ask, onAnswer }: { ask: LiveAsk; onAnswer: (value: string) => void }) {
  const pending = ask.state === 'open';
  const [first, ...rest] = ask.why;
  const fields = rest.map((line) => {
    const [label = '', ...value] = line.split(': ');
    return { label, value: value.join(': ') };
  });
  const denied = ask.answer === 'deny';
  return (
    // biome-ignore lint/a11y/useSemanticElements: a fieldset would restyle the card
    <div
      className="permission"
      data-pending={pending ? 'true' : undefined}
      role="group"
      aria-label={ask.what}
    >
      <div className="permission-head">
        <span
          className="permission-lock"
          data-outcome={pending ? undefined : denied ? 'denied' : 'allowed'}
        >
          <Icon name={pending ? 'lock' : denied ? 'x' : 'check'} size={16} />
        </span>
        <div className="col grow" style={{ gap: 2, minWidth: 0 }}>
          <span className="permission-what">{ask.what}</span>
          {pending && first ? <span className="permission-why">{first}</span> : null}
        </div>
        {!pending && ask.answer ? (
          <Status tone={denied ? 'kind' : 'settled'}>{ANSWERED[ask.answer] ?? ask.answer}</Status>
        ) : null}
      </div>
      {pending && fields.length ? (
        <div className="permission-body">
          <div className="permission-fields">
            {fields.map((field) => (
              <div key={`${field.label}-${field.value}`} className="permission-field">
                <span>{field.label}</span>
                <span>{field.value}</span>
              </div>
            ))}
          </div>
        </div>
      ) : null}
      {pending ? (
        <div className="permission-foot">
          <span className="permission-caption">
            <Icon name="lock" size={13} />
            <span>Read only. Claude waits for your answer; nothing is sent or changed.</span>
          </span>
          <div className="permission-actions">
            <Button variant="outline" onClick={() => onAnswer('always')}>
              Always allow for this chat
            </Button>
            <Button variant="ghost" onClick={() => onAnswer('deny')}>
              Deny
            </Button>
            <Button onClick={() => onAnswer('allow_once')}>Allow once</Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function ChoiceAsk({ ask, onAnswer }: { ask: LiveAsk; onAnswer: (value: string) => void }) {
  const pending = ask.state === 'open';
  const [own, setOwn] = useState('');
  const chosen = ask.options.find((option) => option.id === ask.answer)?.label ?? ask.answer;
  return (
    // biome-ignore lint/a11y/useSemanticElements: a fieldset would restyle the card
    <div
      className="permission live-choice"
      data-pending={pending ? 'true' : undefined}
      role="group"
      aria-label={ask.what}
    >
      <div className="permission-head">
        <span className="permission-lock">
          <Icon name="info" size={16} />
        </span>
        <div className="col grow" style={{ gap: 2, minWidth: 0 }}>
          <span className="permission-what">{ask.what}</span>
          {!pending && chosen ? <span className="permission-why">You chose: {chosen}</span> : null}
        </div>
      </div>
      {pending ? (
        <div className="permission-foot live-choice-options">
          <div className="permission-actions" style={{ flexWrap: 'wrap' }}>
            {ask.options.map((option) => (
              <Button key={option.id} variant="outline" onClick={() => onAnswer(option.id)}>
                {option.label}
              </Button>
            ))}
          </div>
          {ask.free_text ? (
            <form
              className="row live-choice-own"
              style={{ gap: 8 }}
              onSubmit={(event) => {
                event.preventDefault();
                if (own.trim()) onAnswer(own.trim());
              }}
            >
              <input
                className="live-choice-input grow"
                value={own}
                placeholder="Or say it in your own words"
                aria-label="Your answer"
                onChange={(event) => setOwn(event.target.value)}
              />
              <Button type="submit" disabled={!own.trim()}>
                Send
              </Button>
            </form>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
