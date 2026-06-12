# AI Screen Reader 使用说明

这是一个用于识别招聘聊天软件截图的小工具。它会从截图中提取这些关键信息：

- 左侧导航栏是否有未读红点
- 候选人列表里的未读红点、未读数量、卡片位置
- 候选人姓名、岗位、最后一条消息、时间
- 聊天区消息方向和最新候选人消息
- 识别质量、置信度、是否需要人工复核

当前版本是“视觉检测 + OCR JSON”的离线方案：

- 不提供 OCR 时：可以识别截图区域和红色未读点。
- 提供 OCR JSON 时：可以进一步识别候选人姓名、消息内容、未读数字。

## 目录结构

```text
AI测试/
├─ ai_screen_reader/
│  ├─ cli.py          # 命令行入口
│  ├─ detector.py     # 核心识别逻辑
│  ├─ fixtures.py     # 合成测试截图生成器
│  └─ ocr.py          # OCR JSON 读取工具
├─ tests/             # 自检测试
├─ samples/           # 演示截图和演示结果
├─ boss.jpg           # 你的真实测试截图，如果已保存
├─ boss_result.json   # 你的真实截图识别结果
└─ README.md
```

## 1. 先跑自检

在 PowerShell 进入项目目录：

```powershell
cd c:\Users\admin\Desktop\AI测试
```

运行内置自检：

```powershell
python -m ai_screen_reader.cli self-check
```

预期会看到：

```json
{
  "ok": true,
  "failures": []
}
```

再运行单元测试：

```powershell
python -m unittest
```

预期结果：

```text
OK
```

## 2. 用演示截图测试完整流程

生成一张模拟的招聘聊天截图和对应 OCR 数据：

```powershell
python -m ai_screen_reader.cli make-fixture --out-dir samples
```

会生成：

```text
samples\demo_screen.png
samples\demo_screen.ocr.json
```

识别演示截图：

```powershell
python -m ai_screen_reader.cli detect samples\demo_screen.png --ocr-json samples\demo_screen.ocr.json --pretty --output samples\demo_result.json
```

查看结果：

```powershell
notepad samples\demo_result.json
```

这个流程会完整识别候选人列表、未读卡片和聊天消息。

## 3. 用你的 boss.jpg 测试

如果你的截图已经保存为：

```text
c:\Users\admin\Desktop\AI测试\boss.jpg
```

先运行基础识别：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --pretty --output boss_result.json
```

命令成功后，终端会提示：

```text
saved result to boss_result.json
```

查看结果：

```powershell
notepad boss_result.json
```

这一步不需要 OCR，可以验证：

- 页面是否被识别为 `recruitment_chat`
- 左侧导航区、候选人列表区、聊天区是否切分出来
- 红色未读点是否被检测出来
- `quality.needs_manual_review` 是否提示需要人工复核

注意：没有 OCR JSON 时，候选人姓名和聊天文字不会被完整识别，所以你会看到：

```json
"candidate_list": {
  "cards": [],
  "unread_cards": []
}
```

这是正常的，不是程序坏了。

## 4. 给真实截图配 OCR JSON

如果要识别真实截图里的姓名和消息内容，需要准备一个 OCR 文件，例如：

```text
boss.ocr.json
```

格式如下：

```json
{
  "tokens": [
    {
      "text": "消息",
      "bbox": [48, 192, 72, 204],
      "confidence": 1.0
    },
    {
      "text": "204",
      "bbox": [90, 190, 112, 204],
      "confidence": 1.0
    },
    {
      "text": "杨莹",
      "bbox": [196, 174, 226, 190],
      "confidence": 1.0
    },
    {
      "text": "女生比较喜欢的那种",
      "bbox": [196, 200, 310, 216],
      "confidence": 1.0
    },
    {
      "text": "喜欢的",
      "bbox": [604, 604, 660, 626],
      "confidence": 1.0
    }
  ]
}
```

然后运行：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --ocr-json boss.ocr.json --pretty --output boss_result.json
```

