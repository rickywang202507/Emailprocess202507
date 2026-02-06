# AI Mailguard (智能邮件处理助手)

![Version](https://img.shields.io/badge/version-1.1.0-blue)
![Status](https://img.shields.io/badge/status-Stable-green)

AI Mailguard 是一款专为东航多伦多营业部设计的智能邮件管理与自动回复系统。它结合了 Google Gemini 2.0 的多模态视觉能力与 RAG (检索增强生成) 技术，旨在提高处理旅客咨询和代理业务的效率。

## 🚀 核心功能

- **智能分类**：自动识别邮件优先级（紧急/业务/通知）并打标。
- **双重人格 AI 回复**：针对旅客 (B2C) 和代理 (B2B) 自动切换语气和专业术语。
- **RAG 知识库管理**：基于本地业务文档（PDF/TXT）进行回复，确保政策准确性。
- **视觉扫描**：直接识别邮件附件中的图片、PDF、手写条据等内容。
- **混合运行模式**：
  - **Dry Run (试运行)**：生成草稿待人工审核后发送。
  - **Full Auto (全自动)**：高置信度邮件自动回复并归档。
- **任务中心**：将重要邮件一键转为待办事项进行跟踪。

## 🛠️ 技术栈

- **前端**: React 19 + Vite + Lucide Icons + Tailwind CSS
- **后端**: Python (FastAPI/Flask) + IMAP/SMTP
- **AI 引擎**: Google Gemini 2.0 Flash / Groq (Llama 3.3)
- **数据库**: SQLite (Email cache) + FAISS (Vector Store for RAG)

## 📦 安装与启动

### 环境要求
- Node.js 18+
- Python 3.10+

### 快速开始
1. **安装前端依赖**:
   ```bash
   npm install
   ```
2. **安装后端依赖**:
   ```bash
   cd backend
   pip install -r requirements.txt
   ```
3. **配置环境变量**:
   复制 `.env.example` 并填写您的 `GEMINI_API_KEY` 和邮箱配置。
4. **启动应用**:
   运行根目录下的 `start_app.bat`。

## 📅 版本更新

查看 [CHANGELOG.md](./CHANGELOG.md) 了解详细更新历史。

## 🗺️ 项目路线图

查看 [PROJECT_ROADMAP.md](./PROJECT_ROADMAP.md) 了解未来计划。

---

© 2026 东航多伦多营业部 - 智能办公项目组
