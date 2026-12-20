/**
 * OpenDuet's own MCP server for Claude Code, started by Claude Code for one
 * run (stdio, one JSON message per line). It gives Claude three things the
 * chat can show and nothing that changes the world:
 *
 * - `show_mail`: put a mail in the chat as a mail block. It is shown only; it
 *   has no send button and nothing is sent anywhere.
 * - `ask_choice`: ask the person to pick from a few options, and wait.
 * - `approve`: Claude Code's permission prompt. A tool it was not given (an
 *   Outlook tool, say) is put to the person as Allow once / Always allow for
 *   this chat / Deny, and Claude Code waits for the answer.
 *
 * The questions go to the OpenDuet service at OPENDUET_BRIDGE_URL with this
 * run's OPENDUET_BRIDGE_TOKEN; the service shows them in the chat.
 */
import { createInterface } from 'node:readline';

const BRIDGE = process.env.OPENDUET_BRIDGE_URL ?? '';
const TOKEN = process.env.OPENDUET_BRIDGE_TOKEN ?? '';
const POLL_MS = Number(process.env.OPENDUET_BRIDGE_POLL_MS ?? 1_000);

type Json = Record<string, unknown>;

export const TOOLS = [
  {
    name: 'show_mail',
    description:
      'Show a mail in the chat as a mail block: an email you drafted for the person, or one you read. It is display only and is never sent; the person copies it if they want it. Use it whenever your answer includes an email.',
    inputSchema: {
      type: 'object',
      properties: {
        subject: { type: 'string' },
        body: { type: 'string', description: 'The mail text, plain.' },
        from: { type: 'string' },
        to: { type: 'string' },
        cc: { type: 'string' },
        date: { type: 'string' },
        attachments: { type: 'array', items: { type: 'string' } },
        kind: {
          type: 'string',
          enum: ['draft', 'received'],
          description: 'draft: you wrote it for the person. received: it is a mail they got.',
        },
      },
      required: ['subject', 'body'],
      additionalProperties: false,
    },
  },
  {
    name: 'ask_choice',
    description:
      'Ask the person to choose between two to four options and wait for the answer. Use it when you cannot go on without their choice.',
    inputSchema: {
      type: 'object',
      properties: {
        question: { type: 'string' },
        options: { type: 'array', items: { type: 'string' }, minItems: 2, maxItems: 4 },
        allow_other: {
          type: 'boolean',
          description: 'Whether they may answer in their own words instead.',
        },
      },
      required: ['question', 'options'],
      additionalProperties: false,
    },
  },
  {
    name: 'approve',
    description: "Claude Code's permission prompt: asks the person in OpenDuet.",
    inputSchema: {
      type: 'object',
      properties: {
        tool_name: { type: 'string' },
        input: { type: 'object' },
        tool_use_id: { type: 'string' },
      },
      required: ['tool_name', 'input'],
    },
  },
] as const;

async function bridge(path: string, init?: RequestInit): Promise<Json> {
  const response = await fetch(`${BRIDGE}${path}`, {
    ...init,
    headers: {
      'content-type': 'application/json',
      'x-openduet-bridge': TOKEN,
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) throw new Error(`OpenDuet answered ${response.status}`);
  return (await response.json()) as Json;
}

/** Post a question and wait until the person answers it, or it lapses. */
async function askAndWait(body: Json): Promise<{ state: string; answer: string | null }> {
  const asked = await bridge('/claude-code/bridge/asks', {
    method: 'POST',
    body: JSON.stringify(body),
  });
  let ask = asked;
  while (ask.state === 'open') {
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    ask = await bridge(`/claude-code/bridge/asks/${encodeURIComponent(String(asked.id))}`);
  }
  return { state: String(ask.state), answer: typeof ask.answer === 'string' ? ask.answer : null };
}

export async function callTool(
  name: string,
  args: Json,
): Promise<{ text: string; error?: boolean }> {
  if (name === 'show_mail') return { text: 'The mail is shown in the chat. Nothing was sent.' };
  if (name === 'ask_choice') {
    const options = Array.isArray(args.options) ? args.options.map(String).slice(0, 4) : [];
    if (options.length < 2) return { text: 'Give two to four options.', error: true };
    const { state, answer } = await askAndWait({
      kind: 'choice',
      what: String(args.question ?? ''),
      options: options.map((label, index) => ({ id: String(index + 1), label })),
      free_text: args.allow_other === true,
    });
    if (state !== 'answered' || !answer)
      return { text: 'The person did not answer in time. Go on without it, or say what you need.' };
    const picked = options[Number(answer) - 1];
    return { text: picked ? `They chose: ${picked}` : `They answered: ${answer}` };
  }
  if (name === 'approve') {
    const input = (args.input && typeof args.input === 'object' ? args.input : {}) as Json;
    try {
      const { answer } = await askAndWait({
        kind: 'permission',
        tool: String(args.tool_name ?? ''),
        input,
      });
      const allowed = answer === 'allow_once' || answer === 'always';
      return {
        text: JSON.stringify(
          allowed
            ? { behavior: 'allow', updatedInput: input }
            : { behavior: 'deny', message: 'The person did not allow this.' },
        ),
      };
    } catch (error) {
      return {
        text: JSON.stringify({
          behavior: 'deny',
          message: `Could not ask the person: ${String(error)}`,
        }),
      };
    }
  }
  return { text: `No tool named ${name}.`, error: true };
}

async function handle(message: Json): Promise<Json | null> {
  const id = message.id;
  if (id === undefined || id === null) return null; // a notification
  const params = (message.params ?? {}) as Json;
  switch (message.method) {
    case 'initialize':
      return {
        jsonrpc: '2.0',
        id,
        result: {
          protocolVersion: String(params.protocolVersion ?? '2025-06-18'),
          capabilities: { tools: {} },
          serverInfo: { name: 'openduet', version: '1.0.0' },
        },
      };
    case 'ping':
      return { jsonrpc: '2.0', id, result: {} };
    case 'tools/list':
      return { jsonrpc: '2.0', id, result: { tools: TOOLS } };
    case 'tools/call': {
      const result = await callTool(String(params.name ?? ''), (params.arguments ?? {}) as Json);
      return {
        jsonrpc: '2.0',
        id,
        result: { content: [{ type: 'text', text: result.text }], isError: result.error === true },
      };
    }
    default:
      return { jsonrpc: '2.0', id, error: { code: -32601, message: 'Method not found' } };
  }
}

if (import.meta.main) {
  const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
  lines.on('line', (line) => {
    if (!line.trim()) return;
    let message: Json;
    try {
      message = JSON.parse(line) as Json;
    } catch {
      return;
    }
    // Calls run side by side: one waiting on the person does not hold up the rest.
    void handle(message).then(
      (reply) => {
        if (reply) process.stdout.write(`${JSON.stringify(reply)}\n`);
      },
      (error) => {
        if (message.id !== undefined)
          process.stdout.write(
            `${JSON.stringify({ jsonrpc: '2.0', id: message.id, error: { code: -32603, message: String(error) } })}\n`,
          );
      },
    );
  });
}
