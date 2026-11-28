import fs from 'fs';
import path from 'path';

let input = '';
for await (const chunk of process.stdin) input += chunk;

let payload = {};
try { payload = JSON.parse(input || '{}'); } catch {}

const workspaces = Array.isArray(payload.workspacePaths) ? payload.workspacePaths : [];
const terminationReason = payload.terminationReason || '';
const runtimeError = payload.error || '';

// Do not trap genuine runtime/system termination.
if (runtimeError || terminationReason === 'error' || terminationReason === 'max_steps_exceeded') {
  process.stdout.write(JSON.stringify({ decision: 'stop' }));
  process.exit(0);
}

for (const ws of workspaces) {
  const sessionPath = path.join(ws, '.visual-clone', 'session.json');
  if (!fs.existsSync(sessionPath)) continue;

  let session;
  try { session = JSON.parse(fs.readFileSync(sessionPath, 'utf8')); }
  catch { continue; }

  if (session.active !== true || session.user_abort === true || session.status === 'BLOCKED') {
    continue;
  }

  const certCandidates = [
    path.join(ws, '.visual-clone', 'qa', 'qa-pass-certificate.json'),
    path.join(ws, 'qa', 'qa-pass-certificate.json')
  ];

  let passed = false;
  for (const certPath of certCandidates) {
    if (!fs.existsSync(certPath)) continue;
    try {
      const cert = JSON.parse(fs.readFileSync(certPath, 'utf8'));
      if (
        cert.status === 'PASS' &&
        cert.all_required_gates_present === true &&
        cert.all_required_gates_pass === true
      ) {
        passed = true;
        break;
      }
    } catch {}
  }

  // Only the gatekeeper certificate counts; writing status:"PASS" into session.json is not enough.
  if (passed) {
    try {
      session.active = false;
      session.status = 'PASS';
      fs.writeFileSync(sessionPath, JSON.stringify(session, null, 2));
    } catch {}
    continue;
  }

  process.stdout.write(JSON.stringify({
    decision: 'continue',
    reason:
      'Visual Clone Suite: this active clone session has no qa-pass-certificate.json. Continue: section_parity.py (measure) → structural actions → section_parity.py --fix → apply verified-patch.css → re-measure → gatekeeper.py. Do not stop at a mismatch report and do not judge parity by eye. If genuinely blocked, set .visual-clone/session.json status to "BLOCKED" with the exact reason.'
  }));
  process.exit(0);
}

// For Stop hooks, any value other than "continue" allows termination.
process.stdout.write(JSON.stringify({ decision: 'stop' }));
