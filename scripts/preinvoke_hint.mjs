import fs from 'fs';
import path from 'path';

let input = '';
for await (const chunk of process.stdin) input += chunk;

let payload = {};
try { payload = JSON.parse(input || '{}'); } catch {}

const workspaces = Array.isArray(payload.workspacePaths) ? payload.workspacePaths : [];
let active = false;

for (const ws of workspaces) {
  const sessionPath = path.join(ws, '.visual-clone', 'session.json');
  if (!fs.existsSync(sessionPath)) continue;
  try {
    const session = JSON.parse(fs.readFileSync(sessionPath, 'utf8'));
    if (
      session.active === true &&
      session.user_abort !== true &&
      session.status !== 'PASS' &&
      session.status !== 'BLOCKED'
    ) {
      active = true;
      break;
    }
  } catch {}
}

const result = active
  ? {
      injectSteps: [{
        ephemeralMessage:
          'Visual Clone Suite session is active. Parity is measured only with skills/visual-qa-autofix/scripts/section_parity.py (desktop + mobile, ±2px) and certified only by gatekeeper.py. A FAIL is intermediate: structural actions → --fix → apply verified-patch.css → re-measure. Finish only after gatekeeper PASS, genuine BLOCKED, or explicit user abort.'
      }]
    }
  : { injectSteps: [] };

process.stdout.write(JSON.stringify(result));
