# V5 source-file 提示逻辑修复说明

本版本仅修复 V4 的 source-file 提示与 evidence_pack 标记问题，未改动报告模板和主体生成逻辑。

## 修复内容

1. 当用户已传入 `--source-file` 且文件内容不为空时，不再提示“建议提供 --source-file”。
2. 若联网检索结果较少但已读取 source-file，提示：
   `[INFO] 联网检索结果较少，已读取 source-file，将结合资料文件与行业规则生成报告。`
3. 若 source-file 文件为空，直接报错：
   `source-file 文件为空，请粘贴公开资料后重试。`
4. 若 source-file 内容少于 300 字，提示：
   `[WARN] source-file 内容较少，报告可能仍依赖行业规则补足。`
5. `evidence_pack.json` 中增加 source-file 标记字段：
   - `source_file_used`
   - `source_file_path`
   - `source_type: source_file`
   - `source_file_char_count`
   - `source_file_entries`

## 示例命令

```bash
python main.py --company "洛阳栾川钼业集团股份有限公司" --industry "矿业/有色金属" --source-file sources/luoyang_moly.txt
```
