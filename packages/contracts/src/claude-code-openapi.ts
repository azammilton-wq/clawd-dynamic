/**
 * The Claude Code routes in the OpenAPI document: setting up the person's own
 * Claude Code, choosing its model, and the questions it asks while it works.
 * OpenDuet never reads or stores the person's Claude sign-in.
 */
import { z } from 'zod';
import { errorResponse } from './api.ts';

const json = <T extends z.ZodType>(schema: T) => ({
  content: { 'application/json': { schema } },
});
const jsonResponse = <T extends z.ZodType>(description: string, schema: T) => ({
  description,
  ...json(schema),
});
const problem = (description: string) => jsonResponse(description, errorResponse);
const anyObject = z.record(z.string(), z.unknown());
const idParam = { path: z.object({ id: z.string().meta({ description: 'Ask id' }) }) };

export const claudeCodePaths = () => ({
  '/claude-code': {
    get: {
      tags: ['claude-code'],
      summary: 'Whether Claude Code is installed and signed in, and the model it uses',
      responses: { '200': jsonResponse('Claude Code status', anyObject) },
    },
  },
  '/claude-code/install': {
    post: {
      tags: ['claude-code'],
      summary: "Install Anthropic's Claude Code into OpenDuet's folder",
      responses: {
        '202': jsonResponse('Install started', anyObject),
        '409': problem('Already installing'),
      },
    },
  },
  '/claude-code/sign-in': {
    post: {
      tags: ['claude-code'],
      summary: "Start Claude Code's own sign-in, which opens Claude's page",
      responses: { '202': jsonResponse('Sign-in started', anyObject) },
    },
  },
  '/claude-code/model': {
    put: {
      tags: ['claude-code'],
      summary: 'Choose the model Claude Code answers with',
      requestBody: json(z.object({ model: z.string().nullable() })),
      responses: {
        '200': jsonResponse('Model saved', anyObject),
        '400': problem('Unknown model'),
      },
    },
  },
  '/claude-code/asks': {
    get: {
      tags: ['claude-code'],
      summary: 'The open questions Claude Code is waiting on in a conversation',
      requestParams: { query: z.object({ conversation: z.string() }) },
      responses: { '200': jsonResponse('Open asks', anyObject) },
    },
  },
  '/claude-code/asks/{id}': {
    post: {
      tags: ['claude-code'],
      summary: 'Answer one question Claude Code asked',
      requestParams: idParam,
      requestBody: json(anyObject),
      responses: {
        '200': jsonResponse('Answer recorded', anyObject),
        '404': problem('No such ask'),
      },
    },
  },
  '/claude-code/bridge/asks': {
    post: {
      tags: ['claude-code'],
      summary: "Claude Code's run asks the person something (run token only)",
      requestBody: json(anyObject),
      responses: { '201': jsonResponse('Ask opened', anyObject) },
    },
  },
  '/claude-code/bridge/asks/{id}': {
    get: {
      tags: ['claude-code'],
      summary: "The person's answer to one ask, once given (run token only)",
      requestParams: idParam,
      responses: { '200': jsonResponse('Ask state', anyObject) },
    },
  },
});
