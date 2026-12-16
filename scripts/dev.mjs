import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { createServer } from 'node:net';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const windows = process.platform === 'win32';
const candidates = windows
  ? ['backend/.venv/Scripts/python.exe', '.venv/Scripts/python.exe']
  : ['backend/.venv/bin/python', '.venv/bin/python'];
const python = process.env.NUTRIPLAN_PYTHON
  || candidates.map(path => resolve(root, path)).find(existsSync)
  || (windows ? 'python' : 'python3');
const children = [];
let stopping = false;

async function availablePort(start, explicit) {
  for (let port = start; port < start + (explicit ? 1 : 20); port++) {
    const available = await new Promise((accept, reject) => {
      const probe = createServer();
      probe.once('error', error => error.code === 'EADDRINUSE' ? accept(false) : reject(error));
      probe.listen(port, '127.0.0.1', () => probe.close(() => accept(true)));
    });
    if (available) return port;
  }
  throw new Error(`Port ${start} is occupied. Set NUTRIPLAN_BACKEND_PORT or NUTRIPLAN_FRONTEND_PORT.`);
}

function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of children) {
    if (!child.pid || child.exitCode !== null) continue;
    if (windows) spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' });
    else child.kill('SIGTERM');
  }
  setTimeout(() => process.exit(code), 1200).unref();
}

function launch(command, args, cwd, env = {}) {
  const child = spawn(command, args, {
    cwd, env: { ...process.env, ...env }, stdio: 'inherit', windowsHide: true,
  });
  children.push(child);
  child.on('error', error => { console.error(error.message); stop(1); });
  child.on('exit', code => { if (!stopping) stop(code || 0); });
}

async function waitForBackend(url) {
  const deadline = Date.now() + 120000;
  while (!stopping && Date.now() < deadline) {
    try {
      const response = await fetch(`${url}/health`, { signal: AbortSignal.timeout(2000) });
      const body = await response.json();
      if (body.services?.db) return;
    } catch { /* The Python worker may still be importing the application. */ }
    await new Promise(accept => setTimeout(accept, 300));
  }
  throw new Error('Backend did not start. Check DATABASE_URL and backend dependencies.');
}

process.on('SIGINT', () => stop());
process.on('SIGTERM', () => stop());

try {
  const backendPort = await availablePort(Number(process.env.NUTRIPLAN_BACKEND_PORT || 8000), !!process.env.NUTRIPLAN_BACKEND_PORT);
  const frontendPort = await availablePort(Number(process.env.NUTRIPLAN_FRONTEND_PORT || 5173), !!process.env.NUTRIPLAN_FRONTEND_PORT);
  const vite = resolve(root, 'frontend/node_modules/vite/bin/vite.js');
  if (!existsSync(vite)) throw new Error('Run npm install in frontend first.');
  console.log('Starting the NutriPlan backend…');
  const backendArgs = ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(backendPort)];
  if (process.env.NUTRIPLAN_RELOAD === '1') backendArgs.push('--reload', '--reload-dir', 'app');
  launch(python, backendArgs, resolve(root, 'backend'), {
    PYTHONUTF8: '1',
    TESTING_CONSOLE_ENABLED: process.env.TESTING_CONSOLE_ENABLED ?? 'true',
    TESTING_CONSOLE_AUTH_REQUIRED: process.env.TESTING_CONSOLE_AUTH_REQUIRED ?? 'false',
  });
  await waitForBackend(`http://127.0.0.1:${backendPort}`);
  launch(process.execPath, [vite, '--host', '127.0.0.1', '--port', String(frontendPort), '--strictPort'], resolve(root, 'frontend'), {
    DEV_API_TARGET: `http://127.0.0.1:${backendPort}`,
    // Keep Vite running when the launcher is used without an interactive stdin.
    CI: process.env.CI || '1',
  });
  console.log(`\nNutriPlan: http://127.0.0.1:${frontendPort}`);
  console.log(`API docs: http://127.0.0.1:${backendPort}/docs`);
  console.log(`QA Console: http://127.0.0.1:${backendPort}/internal/testing/ui\n`);
} catch (error) {
  console.error(error.message);
  stop(1);
}
