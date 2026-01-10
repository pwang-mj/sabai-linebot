# 菜单问题排查指南

## 🔍 问题症状
- 输入其他关键词正常
- **只有输入"菜单"时没有反应**

## 🔧 排查步骤

### 步骤 1: 启动服务并查看日志

```bash
cd /Users/a117/sabai-linebot
source .venv/bin/activate
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```

**重要**: 保持这个终端窗口打开，观察日志输出

### 步骤 2: 发送"菜单"消息

在你的 LINE Bot 中输入 `菜单`

### 步骤 3: 查看日志输出

在运行 Bot 的终端中，查找以下信息：

#### ✅ 正常流程（应该看到这些日志）
```
[request-id] user_id=xxx menu_show lang_used=zh
[request-id] building buttons template...
[request-id] template built, type=template altText=Menu (zh)
[request-id] reply_message called: reply_token=xxxxx... messages_count=1
[request-id] reply sent status=200
[request-id] menu reply sent successfully
```

#### ❌ 错误情况（可能看到这些日志）

**情况 1: reply_token 为空**
```
[request-id] reply_message called: reply_token=NONE...
[request-id] reply_token is empty or None
```
→ 这意味着 LINE 未能正确发送 replyToken

**情况 2: TOKEN 无效 (401)**
```
[request-id] reply failed status=401 response=...
```
→ 检查 `.env` 中的 `LINE_ACCESS_TOKEN` 是否正确

**情况 3: Signature 验证失败 (403)**
```
[request-id] reply failed status=403 response=...
```
→ 检查 `.env` 中的 `LINE_CHANNEL_SECRET` 是否正确

**情况 4: 其他错误**
```
[request-id] Exception while sending reply to LINE API: ...
[request-id] MENU ERROR: ...
```
→ 查看完整的错误消息进行排查

---

## 📋 常见错误信息及解决方案

| 日志信息 | 原因 | 解决方案 |
|---------|------|--------|
| `reply_token is empty or None` | LINE 未发送 replyToken | 检查 Webhook URL 是否配置正确 |
| `status=401` | TOKEN 过期或无效 | 更新 `.env` 中的 `LINE_ACCESS_TOKEN` |
| `status=403` | Signature 验证失败 | 检查 `LINE_CHANNEL_SECRET` 是否与 LINE 后台一致 |
| `IndexError: list index out of range` | JSON 文件格式错误 | 运行 `python3 -m json.tool content/menu.json` 检查 |
| `KeyError: ...` | JSON 字段缺失 | 检查 `content/menu.json` 是否包含所有必需字段 |

---

## 🚀 快速修复清单

请按顺序检查：

- [ ] **确认 .env 正确**
  ```bash
  cat .env | grep LINE_
  ```
  
- [ ] **验证 JSON 格式**
  ```bash
  python3 -m json.tool content/menu.json
  ```
  
- [ ] **运行诊断脚本**
  ```bash
  python3 diagnose.py
  ```
  
- [ ] **重启 Bot 服务**
  ```bash
  # Ctrl+C 关闭当前运行
  # 然后重新启动
  source .venv/bin/activate
  python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
  ```

- [ ] **手动测试菜单流程**
  ```bash
  python3 test_menu.py
  ```

---

## 📞 需要帮助?

如果看到了特定的错误日志，请将完整的日志信息提供给开发者，包括：

1. **完整的错误日志行**（包括 request-id）
2. **菜单测试脚本的输出**（`python3 test_menu.py`）
3. **诊断脚本的输出**（`python3 diagnose.py`）
4. **.env 文件中的相关配置**（隐藏敏感信息）

这样可以快速定位问题！
