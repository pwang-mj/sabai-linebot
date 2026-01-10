# Sabai Crypto LINE Bot - 快速开始指南

## 📦 项目结构

```
/Users/a117/sabai-linebot/
├── main.py                    # 核心代码（FastAPI + LINE Bot SDK）
├── .env                       # 环境变量（LINE_CHANNEL_SECRET, LINE_ACCESS_TOKEN）
├── .gitignore                 # Git 忽略文件
├── .venv/                     # Python 虚拟环境
│
├── content/                   # 📁 内容目录（新增）
│   ├── menu.json             # 菜单配置（按钮标签、触发词等）
│   ├── zh.json               # 中文内容（6 个意图的回复文本）
│   ├── en.json               # 英文内容
│   ├── th.json               # 泰文内容
│   └── disclaimers.json      # 免责声明（3 种语言）
│
├── test_integration.py        # 集成测试脚本
├── UPGRADE_SUMMARY.md         # 本次升级详细说明
└── DEPLOYMENT_CHECKLIST.md   # 部署检查清单

```

## 🚀 3 分钟快速启动

### 1️⃣ 进入项目目录
```bash
cd /Users/a117/sabai-linebot
```

### 2️⃣ 激活虚拟环境
```bash
source .venv/bin/activate
```

### 3️⃣ 启动 Bot 服务
```bash
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```

你会看到:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete
```

### 4️⃣ 验证服务健康状态
```bash
# 新开一个终端，执行：
curl http://localhost:8000/health
```

返回示例:
```json
{
  "ok": true,
  "version": "v1.0",
  "build_time": "2024-01-10T09:25:00"
}
```

### 5️⃣ 配置 LINE Bot Webhook
在 LINE 官方后台（https://manager.line.biz/）:
1. 进入你的 Bot 设置
2. 找到 **Messaging API** 设置
3. 将 **Webhook URL** 设置为: `https://your-domain.com/webhook`
   （如果是本地测试，使用 ngrok: `https://xxx.ngrok.io/webhook`）
4. 确保 **Webhook 使用** 已启用

---

## 📱 功能演示

### 用户场景 1: 点击菜单按钮

**用户输入**: `菜单`

**Bot 响应**: 
```
┌─────────────────────┐
│   选择主题          │
│ 请输入数字 1-5      │
│ 或点击下方按钮:     │
│                     │
│ [新手入门][今日行情] │
│ [关键词速查][风险] │
│ [联系社群]          │
└─────────────────────┘
```

**用户点击**: 第 3 个按钮（或输入 `3`）

**Bot 响应**: 
```
🔍 关键词速查

BTC = 比特币，第一个区块链数字货币
ETH = 以太坊，支持智能合约的区块链
RWA = 实世资产上链...
[更多内容...]

⚠️ 免责声明：本信息仅作教育用途...
```

### 用户场景 2: 其他语言

**用户输入**: `help`（或 `menu`）

**Bot 响应**: Buttons Template 用英文显示

```
┌──────────────────────┐
│   Select a Topic     │
│ Please enter 1-5:    │
│                      │
│ [Beginner][Market]   │
│ [Keywords][Risk]     │
│ [Contact]            │
└──────────────────────┘
```

**用户输入**: `4`

**Bot 响应**: 英文的风险和免责声明

---

## 🧪 运行测试

### 快速测试
```bash
source .venv/bin/activate
python3 test_integration.py
```

输出示例:
```
TEST 1: Load Content Files
✓ zh.json loaded: 6 keys
✓ en.json loaded: 6 keys
✓ th.json loaded: 6 keys

TEST 2: Load Menu Config
✓ menu.json loaded: 8 keys
  ✅ Menu has 5 options

TEST 3: Load Disclaimers
✓ zh: ⚠️ 免责声明：本信息仅作教育用途...

[... 更多测试项 ...]

✅ ALL TESTS PASSED
```

### 手动测试 Webhook
```bash
# 使用 curl 发送测试消息
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -H "X-Line-Signature: <signature>" \
  -d '{
    "events": [{
      "type": "message",
      "message": {"type": "text", "text": "菜单"},
      "replyToken": "test-token",
      "source": {"userId": "test-user"}
    }]
  }'
```

---

## ⚙️ 环境配置

