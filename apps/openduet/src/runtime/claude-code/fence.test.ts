import { describe, expect, test } from 'bun:test';
import { fenceSettings, runSettings } from './adapter.ts';
import { fenceDecision, namedPaths } from './fence.ts';

const ROOTS = [
  'C:\\OpenDuet\\data\\work\\job_1',
  'C:\\OpenDuet\\python',
  'C:\\Users\\me\\AppData\\Local\\Temp',
];
const win = (tool: string, input: Record<string, unknown>) =>
  fenceDecision(
    { tool_name: tool, tool_input: input, cwd: ROOTS[0] },
    ROOTS,
    'win32',
    'C:\\Users\\me',
  );

describe("the chat's folder as a fence", () => {
  test('steps inside the folder and the bundled tools run as they are', () => {
    expect(win('Write', { file_path: 'report.xlsx' })).toEqual({ ask: false });
    expect(win('Write', { file_path: 'C:\\OpenDuet\\data\\work\\job_1\\out\\a.docx' })).toEqual({
      ask: false,
    });
    expect(win('Read', { file_path: 'c:/openduet/data/work/job_1/a.csv' })).toEqual({ ask: false });
    expect(win('Bash', { command: 'python make_sheet.py > out.txt 2>/dev/null' })).toEqual({
      ask: false,
    });
    expect(win('Bash', { command: '"C:\\OpenDuet\\python\\python.exe" -c "print(1)"' })).toEqual({
      ask: false,
    });
    expect(win('Bash', { command: 'ls /c/OpenDuet/data/work/job_1' })).toEqual({ ask: false });
    expect(win('Glob', { pattern: '**/*.xlsx' })).toEqual({ ask: false });
  });

  test('a step aimed elsewhere is asked first', () => {
    expect(win('Read', { file_path: 'C:\\OpenDuet\\data\\keys.json' })).toMatchObject({
      ask: true,
    });
    expect(win('Write', { file_path: '..\\job_2\\x.txt' })).toMatchObject({ ask: true });
    expect(win('Edit', { file_path: '~/Documents/plan.docx' })).toMatchObject({ ask: true });
    expect(win('Grep', { pattern: 'x', path: 'D:\\Projects' })).toMatchObject({ ask: true });
    expect(win('Bash', { command: 'cat /c/Users/me/Documents/secret.txt' })).toMatchObject({
      ask: true,
    });
    expect(win('Bash', { command: 'copy C:\\Windows\\win.ini .' })).toMatchObject({ ask: true });
    expect(win('Bash', { command: 'cd .. && ls' })).toMatchObject({ ask: true });
    expect(win('Bash', { command: 'type %USERPROFILE%\\Desktop\\a.txt' })).toMatchObject({
      ask: true,
    });
  });

  test('finds the paths a command names', () => {
    expect(namedPaths('cp a.txt C:/Users/me/x && ls /d/data', 'win32')).toEqual([
      'C:/Users/me/x',
      '/d/data',
    ]);
    expect(namedPaths('cat ~/notes /etc/passwd', 'linux')).toEqual(['~/notes', '/etc/passwd']);
  });

  test('is given to Claude Code as a PreToolUse hook with its folders', () => {
    const settings = fenceSettings(
      { command: 'C:\\OpenDuet\\bin\\bun.exe', args: ['C:\\OpenDuet\\fence.ts'], roots: [] },
      ['C:\\w'],
    );
    expect(settings.hooks.PreToolUse).toEqual([
      {
        matcher: 'Bash|Read|Write|Edit|MultiEdit|NotebookEdit|Glob|Grep',
        hooks: [
          {
            type: 'command',
            command: '"C:/OpenDuet/bin/bun.exe" "C:/OpenDuet/fence.ts" --root "C:/w"',
            timeout: 20,
          },
        ],
      },
    ]);
  });

  test('every run asks Claude Code for its thinking summary, fenced or not', () => {
    expect(runSettings(null)).toEqual({ showThinkingSummaries: true });
    const fenced = runSettings({
      fence: { command: 'bun', args: ['fence.ts'], roots: [] },
      roots: ['/w'],
    });
    expect(fenced.showThinkingSummaries).toBe(true);
    expect(fenced.hooks?.PreToolUse).toBeDefined();
  });
});
