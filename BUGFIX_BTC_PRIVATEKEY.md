# 问题排查报告 - "btc私钥" 显示"菜单"

## 问题描述

用户反馈：
- 输入 "btc" 和 "pepe" 时，显示英文内容（✅ 正常）
- 输入 "btc私钥" 时，显示的是"菜单"而不是安全警示（❌ 异常）

## 问题原因

### 根本原因
`detect_symbol()` 函数在提取密码符号时，只处理**空格分隔的token**，无法处理"btc私钥"这样的**连续文本**。

### 详细分析

**原有代码逻辑**（asset_intel.py 第190行）：
```python
first_token = text.split()[0] if text else ""  # 只看第一个空格分隔token
```

**处理流程**：
```
输入: "btc私钥"
  ↓
first_token = "btc私钥"（没有空格，整个字符串）
  ↓
symbol = "BTC私钥"（.upper()）
  ↓
检查 symbol.isascii() → False （因为"私钥"不是ASCII）
  ↓
返回 None
  ↓
资产查询失败 → 显示菜单
```

## 解决方案

修改 `detect_symbol()` 使用正则表达式提取**前导ASCII字母数字**，而不是整个token。

### 新的代码逻辑
```python
match = re.match(r"^([A-Za-z0-9]{1,10})", text)
# "btc私钥" → 匹配 "btc"
# "BTC 私钥" → 匹配 "BTC"
# "eth行情" → 匹配 "eth"
```

## 修复前后对比

### ❌ 修复前
| 输入 | 符号提取 | 资产查询 | 输出 |
|------|---------|---------|------|
| btc | ✅ BTC | ✅ T01 | ✅ 正常 |
| pepe | ✅ PEPE | ✅ T06 | ✅ 正常 |
| btc私钥 | ❌ None | ❌ 无结果 | ❌ 显示菜单 |
| btc 私钥 | ✅ BTC | ✅ T07 | ✅ 正常 |

### ✅ 修复后
| 输入 | 符号提取 | 资产查询 | 输出 |
|------|---------|---------|------|
| btc | ✅ BTC | ✅ T01 | ✅ 正常 |
| pepe | ✅ PEPE | ✅ T06 | ✅ 正常 |
| btc私钥 | ✅ BTC | ✅ T07 | ✅ 安全警示 |
| btc 私钥 | ✅ BTC | ✅ T07 | ✅ 安全警示 |
| eth行情 | ✅ ETH | ✅ T01 | ✅ 正常 |

## 修改文件

**文件**: `asset_intel.py`  
**函数**: `detect_symbol()`  
**修改**: 使用 `re.match(r"^([A-Za-z0-9]{1,10})", text)` 替代 `text.split()[0]`

## 测试结果

✅ 所有 7 个单元测试通过：
- TEST 1: Symbol Detection ✅
- TEST 2: Security Blacklist ✅
- TEST 3: BTC Query → T01 ✅
- TEST 4: PEPE Query → T06 ✅
- TEST 5: Security Context → T07 ✅
- TEST 6: Contract Context → T03 ✅
- TEST 7: API Failure Fallback ✅

## 验证命令

```bash
# 查看修复效果
python3 << 'EOF'
from asset_analyzer import analyze as analyze_asset_query

# 测试用例
test_cases = [
    "btc私钥",      # 之前有问题，现在修复
    "btc 私钥",     # 一直正常
    "eth行情",      # 新增测试
]

for text in test_cases:
    result = analyze_asset_query(text)
    if result:
        print(f"✅ '{text}' → {result['templates']}")
    else:
        print(f"❌ '{text}' → No result")
EOF
```

## 相关文档
- [asset_intel.py](asset_intel.py) - 修改的符号检测函数
- [test_asset_query.py](test_asset_query.py) - 验证测试