注意：只有当 `boss.ocr.json` 真的存在时，才能使用 `--ocr-json boss.ocr.json`。如果文件不存在，会看到：

```text
detect failed: [Errno 2] No such file or directory: 'boss.ocr.json'
```

这不是识别程序坏了，而是缺少 OCR 文件。

再打开结果：

```powershell
notepad boss_result.json
```

## 5. 最容易弄错的地方

### `--output` 是写入文件，不是打印到终端

这条命令会把结果保存到 `boss_result.json`：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --pretty --output boss_result.json
```

它不会把完整 JSON 打印在 PowerShell 里。运行成功后会显示：

```text
saved result to boss_result.json
```

然后用下面命令打开文件：

```powershell
notepad boss_result.json
```

如果你想直接在 PowerShell 里看到 JSON，不要加 `--output`：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --pretty
```

### `--ocr-json` 后面的文件必须已经存在

错误示例：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --ocr-json boss.ocr.json --pretty --output boss_result.json
```

如果当前目录没有 `boss.ocr.json`，这条命令一定会失败。

先检查文件是否存在：

```powershell
dir boss.ocr.json
```

如果找不到文件，先不要加 `--ocr-json`：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --pretty --output boss_result.json
```

### 不要把输出文件名单独写到下一行

错误写法：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --ocr-json boss.ocr.json --pretty
boss_result.json
```

`boss_result.json` 单独一行不会被当成输出文件。正确写法必须带 `--output`：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --ocr-json boss.ocr.json --pretty --output boss_result.json
```

## 6. 输出结果怎么看

结果 JSON 里最重要的是这些字段。

### 页面信息

```json
"page_type": "recruitment_chat"
```

表示识别为招聘聊天页面。

### 区域切分

```json
"regions": {
  "nav": [0, 0, 124, 806],
  "candidate_list": [124, 0, 512, 806],
  "chat": [512, 0, 1280, 806]
}
```

这些坐标用于定位：

- `nav`: 左侧导航栏
- `candidate_list`: 候选人列表
- `chat`: 右侧聊天区

### 左侧未读

```json
"nav": {
  "unread_count": null,
  "has_unread": true,
  "unread_badges": []
}
```

含义：

- `has_unread: true` 表示检测到了红色未读点。
- `unread_count: null` 表示没有 OCR，所以不知道具体数字。
- 如果提供 OCR，并识别出数字，会变成 `204` 这类数值。

### 候选人列表

```json
"candidate_list": {
  "cards": [],
  "unread_cards": [],
  "visual_unread_badges": [],
  "visual_unread_candidates": []
}
```

无 OCR 时，`cards` 可能为空，但程序仍会输出两个视觉字段：

- `visual_unread_badges`: 候选人列表区域里检测到的红色未读点坐标。
- `visual_unread_candidates`: 根据红点位置推断出的疑似未读候选人行。

`visual_unread_candidates` 示例：

```json
{
  "visual_id": "visible_unread_01",
  "bbox": [124, 140, 512, 218],
  "has_unread": true,
  "unread_count": null,
  "source": "visual_red_badge",
  "confidence": 0.62
}
```

这里的 `unread_count: null` 表示仅靠视觉发现未读红点，但没有 OCR 读出具体数字。

有 OCR 时，`cards` 会包含：

```json
{
  "name": "杨莹",
  "position_or_job": "自拍馆前台日结300-500+包吃住",
  "last_message_preview": "女生比较喜欢的那种",
  "time": "14:38",
  "has_unread": true,
  "unread_count": 3
}
```

### 聊天消息

```json
"chat": {
  "messages": [],
  "unread_messages": []
}
```

有 OCR 时，`messages` 会包含每条消息：

```json
{
  "side": "incoming",
  "text": "喜欢的",
  "confidence": 1.0
}
```

