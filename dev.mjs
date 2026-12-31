import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const rootDir = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.join(rootDir, "frontend");
const backendScript = path.join(rootDir, "dev_backend.py");

const isWin = process.platform === "win32";
const venvPython = isWin
  ? path.join(rootDir, "backend", ".venv", "Scripts", "python.exe")
  : path.join(rootDir, "backend", ".venv", "bin", "python");
const pythonBin = fs.existsSync(venvPython) ? venvPython : isWin ? "python" : "python3";

const apiPort = process.env.PORT || "5000";
const readyUrl = `http://127.0.0.1:${apiPort}/api/health/ready`;

const children = [];
let shuttingDown = false;

function prefixStream(stream, label) {
  if (!stream) return;
  let buffer = "";
  stream.on("data", (chunk) => {
    buffer += chunk.toString();
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (line.length > 0) {
        process.stdout.write(`[${label}] ${line}\n`);
      }
    }
  });
  stream.on("end", () => {
    if (buffer.length > 0) {
      process.stdout.write(`[${label}] ${buffer}\n`);
    }
  });
}

function killTree(child) {
  if (!child || child.exitCode !== null) return;
  if (isWin) {
    spawn("taskkill", ["/pid", String(child.pid), "/T", "/F"], {
      stdio: "ignore",
      windowsHide: true,
    });
  } else {
    try {
      child.kill("SIGTERM");
    } catch {
      // ignore
    }
  }
}

function shutdown(exitCode = 0) {
  if (shuttingDown) return;
  shuttingDown = true;
  for (const child of children) {
    killTree(child);
  }
  setTimeout(() => process.exit(exitCode), 300);
}

process.on("SIGINT", () => shutdown(0));
process.on("SIGTERM", () => shutdown(0));

async function waitForBackend(timeoutMs = 60000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (shuttingDown) return false;
    try {
      const res = await fetch(readyUrl);
      if (res.ok) return true;
    } catch {
      // still booting
    }
    await new Promise((r) => setTimeout(r, 400));
  }
  return false;
}

console.log("[dev] Starting CraveCloud (in-memory DynamoDB + Flask API + React Vite)...");

const backend = spawn(pythonBin, [backendScript], {
  cwd: rootDir,
  stdio: ["ignore", "pipe", "pipe"],
  env: { ...process.env, PYTHONUNBUFFERED: "1" },
  windowsHide: true,
});
children.push(backend);
prefixStream(backend.stdout, "backend");
prefixStream(backend.stderr, "backend");

backend.on("exit", (code) => {
  if (!shuttingDown) {
    console.error(`[dev] Backend exited with code ${code ?? 1}. Stopping frontend...`);
    shutdown(code ?? 1);
  }
});

const ready = await waitForBackend();
if (!ready) {
  if (!shuttingDown) {
    console.error("[dev] Backend did not become ready in time. Stopping...");
    shutdown(1);
  }
} else {
  const npmCmd = isWin ? "npm.cmd" : "npm";
  const frontend = spawn(npmCmd, ["run", "dev"], {
    cwd: frontendDir,
    stdio: ["ignore", "pipe", "pipe"],
    shell: isWin,
    windowsHide: true,
  });
  children.push(frontend);
  prefixStream(frontend.stdout, "frontend");
  prefixStream(frontend.stderr, "frontend");

  frontend.on("exit", (code) => {
    if (!shuttingDown) {
      console.log(`[dev] Frontend exited with code ${code ?? 0}. Stopping backend...`);
      shutdown(code ?? 0);
    }
  });
}
