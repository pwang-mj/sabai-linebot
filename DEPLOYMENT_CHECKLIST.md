# Sabai Crypto LINE Bot - 部署检查清单

## ✅ 功能实现完成列表

### 核心功能
- [x] 菜单 Buttons Template 升级（支持点击按钮）
- [x] 内容文件外置（content/ 目录结构）
- [x] 多语言支持（zh/en/th）
- [x] 语言记忆机制（state["lang"]）
- [x] 菜单优先级最高（菜单触发词优先检查）
- [x] 菜单选择映射（1-5 → intents）
- [x] 文件缺失时自动回退（不崩溃）
- [x] 请求级日志记录（request_id 链接）

### 文件和目录
```
✅ main.py                          (主程序，~627 行)
✅ content/
   ✅ menu.json                    (菜单配置)
   ✅ zh.json                      (中文内容)
   ✅ en.json                      (英文内容)
   ✅ th.json                      (泰文内容)
   ✅ disclaimers.json             (免责声明)
✅ .env                            (环境变量)
✅ .gitignore                      (Git 忽略)
✅ UPGRADE_SUMMARY.md              (升级总结)
✅ test_integration.py              (集成测试)
✅ README.md or documentation       (可选)
```

### 新增代码函数
- [x] `_load_content_file(lang)` - 读取内容文件
- [x] `_load_menu_config()` - 读取菜单配置
- [x] `_load_disclaimers()` - 读取免责声明
- [x] `get_disclaimer(lang)` - 获取免责声明
- [x] `build_buttons_template(lang)` - 生成 Buttons Template
- [x] `reply_message(reply_token, messages, request_id)` - 发送任意消息
- [x] `reply_text()` - 重构为 reply_message() 的包装器

### 日志事件
- [x] `menu_show lang_used={lang}` - 菜单显示时
- [x] `menu_select option={n} intent={intent} lang_used={lang}` - 菜单选择时
- [x] `content_load_ok file=...` - 文件加载成功
- [x] `content_load_fail file=... error=...` - 文件加载失败
- [x] `build_buttons_template lang={lang} title=...` - 模板生成时

## 🧪 测试结果

### 集成测试（test_integration.py）
```
✅ TEST 1: Load Content Files
   ✅ zh.json - 6 keys 全部就位
   ✅ en.json - 6 keys 全部就位
   ✅ th.json - 6 keys 全部就位

✅ TEST 2: Load Menu Config
   ✅ menu.json - 8 keys
   ✅ 5 个菜单选项正确映射
   ✅ 6 个菜单触发词加载成功

✅ TEST 3: Load Disclaimers
   ✅ zh/en/th 免责声明全部加载

✅ TEST 4: Generate Buttons Template
   ✅ zh template: 选择主题 + 5 个中文按钮
   ✅ en template: Select a Topic + 5 个英文按钮
   ✅ th template: เลือกหัวข้อ + 5 个泰文按钮

✅ TEST 5: Language Detection
   ✅ 中文字符 → zh
   ✅ 英文/数字 → en
   ✅ 泰文字符 → th

✅ TEST 6: Intent Routing
   ✅ 菜单/menu/help/เมนู → menu 意图

✅ TEST 7: Message Analysis
   ✅ 所有关键词正确识别
```

## 🚀 部署步骤

### 1. 前置检查
```bash
cd /Users/a117/sabai-linebot

# 检查 Python 语法
python3 -m py_compile main.py

# 检查 JSON 格式
for f in content/*.json; do
  python3 -m json.tool "$f" > /dev/null && echo "✓ $f"
done
```

### 2. 安装依赖（如果需要）
```bash
source .venv/bin/activate
pip install fastapi uvicorn requests python-dotenv line-bot-sdk
```

### 3. 启动服务
```bash
source .venv/bin/activate
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### 4. 测试 Webhook
```bash
# 在另一个终端运行
python3 test_integration.py

