/**
 * Questions a running Claude Code puts to the person while it waits: may it use
 * a tool it was not given (Outlook's, above all), and which of a few choices
 * they want. Claude Code reaches this through OpenDuet's own MCP server
 * (mcp-server.ts), which posts the question with the run's token and polls for
 * the answer; the chat shows it as a card and posts the answer back.
 *
 * It lives in memory: a question belongs to one running attempt and goes away
 * with it. "Always allow" lasts for the chat until the service restarts.
 */
import { randomBytes } from 'node:crypto';

export type AskOption = { id: string; label: string };

export type LiveAsk = {
  id: string;
  job_id: string;
  kind: 'permission' | 'choice';
  created_at: string;
  /** One line: what Claude wants, or the question. */
  what: string;
  /** The details under it: what it would read, or why it asks. */
  why: string[];
  options: AskOption[];
  /** For a choice: whether an answer in the person's own words is taken too. */
  free_text: boolean;
  /** For a permission: the group "Always allow" covers, such as `outlook`. */
  scope: string | null;
  state: 'open' | 'answered' | 'expired';
  answer: string | null;
};

type Run = { jobId: string };

/** How long a question waits for the person before it counts as a no. */
export const ASK_TIMEOUT_MS = 10 * 60_000;
/** How long an answered question stays listed, so the card can show what was chosen. */
const KEEP_ANSWERED_MS = 2 * 60_000;

export const PERMISSION_OPTIONS: AskOption[] = [
  { id: 'allow_once', label: 'Allow once' },
  { id: 'always', label: 'Always allow for this chat' },
  { id: 'deny', label: 'Deny' },
];

export class ClaudeBridge {
  private runs = new Map<string, Run>();
  private asks = new Map<string, LiveAsk>();
  /** Scopes the person allowed for a whole chat, by job. */
  private always = new Map<string, Set<string>>();

  constructor(private readonly now: () => number = Date.now) {}

  /** A token for one attempt's MCP server. */
  open(jobId: string): string {
    const token = randomBytes(24).toString('hex');
    this.runs.set(token, { jobId });
    return token;
  }

  /** The attempt ended: its open questions are answered no. */
  close(token: string): void {
    const run = this.runs.get(token);
    this.runs.delete(token);
    if (!run) return;
    for (const ask of this.asks.values())
      if (ask.job_id === run.jobId && ask.state === 'open') {
        ask.state = 'expired';
        ask.answer = ask.kind === 'permission' ? 'deny' : null;
      }
  }

  jobOf(token: string | undefined): string | null {
    return (token && this.runs.get(token)?.jobId) || null;
  }

  /**
   * Put a question. A permission in a scope the person already allowed for
   * this chat is answered at once, without a card.
   */
  ask(
    token: string,
    input: Pick<LiveAsk, 'kind' | 'what' | 'why'> &
      Partial<Pick<LiveAsk, 'options' | 'free_text' | 'scope'>>,
  ): LiveAsk | null {
    const run = this.runs.get(token);
    if (!run) return null;
    this.sweep();
    const ask: LiveAsk = {
      id: `ask_${randomBytes(9).toString('hex')}`,
      job_id: run.jobId,
      kind: input.kind,
      created_at: new Date(this.now()).toISOString(),
      what: input.what,
      why: input.why,
      options: input.kind === 'permission' ? PERMISSION_OPTIONS : (input.options ?? []),
      free_text: input.kind === 'choice' && input.free_text === true,
      scope: input.scope ?? null,
      state: 'open',
      answer: null,
    };
    if (ask.kind === 'permission' && ask.scope && this.always.get(run.jobId)?.has(ask.scope)) {
      ask.state = 'answered';
      ask.answer = 'always';
    }
    this.asks.set(ask.id, ask);
    return ask;
  }

  /** A question as its run sees it; null once it is not that run's. */
  poll(token: string, id: string): LiveAsk | null {
    const run = this.runs.get(token);
    const ask = this.asks.get(id);
    if (!run || !ask || ask.job_id !== run.jobId) return null;
    if (ask.state === 'open' && this.now() - Date.parse(ask.created_at) > ASK_TIMEOUT_MS) {
      ask.state = 'expired';
      ask.answer = ask.kind === 'permission' ? 'deny' : null;
    }
    return ask;
  }

