/**
 * Cards Claude Code asks the chat to show through OpenDuet's own MCP server
 * (runtime/claude-code/openduet-mcp.ts). A mail block shows a mail and has no
 * button that sends it: it is for reading and copying.
 */
import { type ResultCard, resultCard } from '@openduet/contracts';

export const SHOW_MAIL_TOOL = 'mcp__openduet__show_mail';
/** The meta a mail block carries; the chat gives such a card a Copy button. */
export const MAIL_META = /^Email\b/;

const line = (value: unknown, max = 4_000): string | null => {
  if (typeof value !== 'string') return null;
  const text = value.replace(/\s+/g, ' ').trim();
  return text ? text.slice(0, max) : null;
};

const body = (value: unknown): string | null => {
  if (typeof value !== 'string') return null;
  const text = value.replace(/\r\n/g, '\n').trim();
  if (!text) return null;
  return text.length > 4_000 ? `${text.slice(0, 3_990)}\n[…]` : text;
};

export function displayCard(tool: string, callId: string, args: unknown): ResultCard | null {
  if (tool !== SHOW_MAIL_TOOL || !args || typeof args !== 'object') return null;
  const input = args as Record<string, unknown>;
  const text = body(input.body);
  if (!text) return null;
  const subject = line(input.subject, 300) ?? '(no subject)';
  const from = line(input.from, 300);
  const to = line(input.to, 1_000);
  const cc = line(input.cc, 1_000);
  const date = line(input.date, 100);
  const attachments = Array.isArray(input.attachments)
    ? input.attachments.map((name) => line(name, 200)).filter(Boolean)
    : [];
  const received = input.kind === 'received' || (Boolean(from) && input.kind !== 'draft');
  const meta = received
    ? `Email${from ? ` from ${from}` : ''}${date ? ` · ${date}` : ''}`
    : `Email draft${to ? ` to ${to}` : ''} · not sent`;
  const facts = [
    { label: 'Draft', value: text },
    ...(received && to ? [{ label: 'To', value: to }] : []),
    ...(cc ? [{ label: 'Cc', value: cc }] : []),
    ...(!received && date ? [{ label: 'Date', value: date }] : []),
    ...(attachments.length
      ? [{ label: 'Attachments', value: attachments.join(', ').slice(0, 4_000) }]
      : []),
  ];
  const parsed = resultCard.safeParse({
    id: `mail_${callId}`.slice(0, 240),
    title: subject,
    meta,
    facts,
    primary_action: null,
    secondary_actions: [],
    source_connection: null,
  });
  return parsed.success ? parsed.data : null;
}