### .env 文件示例
```env
# LINE Bot Configuration
LINE_CHANNEL_SECRET=your_channel_secret_here
LINE_ACCESS_TOKEN=your_access_token_here

# Optional: Proxy or additional config
# PROXY=http://proxy.example.com:8080
```

### 获取 LINE Bot 凭证
1. 访问 https://developers.line.biz/ja/
2. 登录你的 LINE 官方账号
3. 创建或选择你的 Bot
4. 在 **Messaging API** 标签中找到:
   - Channel Secret
   - Channel Access Token

---

## 📝 自定义内容

### 修改菜单按钮标签
编辑 `content/menu.json`:
```json
{
  "menu_options": [
    {
      "number": "1",
      "label_zh": "新手入门",
      "label_en": "Beginner",
      "label_th": "เริ่มต้น",
      "intent": "newbie"
    },
    ...
  ]
}
```

### 修改菜单回复内容
编辑 `content/zh.json` (或 en.json / th.json):
```json
{
  "newbie": "你的自定义新手入门内容...",
  "market": "你的自定义市场行情内容...",
  ...
}
```

### 修改免责声明
编辑 `content/disclaimers.json`:
```json
{
  "zh": "你的自定义中文免责声明...",
  "en": "Your custom English disclaimer...",
  "th": "ข้อความปฏิเสธความรับผิดชอบที่กำหนดเองของคุณ..."
}
```

---

## 📊 监控和日志

### 日志位置
Bot 日志输出到 stdout，你可以:
```bash
# 运行时查看日志
python3 -m uvicorn main:app --log-level debug

# 或重定向到文件
python3 -m uvicorn main:app > bot.log 2>&1 &
tail -f bot.log
```

### 关键日志事件
```
[request_id] user_id={user_id} menu_show lang_used={lang}
[request_id] user_id={user_id} menu_select option={number} intent={intent} lang_used={lang}
[request_id] content_load_ok file=content/zh.json
[request_id] content_load_fail file=content/menu.json error=...
```

---

## 🐛 常见问题

### Q: Buttons 按钮没有显示
**A**: 
1. 检查 LINE 官方账号是否使用最新的 LINE 客户端
2. 验证 `.env` 文件中的 TOKEN 是否正确
3. 查看日志中的 `build_buttons_template` 事件

### Q: 菜单选择后语言变了
**A**: 
这个问题已在本次升级中修复。如果仍然出现，检查:
1. 数字输入时是否跳过了 `detect_lang()`
2. `state["lang"]` 是否被正确保存
3. 日志中 `lang_used=` 字段的值

### Q: 无法加载 content/zh.json
**A**:
1. 确认文件存在: `ls -la content/`
2. 检查 JSON 格式: `python3 -m json.tool content/zh.json`
3. 查看日志中的 `content_load_fail` 事件

### Q: 启动时出现 "ModuleNotFoundError: No module named 'requests'"
**A**:
```bash
source .venv/bin/activate
pip install -r requirements.txt
# 或手动安装
pip install fastapi uvicorn requests python-dotenv
```

---

## 📚 文档和参考

- **本次升级说明**: 见 `UPGRADE_SUMMARY.md`
- **部署检查清单**: 见 `DEPLOYMENT_CHECKLIST.md`
- **LINE Messaging API**: https://developers.line.biz/
- **FastAPI 文档**: https://fastapi.tiangolo.com/

---

## 💡 提示

### 开发时建议
1. 使用 ngrok 进行本地测试: `ngrok http 8000`
2. 在 .env 中保留测试 TOKEN，生产环境使用不同的 TOKEN
3. 定期检查日志中的 `content_load_fail` 事件
4. 使用 `test_integration.py` 验证修改

### 生产环境建议
1. 使用 HTTPS Webhook URL（不是 HTTP）
2. 定期备份 `content/` 目录
3. 使用 PM2 或 Supervisor 管理进程
4. 配置日志收集和监控告警
5. 定期更新依赖包

---

## 🎯 下一步

1. ✅ 验证所有功能正常运行
2. 📝 根据需要自定义 `content/*.json` 文件
3. 🚀 部署到生产服务器
4. 📊 监控日志并收集用户反馈
5. 🔄 持续优化和改进

---

**开始日期**: 2024 年 X 月 X 日
**更新日期**: 2024 年 1 月 10 日
**版本**: v1.0 (Buttons Template & Content Externalization)

💬 如有问题，请查看 `DEPLOYMENT_CHECKLIST.md` 中的故障排除部分。
