import { describe, expect, test } from 'bun:test';
import { ASK_TIMEOUT_MS, ClaudeBridge, describeTool } from './bridge.ts';
import { callTool, TOOLS } from './openduet-mcp.ts';

describe('the questions a running Claude Code asks', () => {
  test('a permission is answered once, and "always" covers the chat', () => {
    const bridge = new ClaudeBridge();
    const token = bridge.open('job_1');
    const first = bridge.ask(token, {
      kind: 'permission',
      ...describeTool('mcp__outlook__read_mail', {}),
    });
    expect(first?.state).toBe('open');
    expect(bridge.list('job_1')).toHaveLength(1);
    expect(bridge.list('job_2')).toHaveLength(0);
    expect(bridge.answer(first?.id ?? '', 'maybe')).toBe(false);
    expect(bridge.answer(first?.id ?? '', 'always')).toBe(true);
    expect(bridge.answer(first?.id ?? '', 'deny')).toBe(false);
    // The next Outlook mail read in this chat is allowed without a card; calendar still asks.
    const second = bridge.ask(token, {
      kind: 'permission',
      ...describeTool('mcp__outlook__search_mail', { query: 'x' }),
    });
    expect(second).toMatchObject({ state: 'answered', answer: 'always' });
    const calendar = bridge.ask(token, {
      kind: 'permission',
      ...describeTool('mcp__outlook__list_events', {}),
    });
    expect(calendar?.state).toBe('open');
    // A new run of the same chat keeps the chat's "always".
    bridge.close(token);
    const again = bridge.ask(bridge.open('job_1'), {
      kind: 'permission',
      ...describeTool('mcp__outlook__read_mail', {}),
    });
    expect(again?.answer).toBe('always');
  });

  test('a question left open lapses to a no, and an ended run answers no', () => {
    let now = 0;
    const bridge = new ClaudeBridge(() => now);
    const token = bridge.open('job_1');
    const ask = bridge.ask(token, { kind: 'permission', what: 'x', why: ['y'], scope: 's' });
    now = ASK_TIMEOUT_MS + 1;
    expect(bridge.poll(token, ask?.id ?? '')).toMatchObject({ state: 'expired', answer: 'deny' });
    const other = bridge.ask(token, {
      kind: 'choice',
      what: 'Which?',
      why: [],
      options: [{ id: '1', label: 'A' }],
    });
    bridge.close(token);
    expect(bridge.get(other?.id ?? '')?.state).toBe('expired');
    expect(bridge.poll(token, other?.id ?? '')).toBeNull();
    expect(bridge.ask('nope', { kind: 'choice', what: 'x', why: [] })).toBeNull();
  });

  test('a choice takes one of its options, or own words when allowed', () => {
    const bridge = new ClaudeBridge();
    const token = bridge.open('job_1');
    const strict = bridge.ask(token, {
      kind: 'choice',
      what: 'Which?',
      why: [],
      options: [
        { id: '1', label: 'A' },
        { id: '2', label: 'B' },
      ],
    });
    expect(bridge.answer(strict?.id ?? '', 'C')).toBe(false);
    expect(bridge.answer(strict?.id ?? '', '2')).toBe(true);
    const open = bridge.ask(token, {
      kind: 'choice',
      what: 'Which?',
      why: [],
      options: [{ id: '1', label: 'A' }],
      free_text: true,
    });
    expect(bridge.answer(open?.id ?? '', 'Neither')).toBe(true);
  });

  test('Outlook tools say what they read', () => {
    expect(describeTool('mcp__outlook__save_attachment', { mail_id: 'abc', index: 1 })).toEqual({
      what: 'Claude wants to read your Outlook mail',
      why: ["Copy an attachment into this chat's folder", 'mail id: abc', 'index: 1'],
      scope: 'outlook-mail',
    });
    expect(describeTool('mcp__outlook__read_event', {}).what).toBe(
      'Claude wants to read your Outlook calendar',
    );
    expect(describeTool('Agent', { prompt: 'p' }).scope).toBe('tool:Agent');
  });
});

describe("OpenDuet's MCP server for Claude Code", () => {
  test('offers display and asking tools only', async () => {
    expect(TOOLS.map((tool) => tool.name)).toEqual(['show_mail', 'ask_choice', 'approve']);
    expect((await callTool('show_mail', { subject: 's', body: 'b' })).text).toContain(
      'Nothing was sent',
    );
    expect((await callTool('ask_choice', { question: 'q', options: ['one'] })).error).toBe(true);
    expect((await callTool('send_mail', {})).error).toBe(true);
  });
});

describe('the Outlook reader Claude Code is given', () => {
  test('runs the bundled read-only script with the chosen Python', async () => {
    const { existsSync } = await import('node:fs');
    const { outlookServer, OUTLOOK_SCRIPT } = await import('./outlook.ts');
    expect(existsSync(OUTLOOK_SCRIPT)).toBe(true);
    expect(
      outlookServer({ OPENDUET_HERMES_PYTHON: 'C:\\od\\python\\python.exe' } as never),
    ).toMatchObject({
      command: 'C:\\od\\python\\python.exe',
      args: ['-I', OUTLOOK_SCRIPT],
    });
  });
});
