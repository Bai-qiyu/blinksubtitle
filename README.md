# blinkSubtitleCapture

> 自动截图微软实时字幕，配合Umi-OCR + Ollama实现双语字幕

## 解决的问题
会议/直播时需要翻译字幕，但不想频繁按快捷键打断思路

## 工作流
1. 框选字幕区域，设置截图间隔
2. 后台自动截图，保存到文件夹
3. 会后用Umi-OCR批量识别 → 得到文稿
4. 用Ollama翻译 → 得到双语字幕

## 与其他工具的关系
- **Umi-OCR**：批量识别截图中的文字
- **Ollama**：本地大模型翻译
- 本工具是流程的**第一环**

## 功能特性
- ✅ **图形界面**：基于Gooey的直观GUI界面
- ✅ **鼠标框选截图区域**：可视化区域选择
- ✅ **定时自动截图**：可设置截图间隔
- ✅ **保存带时间戳的PNG**：便于后续处理
- ✅ **配置文件持久化**：自动保存用户设置
- ✅ **多种截图方式**：支持mss/PIL两种截图引擎
- ✅ **开箱即用的exe程序**：无需安装Python环境

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用方法

### 方法一：直接运行exe程序（推荐）
1. 下载并解压 `Blink字幕.exe`
2. 双击运行程序，打开图形界面
3. 在界面中选择操作：
   - **截图类型**：单次截图或定时截图
   - **区域处理**：重新选择区域或使用已保存区域
   - **截图间隔**：设置定时截图间隔（推荐1-3秒）
   - **输出目录**：选择截图保存位置
4. 点击"开始"按钮开始截图

### 方法二：从源码运行
```bash
# 安装依赖
pip install -r requirements.txt

# 运行程序（自动打开图形界面）
python main.py

# 或使用命令行参数
python main.py --action single --interval 5 --output_dir screenshots
```

### 图形界面说明
程序使用Gooey库提供直观的图形界面：
- **截图设置**：选择截图类型和参数
- **区域选择**：管理截图区域设置
- **中文界面**：所有选项均为中文显示

## 配置说明

程序会自动保存配置到 `config.json`：
- `region`: 截图区域设置
- `output_dir`: 截图保存目录（默认：`./subtitles/`）
- `interval`: 截图间隔（秒）

## 字幕截图最佳实践

1. **选择区域**：精确框选微软实时字幕区域
2. **设置间隔**：根据字幕更新频率设置（1-3秒）
3. **保存路径**：建议使用专用文件夹便于后续处理
4. **批量处理**：会后使用Umi-OCR批量识别所有截图

## 后续计划
- [ ] 可选：直接调用OCR
- [ ] 可选：直接调用Ollama翻译
- [ ] 字幕时间轴同步
- [ ] 实时预览功能

## 技术栈
- **Python 3.7+** - 编程语言
- **Gooey** - 图形界面库
- **PyInstaller** - 程序打包
- **Pillow** - 图像处理
- **pynput** - 鼠标键盘监听
- **mss** - 高效截图
- **wxPython** - GUI框架支持

## 打包说明

项目已包含打包配置文件，如需重新打包：

```bash
# 使用现有spec文件打包（推荐）
pyinstaller "Blink字幕.spec"

# 或使用命令行打包
pyinstaller --onefile --name "Blink字幕" --console --add-data "config.json;." --hidden-import gooey --hidden-import wx main.py
```

打包后的exe文件将生成在 `dist` 目录中。