/**
 * Claude Code on this computer: the engine that answers, signed in with the
 * person's own Claude account. The card installs it with Anthropic's own
 * installer and opens Claude Code's own sign-in window; the banner points to
 * the card whenever replies cannot run yet.
 */
import { useEffect, useState } from 'react';
import { Icon } from '../design/icons.tsx';
import { Illustration } from '../design/illustration.tsx';
import { Button, Select } from '../design/primitives.tsx';
import { call } from '../experience/call.ts';
import { assistantName } from '../experience/instance.ts';
import { navigate } from '../router.ts';
import { toast } from '../shell/Shell.tsx';

export type ClaudeCodeStatus = {
  engine: boolean;
  platform: string;
  billing: 'sign_in' | 'api_key';
  installed: boolean;
  path: string | null;
  version: string | null;
  signedIn: boolean;
  method: string | null;
  problem: string | null;
  install: { running: boolean; exit_code: number | null; started_at: string; log: string } | null;
  sign_in_opened_at: string | null;
  /** The model Claude Code answers with: picked in Settings, or its default. */
  model?: {
    picked: string | null;
    current: string | null;
    options: readonly { value: string; label: string }[];
  };
};

export const claudeCode = {
  status: () => call<ClaudeCodeStatus>('/claude-code'),
  install: () => call<{ started: boolean }>('/claude-code/install', { method: 'POST' }),
  signIn: () =>
    call<{ opened: boolean; command: string }>('/claude-code/sign-in', { method: 'POST' }),
  setModel: (model: string) =>
    call<{ picked: string; current: string | null }>('/claude-code/model', {
      method: 'PUT',
      body: { model },
    }),
};

export type ClaudeCodeStage = 'missing' | 'installing' | 'signed-out' | 'ready';

export function stageOf(status: ClaudeCodeStatus): ClaudeCodeStage {
  if (status.install?.running) return 'installing';
  if (!status.installed) return 'missing';
  if (!status.signedIn && status.billing === 'sign_in') return 'signed-out';
  return 'ready';
}

const METHOD_NAMES: Record<string, string> = {
  'claude.ai': 'your Claude account',
  oauth_token: 'your Claude account (sign-in token)',
  api_key: 'an Anthropic API key',
  console: 'an Anthropic Console account',
};

export const methodName = (method: string | null) =>
  method ? (METHOD_NAMES[method] ?? method) : 'your Claude account';

