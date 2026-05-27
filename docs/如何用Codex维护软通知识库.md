# 如何用 Codex 维护软通能力知识库

## 目标

把软通能力介绍 PPT/PDF 提炼为结构化 YAML，供 Skill 在生成合作切入点时调用。

## 文件位置

能力知识库文件：

```text
config/isoftstone_capabilities.yaml
```

建议把原始 PPT/PDF 放在：

```text
knowledge_sources/
```

## 给 Codex 的推荐指令

```text
请阅读 knowledge_sources 文件夹中的软通能力介绍 PPT/PDF，提炼为 config/isoftstone_capabilities.yaml。
要求：
1. 不要原文照抄，要结构化提炼。
2. 每条能力包含 name、description、keywords、suitable_industries、typical_scenarios、evidence_cases、source_notes。
3. 优先提炼可用于客户合作切入点判断的能力，例如数据治理、智能制造、工业互联网、AI应用、大模型、系统集成、云服务、信创、人力外包、咨询服务等。
4. evidence_cases 写案例名称，不要写长篇案例全文。
5. 输出 YAML，保持可读、可维护。
6. 如果同一能力在多个 PPT 中重复出现，请合并去重。
7. 不要把公司宣传口号直接当能力，要转成“能力-行业-场景-案例”的结构。
```

## 推荐 YAML 结构

```yaml
capabilities:
  - name: 智能制造与工业互联网
    description: 面向制造企业提供工业互联网平台、数字工厂、数字孪生、APS排程、设备管理、能耗管理等能力。
    keywords:
      - 智能制造
      - 工业互联网
      - APS
      - 数字工厂
    suitable_industries:
      - 汽车
      - 新能源
      - 工业制造
    typical_scenarios:
      - APS高级计划排程
      - 生产过程可视化
      - 质量追溯
    evidence_cases:
      - 比亚迪弗迪电池APS项目
      - 长安汽车渝北数字工厂
    source_notes:
      - 来源：软通卓越案例精选2024
```

## 提炼原则

1. **保留能力，不堆宣传**  
   将“全栈服务能力”“行业领先”等表述转化成可执行能力。

2. **保留案例，不复制全文**  
   案例用于支撑能力匹配，不需要放完整案例介绍。

3. **按行业和场景打标签**  
   后续 Skill 会根据客户行业匹配能力，所以 suitable_industries 和 typical_scenarios 很重要。

4. **合并重复能力**  
   多个 PPT 反复出现“数据治理”，只保留一条能力，但 evidence_cases 可以增加。

5. **不确定就标注 source_notes**  
   例如“来源材料未说明具体客户名称”，不要强行补充。

## 更新后如何检查

运行：

```bash
python main.py --company "比亚迪" --demo
```

如果 PDF 正常生成，说明 YAML 格式没有明显错误。

## 新版报告对知识库的额外要求

新版 PDF 会把合作切入点包装成“项目机会包”，因此能力库中最好包含以下信息，方便模型生成更可落地的建议：

```yaml
capabilities:
  - name: 数据治理与数据要素服务
    description: 面向集团型、制造型、政务和金融客户，提供数据标准、主数据、数据质量、指标体系、数据资产盘点、数据共享和数据服务能力。
    keywords: [数据治理, 数据标准, 主数据, 数据质量, 指标体系, 数据资产, 数据共享]
    suitable_industries: [制造, 汽车, 新能源, 金融, 政务, 能源]
    typical_scenarios: [多系统数据口径统一, 主数据治理, 经营分析平台, 质量追溯, 供应链数据治理]
    evidence_cases: [国家能源生产经营一体化平台, 海螺新能源智慧管控平台, 某咖啡品牌供应链数据治理]
    possible_project_packages:
      - 经营数据治理与指标体系建设项目
      - 供应链数据治理与经营分析项目
      - 质量数据治理与追溯分析项目
    poc_suggestions:
      - 选择一个业务域或一个制造基地做数据标准和驾驶舱 PoC
      - 先形成数据资产清单、指标口径表和可视化原型
    source_notes:
      - 来源：软通卓越案例精选2024
```

让 Codex 更新知识库时，可以追加这段要求：

```text
请在每条能力下尽量补充 possible_project_packages 和 poc_suggestions，用于生成“项目机会包”。
possible_project_packages 要写成客户听得懂的项目名称，例如“制造数据治理与质量追溯能力提升项目”“全球供应链可视化与海外经营分析平台”。
poc_suggestions 要写小切口试点建议，例如“选择一个制造基地做质量数据治理 PoC”“选择一个海外区域做经营分析驾驶舱原型”。
```
