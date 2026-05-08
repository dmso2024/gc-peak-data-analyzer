# GC Data Analyzer — 气相色谱数据分析工具

GC Data Analyzer 是一款基于 Python 的桌面 GUI 程序，用于读取气相色谱（GC）谱图 CSV 文件，进行 Savitzky-Golay 滤波与导数分析，并支持在任意指定时间点计算前后斜率。

---

## 功能特性

- **CSV 数据读取**：自动识别表头，提取时间（min）和信号幅值（mV）两列数据
- **Savitzky-Golay 滤波**：可调窗口长度和多项式阶数，计算平滑信号、一阶导数（mV/min）、二阶导数（mV/min²）
- **三曲线同图显示**：原始信号、一阶导数、二阶导数共享同一 X 轴；每条曲线可独立调整 Y 轴缩放比例，互不影响
- **目标点斜率分析**：支持按时间（min）或数据点序号输入多个目标点，自动计算 ±1s、±3s、±5s 偏移位置的连线斜率
- **结果表格与导出**：斜率结果在表格中展示，支持复制，可导出为 UTF-8 编码的 CSV 文件
- **图像保存**：支持将当前谱图保存为 PNG 图片

---

## 环境要求

- Python 3.10+
- 依赖包：

| 包名 | 用途 |
|------|------|
| numpy | 数值计算 |
| pandas | 数据读取与结果组织 |
| scipy | Savitzky-Golay 滤波 |
| matplotlib | 绘图 |
| PySide6 | GUI 界面 |

---

## 安装步骤

```bash
cd gc_gui_analyzer
pip install -r requirements.txt
```

---

## 快速开始

```bash
python main.py
```

启动后会弹出 GC Data Analyzer 主窗口（1200×900），包含四个功能区。

项目自带测试数据 `test_gc_data.csv`（6000 点，3 个高斯峰，采样间隔 0.1 s），可直接用于功能验证。

---

## 界面说明

主界面从上到下分为四个区域：

### 1. Data Input（数据输入区）
- **Browse...**：选择 CSV 文件
- **路径显示**：只读文本框显示当前文件路径
- **Skip first row (header)**：勾选后强制跳过第一行
- **dt 显示**：自动估算的采样间隔（min 和 s）
- **Data points**：数据点总数

### 2. Processing Parameters（参数设置区）
- **Window Length**：SG 滤波窗口长度（必须为奇数，默认 31）
- **Polyorder**：SG 多项式阶数（必须小于窗口长度，默认 3）
- **Signal Scale / d1 Scale / d2 Scale**：三条曲线各自的 Y 轴缩放系数（默认均为 1.0）
- **Update Plot**：根据当前参数重新计算并刷新图像
- **Save Plot...**：将当前图像保存为 PNG

### 3. Plot（图形显示区）
- 嵌入 Matplotlib 图像，包含完整的缩放/平移工具栏
- 三条曲线：Signal（蓝色）、1st Deriv（橙色）、2nd Deriv（绿色）
- 图例会显示当前的缩放系数

### 4. Slope Analysis（斜率分析区）
- **输入模式**：Time (min) 或 Data Point Index
- **目标点输入**：支持逗号、空格、换行分隔
- **Calculate Slopes**：执行斜率计算
- **结果表格**：17 列，包含中心点信息与 6 个偏移点的斜率及实际匹配时间
- **Export Slopes to CSV...**：导出结果为 CSV 文件

---

## 数据格式

CSV 文件需包含至少两列：

| 列序号 | 含义 | 单位 |
|--------|------|------|
| 第 1 列 | 时间 | min |
| 第 2 列 | 幅值 | mV |

- 可包含或不包含表头，程序会自动识别
- 时间列必须严格递增
- 默认编码为 UTF-8（自动处理 BOM）

---

## 使用指南

### 典型工作流程

1. **加载数据**：点击 **Browse...** 选择 CSV 文件，程序自动加载并绘图
2. **调整参数**：修改 Window Length / Polyorder / 各曲线缩放系数
3. **更新图像**：点击 **Update Plot** 刷新显示
4. **斜率分析**：
   - 选择输入模式（时间或序号）
   - 在文本框中输入目标点，例如 `1.5, 2.8, 3.45`
   - 点击 **Calculate Slopes**
   - 查看结果表格
5. **导出结果**：点击 **Export Slopes to CSV...** 保存斜率数据
6. **保存图像**：点击 **Save Plot...** 将当前谱图保存为 PNG

### 斜率计算说明

对每个目标点，程序使用**原始信号**（非滤波信号）计算其与前后偏移点连线的斜率：

- 偏移位置：-5s、-3s、-1s、+1s、+3s、+5s
- 偏移点匹配：在时间列中查找最接近的实际数据点
- 斜率单位：mV/min
- 超出数据范围的偏移点对应单元格为空

---

## 项目结构

```
gc_gui_analyzer/
├── main.py                # GUI 主程序，界面布局与事件处理
├── data_io.py             # CSV 读取、表头检测、采样间隔估算、数据校验
├── signal_processing.py   # Savitzky-Golay 滤波与导数计算
├── slope_analysis.py      # 目标点解析与斜率计算
├── plotting.py            # Matplotlib 画布嵌入与图像更新/保存
├── requirements.txt       # 依赖列表
├── README.md              # 项目说明（本文件）
└── test_gc_data.csv       # 测试数据
```

### 模块职责

| 模块 | 职责 |
|------|------|
| `main.py` | PySide6 GUI 主窗口，四区布局，信号/槽连接，QThread 后台计算 |
| `data_io.py` | CSV 读取、数值校验、单调性检查、采样间隔估算 |
| `signal_processing.py` | `scipy.signal.savgol_filter` 封装，参数验证与自动调整 |
| `slope_analysis.py` | 目标点解析、最近邻索引匹配、±1/3/5s 偏移斜率计算 |
| `plotting.py` | `FigureCanvasQTAgg` 嵌入，三曲线单 Y 轴独立缩放显示 |

---

## 许可证

MIT License
