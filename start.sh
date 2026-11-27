#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  echo ""
  echo "正在停止 SlideGuard 服务..."
  if [[ -n "$FRONTEND_PID" ]] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
  if [[ -n "$BACKEND_PID" ]] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

command -v python3 >/dev/null 2>&1 || { echo "错误：未检测到 python3，请先安装 Python 3.10+"; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "错误：未检测到 npm，请先安装 Node.js"; exit 1; }

# 1. 初始化后端环境
if [[ ! -x "$BACKEND_DIR/.venv/bin/uvicorn" ]]; then
  echo "[1/4] 初始化后端 Python 虚拟环境并安装依赖..."
  python3 -m venv "$BACKEND_DIR/.venv"
  "$BACKEND_DIR/.venv/bin/pip" install -q -r "$BACKEND_DIR/requirements.txt"
else
  echo "[1/4] 后端虚拟环境已就绪"
fi

# 2. 初始化前端依赖
if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
  echo "[2/4] 安装前端 npm 依赖..."
  (cd "$FRONTEND_DIR" && npm install --ignore-scripts --no-audit --no-fund)
else
  echo "[2/4] 前端依赖已就绪"
fi

# 3. 启动后端服务 (8000)
if lsof -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "[3/4] 检测到 8000 端口已在运行，复用现有后端服务"
else
  echo "[3/4] 启动后端 FastAPI 服务 (http://127.0.0.1:8000)..."
  (cd "$BACKEND_DIR" && PYTHONPATH=. .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000) &
  BACKEND_PID=$!
fi

# 4. 启动前端服务 (5173)
if lsof -iTCP:5173 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "[4/4] 检测到 5173 端口已在运行，复用现有前端服务"
else
  echo "[4/4] 启动前端 Vite 服务 (http://127.0.0.1:5173)..."
  (cd "$FRONTEND_DIR" && npm run dev -- --host 127.0.0.1 --port 5173) &
  FRONTEND_PID=$!
fi

# 等待服务就绪并打开浏览器
sleep 2
URL="http://127.0.0.1:5173"
echo ""
echo "SlideGuard 已启动：$URL"
echo "按 Ctrl+C 停止服务"

if command -v open >/dev/null 2>&1; then
  open "$URL" >/dev/null 2>&1 || true
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$URL" >/dev/null 2>&1 || true
fi

if [[ -n "$BACKEND_PID" || -n "$FRONTEND_PID" ]]; then
  wait
fi
