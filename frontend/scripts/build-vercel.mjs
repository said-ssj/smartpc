import { writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';

const origin = new URL(process.env.SMARTPC_RENDER_ORIGIN ?? '');
if (
  origin.protocol !== 'https:' ||
  origin.href !== origin.origin + '/' ||
  !origin.hostname.endsWith('.onrender.com')
) {
  throw new Error('SMARTPC_RENDER_ORIGIN debe ser el origen HTTPS del servicio en Render.');
}
const result = spawnSync(process.execPath, ['node_modules/@angular/cli/bin/ng.js', 'build'], {
  stdio: 'inherit',
});
if (result.status !== 0) process.exit(result.status ?? 1);

const root = '.vercel/output';
const { mkdirSync, cpSync } = await import('node:fs');
mkdirSync(root + '/static', { recursive: true });
cpSync('dist/smartpc-frontend/browser', root + '/static', { recursive: true });
writeFileSync(
  root + '/config.json',
  JSON.stringify(
    {
      version: 3,
      routes: [
        { src: '/api/v1/(.*)', dest: origin.origin + '/api/v1/$1' },
        { handle: 'filesystem' },
        { src: '/.*', dest: '/index.html' },
      ],
    },
    null,
    2,
  ),
);
