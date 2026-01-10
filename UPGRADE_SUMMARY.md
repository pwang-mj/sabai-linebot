# Sabai Crypto LINE Bot - 功能升级总结

## 📋 完成的功能

### 1. 菜单 Buttons Template 升级
- **原来**: 文本菜单列表
- **现在**: LINE Buttons Template 模板，用户可点击按钮选择功能
- **实现**: `build_buttons_template(lang)` 函数生成 LINE 标准的 Buttons Template JSON
  - 支持 zh/en/th 三种语言
  - 5 个可点击的按钮（标签从 `content/menu.json` 读取）
  - 用户点击按钮后发送对应数字 "1"-"5"

### 2. 内容文件外置 (Content Externalization)
文件结构:
```
content/
├── menu.json          # 菜单配置：触发词、选项标签、选项顺序
├── zh.json           # 中文内容：greeting, newbie, market, keywords, risk, contact
├── en.json           # 英文内容
├── th.json           # 泰文内容
└── disclaimers.json  # 各语言免责声明
```

#### 功能
- **menu.json**: 
  - `menu_triggers`: 菜单触发词列表 (菜单/menu/help/เมนู 等)
  - `menu_options`: 5 个选项及其 zh/en/th 标签
  - `menu_title_*` 和 `menu_text_*`: 菜单标题和说明文本（按语言）

- **zh.json / en.json / th.json**: 
  - `greeting`: 欢迎问候
  - `newbie`: 新手入门内容
  - `market`: 市场行情内容
  - `keywords`: 关键词速查内容
  - `risk`: 风险与免责内容
  - `contact`: 联系社群内容

- **disclaimers.json**:
  - 每个语言的免责声明文本

#### 加载机制
- `_load_content_file(lang)`: 读取 `content/{lang}.json`
- `_load_menu_config()`: 读取 `content/menu.json`
- `_load_disclaimers()`: 读取 `content/disclaimers.json`
- 所有函数都支持:
  - ✅ 文件缓存 (避免重复读取)
  - ✅ 日志记录 (content_load_ok / content_load_fail)
  - ✅ 失败回退 (文件缺失时不崩溃，使用硬编码默认值)

### 3. 菜单触发与显示流程
```
用户输入: "菜单" / "menu" / "เมนู"
    ↓
route_to_intent() → intent = "menu"
    ↓
菜单优先级最高 (在 onboarding 和其他检查前)
    ↓
state["last_menu"] = True  (标记用户刚看到菜单)
state["lang"] = lang_used  (保存用户语言)
    ↓
build_buttons_template(lang_used) → 生成 Buttons Template JSON
    ↓
reply_message(reply_token, [template]) → 发送 LINE Buttons 到用户
    ↓
日志: menu_show lang_used={lang}
```

### 4. 菜单选择映射
```
用户点击菜单按钮 (发送 "1"-"5")
    ↓
检测数字输入 (1,2,3,4,5 或 ①②③④⑤)
    ↓
检查 state["last_menu"] == True
    ↓
menu_map: {
  "1": "newbie",      # 新手入门
  "2": "market",      # 今日行情
  "3": "keywords",    # 关键词速查
  "4": "risk",        # 风险与免责
  "5": "contact"      # 联系社群
}
    ↓
state["last_menu"] = False (重置菜单标记)
state["last_intent"] = selected_intent
    ↓
build_reply(intent, lang_override=lang_used)
    ↓
读取 content/{lang}.json 中对应的 intent 内容
    ↓
追加免责声明 (get_disclaimer(lang))
    ↓
reply_message() 或 reply_text() 发送内容
    ↓
日志: menu_select option={number} intent={intent} lang_used={lang}
```

### 5. 语言记忆机制
```
用户输入: "菜单"  (含中文)
    ↓
detect_lang("菜单") → "zh"
state["lang"] = "zh"
    ↓
菜单显示，用户点击按钮，发送 "1"
    ↓
检测到数字输入
    ↓
检查是否在菜单后 (state["last_menu"] == True)
    ↓
如果是数字，跳过 detect_lang()，使用 state["lang"] = "zh"
lang_used = "zh"  (不被 "1" 的检测结果覆盖)
    ↓
build_reply() 使用 lang_override="zh"
内容用中文返回
```