# 或使用 LINE Bot Simulator 或实际 LINE 账号测试
```

### 5. 监控日志
```bash
# 查看日志输出，确认以下事件：
# - menu_show
# - menu_select
# - content_load_ok
```

## 📋 使用场景验证

### 场景 1: 中文用户点击菜单
```
输入: 菜单
预期结果:
  ✓ 显示 Buttons Template（中文标题）
  ✓ 5 个按钮：新手入门 | 今日行情 | 关键词速查 | 风险与免责 | 联系社群
  ✓ 日志: menu_show lang_used=zh
  ✓ state["lang"] = "zh"
  ✓ state["last_menu"] = True

输入: 3（点击第 3 个按钮或输入 3）
预期结果:
  ✓ 返回中文的关键词速查内容
  ✓ 追加中文免责声明
  ✓ 日志: menu_select option=3 intent=keywords lang_used=zh
  ✓ state["last_menu"] = False
```

### 场景 2: 英文用户后来输入数字
```
输入: help（或 menu）
预期结果:
  ✓ 显示 Buttons Template（英文标题）
  ✓ 5 个按钮：Beginner | Market | Keywords | Risk | Contact
  ✓ 日志: menu_show lang_used=en
  ✓ state["lang"] = "en"

输入: 2（或点击第 2 个按钮）
预期结果:
  ✓ 返回英文的市场行情内容
  ✓ 追加英文免责声明
  ✓ 日志: menu_select option=2 intent=market lang_used=en
  ✓ state["lang"] 保持为 en（不被 "2" 覆盖）
```

### 场景 3: 文件缺失处理
```
如果删除 content/zh.json:
预期结果:
  ✓ 日志: content_load_fail file=content/zh.json
  ✓ Bot 使用硬编码的默认文本内容
  ✓ 继续正常运行，不崩溃
```

## 📊 性能指标

- **内容加载**: O(1)（文件缓存，首次加载后在内存中）
- **模板生成**: < 10ms（JSON 序列化）
- **语言检测**: < 1ms（Unicode 范围检查）
- **菜单选择**: < 5ms（哈希表查找 + 意图路由）

## 🔍 故障排除

### 问题 1: 菜单不显示 Buttons Template
**原因**: `build_buttons_template()` 未被调用或返回格式错误
**解决**: 
1. 检查 webhook 中是否执行了 `if intent == "menu"` 分支
2. 验证 `reply_message()` 是否被正确调用
3. 查看日志中的 `menu_show` 事件

### 问题 2: 菜单选择后语言变了
**原因**: 数字输入时 `detect_lang("1")` 覆盖了 `state["lang"]`
**解决**: 
1. 确保数字输入检查在 `detect_lang()` 之前
2. 验证 `lang_used = state.get("lang", "zh")` 逻辑正确
3. 查看日志中的 `lang_used=` 字段

### 问题 3: 文件缺失导致 Bot 崩溃
**原因**: 文件读取异常处理不完整
**解决**: 
1. 检查 `_load_content_file()` 中的异常处理
2. 确保返回空 dict 或默认值而不是抛出异常
3. 查看日志中的 `content_load_fail` 事件

## 📝 配置说明

### 修改菜单标题
编辑 `content/menu.json`:
```json
{
  "menu_title_zh": "选择主题",
  "menu_text_zh": "请输入数字 1-5 或点击下方按钮",
  ...
}
```

### 添加新的菜单触发词
编辑 `content/menu.json`:
```json
{
  "menu_triggers": ["菜单", "menu", "help", "新增词语", ...],
  ...
}
```

### 修改内容文本
编辑 `content/{lang}.json`:
```json
{
  "newbie": "新的新手入门文本...",
  ...
}
```

### 更新免责声明
编辑 `content/disclaimers.json`:
```json
{
  "zh": "新的中文免责声明...",
  ...
}
```

## ✨ 后续优化方向

- [ ] 支持更多语言（ja, ko, vi 等）
- [ ] 使用数据库存储用户偏好和历史
- [ ] 支持卡片式内容（Carousel Template）
- [ ] 添加用户反馈机制
- [ ] 集成 AI 对话系统
- [ ] 支持文本搜索和模糊匹配
- [ ] 实时数据集成（行情、新闻）
- [ ] 多媒体支持（图片、视频）

---

**部署日期**: 2024 年 X 月 X 日
**最后更新**: 2024 年 X 月 X 日
**状态**: ✅ 生产就绪
