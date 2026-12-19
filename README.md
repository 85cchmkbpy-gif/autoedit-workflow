# 自动剪辑工作流

一个基于 **ffmpeg + Python + GitHub Actions** 的自动视频剪辑流水线。把视频丢进 `input/`，推送到 GitHub，云端自动完成剪辑并把结果作为构建产物（Artifact）提供下载。

## 包含的功能

| 功能 | 命令 | 说明 |
|------|------|------|
| 去静音 / 去停顿切片 | `silence` | 检测静音段，保留有效语音，切成多条短片，可合并 |
| 长视频自动切片 | `split` | 按固定时长或场景变化切条，适合短视频分发 |
| 批量转码压缩 | `transcode` | 尺寸适配与体积压缩，mobile / web / archive 三档预设 |
| 自动加字幕 | `subtitle` | 语音识别生成 SRT，可选烧录进画面（需额外依赖） |

四大功能可通过 `config.yaml` 的 `enabled` 开关自由组合，默认开启前三项。

## 使用方法

### 方式一：GitHub Actions 云端自动剪辑（推荐）

1. 把要剪辑的视频放进 `input/` 目录并提交推送到 `main` 分支 —— 工作流自动触发。
2. 或者在仓库 **Actions** 页面点击 **Run workflow**，选择剪辑模式和输入路径后手动触发。
3. 运行结束后，在本次运行的页面底部下载 **autoedit-output-xxx** 产物压缩包。

### 方式二：本地运行

```bash
# 安装依赖（需本机已安装 ffmpeg）
pip install -r requirements.txt

# 把视频放进 input/，一键执行配置中启用的所有功能
python autoedit.py --source input --output output all

# 只做某一种剪辑
python autoedit.py silence --source input/talk.mp4 --noise -35dB --merge
python autoedit.py split --source input/long.mp4 --mode scene --threshold 0.5
python autoedit.py transcode --source input/ --preset mobile
python autoedit.py subtitle --source input/talk.mp4 --model small --language zh --burn
```

## 配置说明

编辑 `config.yaml` 调整各功能参数，命令行参数优先级更高。关键参数：

- `silence.noise`：静音判定阈值，默认 `-30dB`。口播环境嘈杂时可调低到 `-35dB`。
- `silence.padding`：切片前后保留的余量，默认 `0.2` 秒，防止切掉字词。
- `split.mode`：`duration`（按时长）或 `scene`（按场景变化自动识别切点）。
- `transcode.preset`：`mobile`(720p) / `web`(1080p) / `archive`(高质量)。
- `subtitle.model`：`tiny` 到 `large-v3`，越大越准但越慢；首次运行会下载模型。

## 目录结构

```
.
├── autoedit.py              # CLI 入口
├── autoedit/                # 剪辑引擎
│   ├── silence.py           # 去静音切片
│   ├── split.py             # 长视频切片
│   ├── transcode.py         # 转码压缩
│   ├── subtitle.py          # 字幕（可选）
│   └── utils.py             # 工具函数
├── config.yaml              # 全局配置
├── .github/workflows/
│   └── autoedit.yml         # GitHub Actions 工作流
├── input/                   # 放入待剪辑视频
└── output/                  # 输出目录（产物）
```

## 注意事项

- 字幕功能依赖 `faster-whisper`，手动运行需先 `pip install faster-whisper`；Actions 中选中 `subtitle` 模式会自动安装。
- 免费 GitHub Actions 有运行时长和流量限制，超长视频请合理设置 `timeout-minutes`。
- `.gitignore` 默认忽略 `input/` 和 `output/` 下的文件。若希望推送视频即自动触发剪辑，请删除 `.gitignore` 中对应两行。