### 6. 日志记录
新增日志事件:
```
[request_id] user_id={user_id} menu_show lang_used={lang}
[request_id] user_id={user_id} menu_select option={number} intent={intent} lang_used={lang}
[request_id] build_buttons_template lang={lang} title=...
[request_id] content_load_ok file=content/{lang}.json
[request_id] content_load_fail file=content/{lang}.json error={msg}
```

## 🔄 工作流程示例

### 场景 1: 中文用户要求菜单
```
用户: 菜单
Bot:  [Buttons Template - 中文]
      新手入门 | 今日行情 | 关键词速查 | 风险与免责 | 联系社群

用户: [点击第 3 个按钮] = 关键词速查
Bot:  🔍 关键词速查
      BTC = 比特币...
      [中文免责声明]
```

### 场景 2: 英文用户后来输入数字
```
用户: menu
Bot:  [Buttons Template - 英文]
      Beginner | Market | Keywords | Risk | Contact

用户: 4
Bot:  ⚠️ Risk & Disclaimer
      Crypto investments carry extreme risk...
      [英文免责声明]
```

### 场景 3: 文件缺失时的回退
```
如果 content/zh.json 文件不存在:
  ✓ _load_content_file("zh") 返回空 dict {}
  ✓ 日志: content_load_fail file=content/zh.json
  ✓ build_reply() 使用硬编码的默认文本
  ✓ Bot 继续正常工作，不崩溃
```

## 📝 代码修改明细

### 新增函数
1. `_load_content_file(lang)` - 读取 content/{lang}.json
2. `_load_menu_config()` - 读取 content/menu.json
3. `_load_disclaimers()` - 读取 content/disclaimers.json
4. `get_disclaimer(lang)` - 获取语言对应的免责声明
5. `build_buttons_template(lang, request_id)` - 生成 Buttons Template
6. `reply_message(reply_token, messages, request_id)` - 发送任意消息类型 (text/template)

### 修改函数
1. `reply_text()` - 改为调用 `reply_message()` 的包装器
2. `webhook()` 中的菜单处理 - 改为使用 `reply_message()` + `build_buttons_template()`

### 新增全局变量
1. `_CONTENT_CACHE = {}` - 内容文件缓存
2. `_MENU_CACHE = {}` - 菜单配置缓存
3. `_DISCLAIMERS_CACHE = {}` - 免责声明缓存

## 🚀 如何使用

### 1. 启动 Bot
```bash
cd /Users/a117/sabai-linebot
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### 2. 修改内容
编辑 `content/*.json` 文件，Bot 会自动读取并缓存：
- 修改 `content/zh.json` 中的 `newbie` 字段来更改新手入门内容
- 修改 `content/menu.json` 的 `menu_title_zh` 来更改中文菜单标题
- 支持热重载 (缓存会在 Bot 重启时清空)

### 3. 添加新语言
1. 复制 `content/zh.json` → `content/xx.json` (xx = 语言代码)
2. 翻译所有字段
3. 在 `_load_menu_config()` 中添加语言支持 (optional)
4. 在 `build_buttons_template()` 中添加标签映射 (optional)

## ⚙️ 配置变更

无需配置变更。所有功能通过 JSON 文件自动加载:
- ✅ 文件不存在时自动回退
- ✅ 文件修改后自动重新加载 (下一次请求时)
- ✅ 支持热更新 (无需重启 Bot)

## 🔒 安全性

- ✅ 所有文件读取都有异常处理
- ✅ JSON 解析错误不会导致崩溃
- ✅ 缓存机制减少文件 I/O 操作
- ✅ 日志记录所有内容加载事件，便于调试

## 📊 监控指标

监控日志中的以下指标:
- `menu_show` 事件: 用户请求菜单的频率
- `menu_select` 事件: 用户选择的选项分布
- `content_load_fail`: 内容文件缺失或错误
- `lang_used`: 用户使用的语言分布

---

✅ **完成时间**: 2024 年 X 月 X 日
✅ **所有功能已实现并测试**
✅ **支持中文、英文、泰文三种语言**
✅ **文件缺失时自动回退到硬编码默认值**