  /** The chat's questions: open ones, and ones answered a moment ago. */
  list(jobId: string): LiveAsk[] {
    this.sweep();
    return [...this.asks.values()]
      .filter((ask) => ask.job_id === jobId && ask.state !== 'expired')
      .sort((a, b) => a.created_at.localeCompare(b.created_at));
  }

  get(id: string): LiveAsk | undefined {
    return this.asks.get(id);
  }

  /** The person's answer. False when the question is gone or already answered. */
  answer(id: string, answer: string): boolean {
    const ask = this.asks.get(id);
    if (!ask || ask.state !== 'open') return false;
    const text = answer.trim();
    if (!text) return false;
    if (ask.kind === 'permission') {
      if (!PERMISSION_OPTIONS.some((option) => option.id === text)) return false;
      if (text === 'always' && ask.scope) {
        const scopes = this.always.get(ask.job_id) ?? new Set<string>();
        scopes.add(ask.scope);
        this.always.set(ask.job_id, scopes);
      }
    } else if (!ask.free_text && !ask.options.some((option) => option.id === text)) return false;
    ask.state = 'answered';
    ask.answer = text.slice(0, 2_000);
    return true;
  }

  private sweep(): void {
    const now = this.now();
    for (const [id, ask] of this.asks)
      if (
        ask.state !== 'open' &&
        now - Date.parse(ask.created_at) > ASK_TIMEOUT_MS + KEEP_ANSWERED_MS
      )
        this.asks.delete(id);
  }
}

/**
 * How a tool Claude Code asks about is put to the person. Outlook's tools say
 * what they read; anything else is named as it is.
 */
export function describeTool(
  tool: string,
  input: Record<string, unknown>,
): { what: string; why: string[]; scope: string } {
  const [, server, name] = tool.match(/^mcp__([^_]+(?:_[^_]+)*?)__(.+)$/) ?? [];
  const details = Object.entries(input)
    .filter(([, value]) => value !== undefined && value !== null && value !== '')
    .slice(0, 8)
    .map(([key, value]) => {
      const shown = typeof value === 'string' ? value : JSON.stringify(value);
      return `${key.replace(/_/g, ' ')}: ${shown.length > 300 ? `${shown.slice(0, 300)}…` : shown}`;
    });
  if (server === 'outlook') {
    const calendar = /calendar|event|meeting/i.test(name ?? '');
    return {
      what: calendar
        ? 'Claude wants to read your Outlook calendar'
        : 'Claude wants to read your Outlook mail',
      why: [OUTLOOK_STEPS[name ?? ''] ?? `Use ${name}`, ...details],
      scope: calendar ? 'outlook-calendar' : 'outlook-mail',
    };
  }
  // Claude Code's own tools reach here when the folder fence asks about them.
  const own = OWN_TOOLS[tool];
  if (own)
    return {
      what: own,
      why: details.length ? details : ['No details given.'],
      scope: `tool:${tool}`,
    };
  return {
    what: server ? `Claude wants to use ${name} from ${server}` : `Claude wants to use ${tool}`,
    why: details.length ? details : ['No details given.'],
    scope: server ? `mcp:${server}` : `tool:${tool}`,
  };
}

const OWN_TOOLS: Record<string, string> = {
  Bash: "Claude wants to run a command that reaches outside this chat's folder",
  Read: "Claude wants to read a file outside this chat's folder",
  Glob: "Claude wants to look for files outside this chat's folder",
  Grep: "Claude wants to search files outside this chat's folder",
  Write: "Claude wants to save a file outside this chat's folder",
  Edit: "Claude wants to change a file outside this chat's folder",
  MultiEdit: "Claude wants to change a file outside this chat's folder",
  NotebookEdit: "Claude wants to change a notebook outside this chat's folder",
};

const OUTLOOK_STEPS: Record<string, string> = {
  list_folders: 'List your mail folders',
  search_mail: 'Search your mail',
  list_mail: 'List mail in a folder',
  read_mail: 'Read one mail in full',
  read_thread: 'Read a mail conversation',
  save_attachment: "Copy an attachment into this chat's folder",
  list_events: 'List events on your calendar',
  read_event: 'Read one calendar event',
};

/** The one bridge of this service: the runtime opens runs on it and the API answers them. */
export const claudeBridge = new ClaudeBridge();
