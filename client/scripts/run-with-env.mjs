/**
 * 在启动 Expo 前加载指定 env 文件（兼容当前 Expo CLI 无 --env-file）
 * 用法: node scripts/run-with-env.mjs .env.dev expo start -c
 */
import { spawn } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const envFile = process.argv[2] ?? '.env.dev';
const envPath = resolve(root, envFile);

if (!existsSync(envPath)) {
  console.error(`[run-with-env] 找不到环境文件: ${envPath}`);
  process.exit(1);
}

for (const line of readFileSync(envPath, 'utf8').split(/\r?\n/)) {
  const trimmed = line.trim();
  if (!trimmed || trimmed.startsWith('#')) continue;
  const eq = trimmed.indexOf('=');
  if (eq <= 0) continue;
  const key = trimmed.slice(0, eq).trim();
  let value = trimmed.slice(eq + 1).trim();
  if (
    (value.startsWith('"') && value.endsWith('"')) ||
    (value.startsWith("'") && value.endsWith("'"))
  ) {
    value = value.slice(1, -1);
  }
  process.env[key] = value;
}

const expoArgs = process.argv.slice(3);
if (expoArgs[0] !== 'expo') {
  console.error('[run-with-env] 参数应以 expo 开头，例如: expo start -c');
  process.exit(1);
}

console.log(`[run-with-env] 已加载 ${envFile}，模式=${process.env.EXPO_PUBLIC_APP_MODE ?? '(未设置)'}`);

const child = spawn('npx', expoArgs, {
  cwd: root,
  stdio: 'inherit',
  shell: true,
  env: process.env,
});

child.on('exit', (code) => process.exit(code ?? 0));
