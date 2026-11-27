# SlideGuard · PPT 排版与字体自动检查修复工具

基于纯规则 OOXML 引擎的 Web 应用，支持上传 `.pptx` 文档自动检查并按项勾选修复：
- **中英文字体分离统一**：精确操作 `a:ea`（中文）与 `a:latin`（英文/数字），覆盖文本框、表格、组合图形与图表，同时完整保留原有文字颜色与加粗。
- **字号层级与封面保护**：自动识别首页/章节过渡页大字并保护其字号与布局。
- **排版诊断与交互式 SVG 线框对比**：检测画布越界、文本溢出、内容块重叠与近邻对齐偏差，支持“修复前 / 对比叠加 / 修复后预览”三态切换。
- **中文错别字与英文拼写纠错**：内置高频中文错别字词库与英文拼写检查（自动豁免全大写缩写词、驼峰词与 URL/邮箱），支持一键纠错并完整保留原有字体与颜色样式。
- **多源规范配置**：内置商务汇报、极简学术、科技大屏 3 套预设，支持表单自定义（本地 `localStorage` 持久化）以及上传企业样板 `.pptx` 一键提取规范。

## 本地启动

### 方式一：一键启动（推荐，macOS / Linux）

```bash
./start.sh
```

脚本会自动初始化虚拟环境与依赖（首次运行时）、启动前后端服务并自动打开浏览器访问 `http://127.0.0.1:5173`。

### 方式二：手动分别启动

#### 1. 启动后端（FastAPI，端口 8000）

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 2. 启动前端（React + Vite，端口 5173）

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173` 即可使用（内置「加载示例问题 PPT 体验」按钮，可直接体验完整流程）。

### 3. 运行后端自动化测试

```bash
cd backend
.venv/bin/pytest -v
```
