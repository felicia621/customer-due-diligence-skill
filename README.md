# 客户尽调与软通合作机会识别 Skill V9

这是一个面向售前顾问、咨询顾问和客户经理的客户尽调与合作机会识别 Skill。输入任意客户公司名称，程序会先联网检索公开信息，形成 `evidence_pack`，再调用模型生成 4-6 页 A4 PDF 报告。

## V4 修复重点

- 默认真实模式必须调用 API，不再自动回退到比亚迪演示数据。
- 真实模式会先联网检索公开资料，形成证据包 `output/<公司>_evidence_pack.json`。
- 模板不再写死任何比亚迪内容，所有页面只渲染统一的 `report_data`。
- 增加演示污染检测：非比亚迪公司报告中出现“比亚迪/弗迪电池/动力电池”等演示词会直接报错。
- 增加空报告检测：“公开信息不足/需进一步调研”出现过多会直接报错。
- 支持 `--source-file` 手动资料输入，适合搜索 API 不稳定或资料较难检索的公司。

## 1. 安装依赖

```bash
cd "你的项目文件夹路径"
pip install -r requirements.txt
```

macOS 如果 WeasyPrint 报 `libpango`，可用 conda 安装：

```bash
conda install -c conda-forge pango cairo gdk-pixbuf libffi -y
```

## 2. 配置模型 API

复制环境变量文件：

```bash
cp .env.example .env
open -a TextEdit .env
```

填入：

```text
RUIDONG_API_KEY=你的真实Key
RUIDONG_BASE_URL=https://iruidong.com/v1
RUIDONG_MODEL=deepseek-v4-flash
SEARCH_PROVIDER=duckduckgo
```

可用模型可通过以下命令查看：

```bash
python - <<'PY'
from dotenv import load_dotenv
import os
from openai import OpenAI
load_dotenv('.env')
client = OpenAI(api_key=os.getenv('RUIDONG_API_KEY'), base_url=os.getenv('RUIDONG_BASE_URL'))
for m in client.models.list().data:
    print(m.id)
PY
```

## 3. 真实模式运行

```bash
python main.py --company "紫金矿业集团股份有限公司" --industry "矿业/有色金属"
```

生成结果在：

```text
output/
```

通常会生成：

- `<公司>_客户尽调与合作机会识别报告.pdf`
- `<公司>_客户尽调与合作机会识别报告.html`
- `<公司>_evidence_pack.json`
- `<公司>_report_data.json`

## 4. 手动资料输入模式

如果联网搜索结果较少，可以把官网、年报、新闻、公告复制到一个文本文件，例如：

```text
sources/zijin.txt
```

然后运行：

```bash
python main.py --company "紫金矿业集团股份有限公司" --industry "矿业/有色金属" --source-file sources/zijin.txt
```

这会让模型优先基于你提供的公开资料生成报告。

## 5. 演示模式

演示模式只用于版式预览，不代表真实分析结果：

```bash
python main.py --company "紫金矿业集团股份有限公司" --industry "矿业/有色金属" --demo
```

## 6. 推荐测试公司

```bash
python main.py --company "华为技术有限公司" --industry "高科技/ICT"
python main.py --company "宁德时代新能源科技股份有限公司" --industry "汽车/新能源制造"
python main.py --company "中国移动通信集团有限公司" --industry "运营商"
python main.py --company "国家能源投资集团有限责任公司" --industry "能源"
python main.py --company "招商银行股份有限公司" --industry "金融"
```

## 7. 为什么比直接问模型更好

直接问模型通常是“一次性生成文本”。本 Skill 是分步工作流：

```text
公司名 -> 联网检索 -> evidence_pack -> 行业规则 -> 软通能力匹配 -> 质量检查 -> A4 PDF
```

它的增值点包括：

1. 基于公开信息检索，不只是模型记忆。
2. 结构化生成 evidence_pack 和 report_data，便于追溯。
3. 内置软通能力知识库和行业匹配规则。
4. 有演示污染检测和空报告检测。
5. 可输出正式 A4 PDF，用于售前拜访准备。


## V6 更新说明

V6 仅调整报告正文展示：删除封面中的“主要证据”和末页中的“主要信息来源”表格，以避免 source-file 原文或检索摘要占用 PDF 篇幅。证据与来源仍会保留在 output 目录下的 evidence_pack.json 中，便于人工复核。

## V9 关键升级：行业路由与报告规划

V9 不再直接从公司名进入报告写作，而是强制经过三层门禁：

1. **Layer A：实体识别与行业分类**  
   输出 `classification.json`，包括 `label`、`confidence`、`evidence` 和 `playbook`。默认严格模式下，行业识别置信度低于 0.75 将中止生成，要求补充 `--industry` 或 `--source-file`。

2. **Layer B：证据构建 evidence_pack**  
   每次运行都会生成独立的 `run_id` 文件夹，保存 `evidence_pack.json`。如果联网检索和 source-file 证据不足，默认不进入完整报告写作，避免“降级后胡写”。

3. **Layer C：报告规划与写作**  
   先生成 `report_plan.json`，再生成 `report_data.json` 和 PDF。每一页都按行业 playbook 写作，避免多个行业报告共用同一页结论。

### 常用行业参数

```bash
--industry "金融"
--industry "矿业/有色金属"
--industry "汽车/新能源制造"
--industry "高科技/ICT"
--industry "政府/城投"
--industry "政务/公共服务"
```

### 示例

```bash
python main.py --company "宁德时代新能源科技股份有限公司" --industry "汽车/新能源制造"
python main.py --company "招商银行股份有限公司" --industry "金融"
python main.py --company "西咸新区发展集团有限公司" --industry "政府/城投"
```

输出文件将同时保存在：

- `output/<run_id>/`：本次运行的完整隔离目录；
- `output/` 根目录：复制一份最新 PDF/HTML，方便直接打开。
