import type { Hono } from 'hono';

/**
 * Claude Code on the mock computer. It starts not installed (or at
 * MOCK_CLAUDE_CODE: missing, signed-out, ready); installing takes a few
 * seconds and prints the installer's lines, and a sign-in finishes a few
 * seconds after its window "opens". POST /__mock/claude-code/<stage> jumps to
 * a stage, for screenshots.
 */
type Stage = 'missing' | 'signed-out' | 'ready';

const INSTALL_LINES = [
  'Setting up Claude Code...',
  'Downloading Claude Code for windows-x64',
  'Verifying the download',
  'Installing to C:\\Users\\you\\.local\\bin\\claude.exe',
  '✔ Claude Code successfully installed!',
  '  Version: 2.1.353',
  '  Location: C:\\Users\\you\\.local\\bin\\claude.exe',
];

export function mountClaudeCodeMock(app: Hono) {
  const initial = (process.env.MOCK_CLAUDE_CODE as Stage | undefined) ?? 'missing';
  let installed = initial !== 'missing';
  let signedIn = initial === 'ready';
  let install: {
    running: boolean;
    exit_code: number | null;
    started_at: string;
    log: string;
  } | null = null;
  let signInOpenedAt: string | null = null;
  let model = '';
  const MODELS = [
    { value: '', label: "Claude Code's default" },
    { value: 'opus', label: 'Opus: the most capable' },
    { value: 'sonnet', label: 'Sonnet: fast, for everyday work' },
    { value: 'haiku', label: 'Haiku: the quickest' },
  ];
  const timers: ReturnType<typeof setTimeout>[] = [];
  const later = (ms: number, run: () => void) => timers.push(setTimeout(run, ms));

  app.get('/claude-code', (c) =>
    c.json({
      engine: true,
      platform: 'win32',
      billing: 'sign_in',
      installed,
      path: installed ? 'C:\\Users\\you\\.local\\bin\\claude.exe' : null,
      version: installed ? '2.1.353' : null,
      signedIn,
      method: signedIn ? 'claude.ai' : null,
      problem: null,
      install,
      sign_in_opened_at: signInOpenedAt,
      model: { picked: model, current: model || null, options: MODELS },
    }),
  );

  app.put('/claude-code/model', async (c) => {
    const body = (await c.req.json().catch(() => ({}))) as { model?: string };
    model = body.model ?? '';
    return c.json({ picked: model, current: model || null });
  });

  app.post('/claude-code/install', (c) => {
    if (install?.running) return c.json({ started: false, reason: 'already_running' }, 409);
    if (installed) return c.json({ started: false, reason: 'already_installed' }, 409);
    const state = {
      running: true,
      exit_code: null as number | null,
      started_at: new Date().toISOString(),
      log: '',
    };
    install = state;
    INSTALL_LINES.forEach((line, index) =>
      later(700 * (index + 1), () => {
        state.log += `${line}\n`;
      }),
    );
    later(700 * (INSTALL_LINES.length + 1), () => {
      state.running = false;
      state.exit_code = 0;
      installed = true;
    });
    return c.json({ started: true }, 202);
  });

  app.post('/claude-code/sign-in', (c) => {
    if (!installed)
      return c.json(
        {
          error: { code: 'claude_code_missing', message: 'Install Claude Code before signing in.' },
        },
        409,
      );
    signInOpenedAt = new Date().toISOString();
    later(6000, () => {
      signedIn = true;
    });
    return c.json({
      opened: true,
      command: '"C:\\Users\\you\\.local\\bin\\claude.exe" auth login',
    });
  });

  app.post('/__mock/claude-code/:stage', (c) => {
    for (const timer of timers.splice(0)) clearTimeout(timer);
    const stage = c.req.param('stage') as Stage;
    installed = stage !== 'missing';
    signedIn = stage === 'ready';
    install = null;
    signInOpenedAt = null;
    return c.json({ stage });
  });
}