`incoming` 表示候选人发来的消息，`outgoing` 表示招聘方发出的消息。

### 摘要

```json
"summary": {
  "has_unread": true,
  "nav_unread_count": null,
  "candidate_count": 0,
  "unread_candidate_count": 0,
  "visible_candidate_unread_badge_count": 0,
  "visible_candidate_unread_count": 0
}
```

这是最适合业务程序读取的汇总结果。

如果没有 OCR，重点看：

- `has_unread`
- `visible_candidate_unread_count`
- `candidate_list.visual_unread_candidates`

如果有 OCR，重点看：

- `candidate_count`
- `unread_candidate_count`
- `unread_candidate_previews`
- `chat.unread_messages`

### 质量报告

```json
"quality": {
  "ocr_confidence_avg": 0.0,
  "layout_confidence": 0.9,
  "needs_manual_review": true,
  "warnings": []
}
```

含义：

- `needs_manual_review: true` 表示结果需要人工复核。
- 没有 OCR 时，这个值通常会是 `true`。
- 提供高质量 OCR 后，这个值通常会变成 `false`。

## 7. 常用命令汇总

自检：

```powershell
python -m ai_screen_reader.cli self-check
```

单元测试：

```powershell
python -m unittest
```

生成演示图：

```powershell
python -m ai_screen_reader.cli make-fixture --out-dir samples
```

识别演示图：

```powershell
python -m ai_screen_reader.cli detect samples\demo_screen.png --ocr-json samples\demo_screen.ocr.json --pretty --output samples\demo_result.json
```

识别你的真实截图：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --pretty --output boss_result.json
```

直接在终端查看真实截图结果：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --pretty
```

识别你的真实截图，并带 OCR：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --ocr-json boss.ocr.json --pretty --output boss_result.json
```

校验 JSON 是否合法：

```powershell
python -m json.tool boss_result.json
```

## 8. 常见问题

### 为什么 README 在 PowerShell 里显示乱码？

文件本身是 UTF-8 中文。Windows PowerShell 有时会用旧编码显示中文，所以终端里可能乱码。用 VS Code 或记事本打开通常是正常的。

### 为什么 boss_result.json 里没有候选人姓名？

因为你没有提供 OCR JSON。程序只靠图片像素可以识别红点和区域，但不能稳定读出文字。

### 为什么运行后 PowerShell 没显示 JSON？

因为你使用了 `--output boss_result.json`。结果已经写进文件了，请用：

```powershell
notepad boss_result.json
```

如果想在终端直接显示，去掉 `--output boss_result.json`。

### 为什么提示找不到 boss.ocr.json？

因为这个 OCR 文件还没有生成。先用无 OCR 命令：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --pretty --output boss_result.json
```

等你有了 `boss.ocr.json` 后，再运行带 OCR 的命令。

### 为什么 `unread_count` 是 `null`？

表示检测到了红点，但没有 OCR 读出数字。这个比强行猜数字更安全。

### 怎么接真实 OCR？

可以使用 PaddleOCR、EasyOCR、Tesseract 或云端 OCR。只要把 OCR 输出转换成这种格式即可：

```json
{
  "tokens": [
    {"text": "文字", "bbox": [左, 上, 右, 下], "confidence": 0.98}
  ]
}
```

然后用：

```powershell
python -m ai_screen_reader.cli detect boss.jpg --ocr-json boss.ocr.json --pretty --output boss_result.json
```

## 9. 当前能力边界

当前版本适合做离线验收和原型验证：

- 能稳定检测红色未读徽标。
- 能按固定招聘聊天布局切分区域。
- 能在提供 OCR JSON 后归并候选人卡片和聊天消息。

当前版本还没有内置真实 OCR 引擎：

- 不能直接从真实截图里读出所有文字。
- 需要外部 OCR 生成 `boss.ocr.json`。
- 对不同软件布局需要继续补充规则。