/** Reads the status, and again every few seconds while something is happening. */
function useClaudeCode() {
  const [status, setStatus] = useState<ClaudeCodeStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const [watching, setWatching] = useState(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: tick is the reload signal
  useEffect(() => {
    let live = true;
    void claudeCode.status().then((result) => {
      if (!live) return;
      setStatus(result.data);
      setError(result.data ? null : (result.error ?? 'Couldn’t read Claude Code’s status.'));
    });
    return () => {
      live = false;
    };
  }, [tick]);
  const stage = status ? stageOf(status) : null;
  const busy = stage === 'installing' || (watching && stage !== 'ready');
  useEffect(() => {
    if (!busy) return;
    const timer = window.setInterval(() => setTick((n) => n + 1), 3000);
    return () => window.clearInterval(timer);
  }, [busy]);
  useEffect(() => {
    if (stage === 'ready') setWatching(false);
  }, [stage]);
  return {
    status,
    error,
    stage,
    reload: () => setTick((n) => n + 1),
    watch: () => setWatching(true),
  };
}

export function ClaudeCodeCard({ onEngine }: { onEngine?: (engine: boolean) => void } = {}) {
  const { status, error, stage, reload, watch } = useClaudeCode();
  const engine = status?.engine;
  useEffect(() => {
    if (engine !== undefined) onEngine?.(engine);
  }, [engine, onEngine]);
  const [pressed, setPressed] = useState<'install' | 'sign-in' | null>(null);
  const [manual, setManual] = useState<string | null>(null);
  if (error && !status) {
    // Someone who is not the owner sees nothing to set up here.
    if (/owner/i.test(error)) return null;
    return (
      <section className="card-12 claude-card" aria-label="Claude Code">
        <p className="claude-card-problem">{error}</p>
      </section>
    );
  }
  if (!status || !stage) return null;

  const install = async () => {
    setPressed('install');
    const result = await claudeCode.install();
    setPressed(null);
    if (!result.data)
      toast({ kind: 'err', title: 'The installer didn’t start', sub: result.error ?? '' });
    reload();
  };
  const signIn = async () => {
    setPressed('sign-in');
    const result = await claudeCode.signIn();
    setPressed(null);
    if (!result.data) {
      toast({ kind: 'err', title: 'Couldn’t open the sign-in', sub: result.error ?? '' });
      return;
    }
    setManual(result.data.opened ? null : result.data.command);
    watch();
    reload();
  };
  const failedInstall = !status.installed && status.install && !status.install.running;

  return (
    <section className="card-12 claude-card" aria-labelledby="claude-card-head" data-stage={stage}>
      <div className="claude-card-top">
        <span className="claude-card-mark" aria-hidden="true">
          <Icon name="terminal" size={18} />
        </span>
        <div className="col grow" style={{ gap: 2 }}>
          <h2 id="claude-card-head">Claude Code</h2>
          <p className="claude-card-sub">
            {status.engine
              ? `${assistantName()} answers through Claude Code on this computer, signed in with your own Claude account.`
              : `${assistantName()} is using its own engine. Claude Code can take over once it is set up.`}
          </p>
        </div>
        <StageBadge stage={stage} />
      </div>

      <ol className="claude-steps">
        <li className="claude-step" data-done={status.installed}>
          <span className="claude-step-dot">
            {status.installed ? <Icon name="check" size={12} /> : '1'}
          </span>
          <div className="col grow" style={{ gap: 4 }}>
            <strong>Install Claude Code</strong>
            {status.installed ? (
              <span className="claude-step-note">
                Installed{status.version ? `, version ${status.version}` : ''}.
              </span>
            ) : stage === 'installing' ? (
              <>
                <span className="claude-step-note">
                  Installing with Anthropic’s installer. This takes a minute or two.
                </span>
                {status.install?.log ? (
                  <pre className="claude-log">{status.install.log}</pre>
                ) : null}
              </>
            ) : (
              <>
                <span className="claude-step-note">
                  Runs Anthropic’s own installer for your user only. It doesn’t need admin rights.
                </span>
                {failedInstall ? (
                  <>
                    <span className="claude-card-problem">
                      The installer stopped
                      {status.install?.exit_code != null
                        ? ` (code ${status.install.exit_code})`
                        : ''}
                      . Its last words are below.
                    </span>
                    <pre className="claude-log">{status.install?.log || 'It printed nothing.'}</pre>
                  </>
                ) : null}
                <div>
                  <Button
                    icon="download"
                    loading={pressed === 'install'}
                    onClick={() => void install()}
                  >
                    {failedInstall ? 'Try again' : 'Install Claude Code'}
                  </Button>
                </div>
              </>
            )}
          </div>
        </li>
        <li className="claude-step" data-done={status.signedIn} data-off={!status.installed}>
          <span className="claude-step-dot">
            {status.signedIn ? <Icon name="check" size={12} /> : '2'}
          </span>
          <div className="col grow" style={{ gap: 4 }}>
            <strong>Sign in with your Claude account</strong>
            {status.signedIn ? (
              <span className="claude-step-note">Signed in with {methodName(status.method)}.</span>
            ) : !status.installed ? (
              <span className="claude-step-note">After it’s installed.</span>
            ) : (
              <>
                <span className="claude-step-note">
                  Opens Claude Code’s own sign-in in a window. Your browser shows Claude’s sign-in
                  page;
                  {` ${assistantName()}`} never sees your password or token.
                </span>
                {status.sign_in_opened_at && !manual ? (
                  <span className="claude-step-wait">
                    <Icon name="loader" size={14} /> Waiting for you to finish in the browser…
                  </span>
                ) : null}
                {manual ? (
                  <span className="claude-step-note">
                    No terminal could be opened here. Run this yourself: <code>{manual}</code>
                  </span>
                ) : null}
                <div className="row" style={{ gap: 8 }}>
                  <Button icon="user" loading={pressed === 'sign-in'} onClick={() => void signIn()}>
                    {status.sign_in_opened_at ? 'Open sign-in again' : 'Sign in to Claude Code'}
                  </Button>
                  <Button variant="ghost" icon="refresh" onClick={reload}>
                    Check again
                  </Button>
                </div>
              </>
            )}
          </div>
        </li>
      </ol>

      {stage === 'ready' ? (
        <div className="claude-ready">
          <Illustration name="paper-plane" size={56} />
          <div className="col grow" style={{ gap: 2 }}>
            <strong>Ready.</strong>
            <span className="claude-step-note">
              Replies use your Claude plan’s limits. Claude Code works in each chat’s own folder on
              this PC.
            </span>
          </div>
          <Button variant="outline" icon="chat" onClick={() => navigate('/chat/new')}>
            Start a chat
          </Button>
        </div>
      ) : null}
      {stage === 'ready' && status.model ? (
        <ModelPicker model={status.model} onChanged={reload} />
      ) : null}
      {status.problem ? <p className="claude-card-problem">{status.problem}</p> : null}
    </section>
  );
}

/** Which Claude model answers. The next reply uses the new choice. */
function ModelPicker({
  model,
  onChanged,
}: {
  model: NonNullable<ClaudeCodeStatus['model']>;
  onChanged: () => void;
}) {
  const [value, setValue] = useState(model.picked ?? model.current ?? '');
  const [saving, setSaving] = useState(false);
  // A model set in settings.env, or a full id, is offered as it is.
  const options = model.options.some((option) => option.value === value)
    ? model.options
    : [...model.options, { value, label: value }];
  const change = async (next: string) => {
    const before = value;
    setValue(next);
    setSaving(true);
    const result = await claudeCode.setModel(next);
    setSaving(false);
    if (result.error) {
      setValue(before);
      toast({ kind: 'err', title: 'The model was not changed', sub: result.error });
      return;
    }
    toast({
      kind: 'ok',
      title: next ? `Replies now use ${next}` : "Replies now use Claude Code's default model",
    });
    onChanged();
  };
  return (
    <div className="claude-model">
      <div className="col grow" style={{ gap: 2 }}>
        <strong>Model</strong>
        <span className="claude-step-note">
          Used from the next reply. What each model allows depends on your Claude plan.
        </span>
      </div>
      <Select
        label="Claude model"
        icon="sparkles"
        width={260}
        value={value}
        options={options}
        onChange={(next) => {
          if (!saving) void change(next);
        }}
      />
    </div>
  );
}

function StageBadge({ stage }: { stage: ClaudeCodeStage }) {
  const words: Record<ClaudeCodeStage, string> = {
    missing: 'Not installed',
    installing: 'Installing',
    'signed-out': 'Not signed in',
    ready: 'Ready',
  };
  return (
    <span className="claude-badge" data-stage={stage}>
      {words[stage]}
    </span>
  );
}

/** A line above every page while Claude Code is the engine and cannot answer yet. */
export function ClaudeCodeNotice() {
  const [status, setStatus] = useState<ClaudeCodeStatus | null>(null);
  const [tick, setTick] = useState(0);
  // biome-ignore lint/correctness/useExhaustiveDependencies: tick is the reload signal
  useEffect(() => {
    let live = true;
    void claudeCode.status().then((result) => {
      if (live) setStatus(result.data);
    });
    return () => {
      live = false;
    };
  }, [tick]);
  const waiting = status?.engine === true && stageOf(status) !== 'ready';
  // While it is being set up, the line follows along, and goes once it is ready.
  useEffect(() => {
    if (!waiting) return;
    const timer = window.setInterval(() => setTick((n) => n + 1), 5000);
    return () => window.clearInterval(timer);
  }, [waiting]);
  if (!status?.engine) return null;
  const stage = stageOf(status);
  if (stage === 'ready') return null;
  const words =
    stage === 'missing'
      ? `Install Claude Code so ${assistantName()} can reply.`
      : stage === 'installing'
        ? 'Claude Code is installing.'
        : `Sign in to Claude Code with your Claude account so ${assistantName()} can reply.`;
  return (
    <div className="usage-notice claude-notice" role="status">
      <Icon name="terminal" size={14} />
      <span className="grow">{words}</span>
      <button
        type="button"
        className="claude-notice-link"
        onClick={() => navigate('/settings/models')}
      >
        Set up
      </button>
    </div>
  );
}
