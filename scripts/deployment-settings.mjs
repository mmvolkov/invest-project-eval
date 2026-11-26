// Output goes directly to the remote release command's stdin.
import { DEFAULT_AI_CONFIG } from '../src/ai/config.js';

const env = process.env;
if (!env.AI_API_KEY?.trim()) throw new Error('Missing AI_API_KEY');
const server = { PROVIDER_KEY: env.AI_API_KEY.trim() };
if (env.AI_PROXY_BASE_URL) server.BASE_URL = env.AI_PROXY_BASE_URL.trim();
if (env.AI_MODEL) server.MODEL = env.AI_MODEL.trim();
if (env.AI_PROXY_ORIGINS) {
  server.ALLOWED_ORIGINS = env.AI_PROXY_ORIGINS.split(',').map(s => s.trim()).filter(Boolean);
}
process.stdout.write(JSON.stringify({ server, client: DEFAULT_AI_CONFIG }));
