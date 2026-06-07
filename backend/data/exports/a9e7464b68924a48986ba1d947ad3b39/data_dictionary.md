# Research Web Agent 数据说明

## 统计信息

- 抽取目标：`按人头爬取，每个人按照网站分类的表爬取7张表`
- 实体类型：`person`
- 实体数量：`7`
- 表格数量：`44`
- 主明细行数：`3679`

## 本次生成的文件

- `entities.csv`：Entities
- `roles_outside_government.csv`：Roles Outside Government
- `employment_assets.csv`：Employment Assets
- `employment_agreements.csv`：Employment Agreements
- `compensation.csv`：Compensation
- `spouse_s_assets.csv`：Spouse's Assets
- `other_assets_and_income.csv`：Other Assets and Income
- `liabilities.csv`：Liabilities
- `dsid_7.csv`：dsid-7
- `data_dictionary.md`：本说明文件。

## 通用字段解释

- `entity_rank`：本次结果中的实体顺序。
- `entity_name`：实体名称。
- `profile_url`：实体来源页面。
- `row_number`：当前行在该 CSV 对应表格内的行号；空表为 `0`。
- `source_url`：该行数据来源页面。

## 动态字段解释

除通用字段外，每个表格类 CSV 会根据网页表头自动生成字段。例如网页表头是 `Asset`、`Value`，对应 CSV 字段会是 `asset`、`value`。字段数量和名称由本次输入任务与实际抽取到的表格决定，并非固定模板。
