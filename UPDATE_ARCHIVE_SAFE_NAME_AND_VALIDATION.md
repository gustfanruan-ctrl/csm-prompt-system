# Archive Safe-Name 与回归校验更新说明

- 日期：2026-04-12
- 范围：Batch 6 / Batch 7 / Batch 8 后的严格全库回归修复
- 状态：已完成本地代码与文档调整；未执行远端 push

## 本轮新增修复

1. **读取 / 列举逻辑统一到 archive_writer safe-name 规则**
   - v2 主协议、system prompt、/存档、/存档列表、圆桌、训练、健康度趋势引用、SKILL 头部说明均已改为 `files/clients/{safe_name(客户名称)}.json` 语义。
   - safe-name 规则与 `v2/tools/archive_writer/main.py::_safe_name` 保持一致：去首尾空格、非法文件名字符替换为 `_`、连续空白折叠为 `_`、最长 80 字符、空结果回退为 `未命名客户`。
   - `/存档列表` 明确过滤 `_template.json` 与其他以下划线开头的系统文件。

2. **archive_writer 补齐数值型评分范围校验**
   - 新增对以下字段的硬校验：
     - `scores.health_total`：0-100
     - `scores.health_dimensions.product_depth`：0-25
     - `scores.health_dimensions.relationship`：0-20
     - `scores.health_dimensions.value_realization`：0-20
     - `scores.health_dimensions.growth_potential`：0-15
     - `scores.health_dimensions.risk_signal`：0-10
     - `scores.health_dimensions.external_health`：0-10
     - `scores.upsell_maturity_score`：0-10
     - `scores.upsell_dimensions.*`：0-2
   - 越界或类型错误时，统一返回 `validation_failed`。

3. **archive_writer 工具文档同步**
   - `tool.json` 已补充 safe-name 路径解析、1.1 升级、结构/枚举/数值校验描述。
   - `tool-strategy.md` 已声明 archive_writer 负责 safe-name 路径解析。

## 与根目录旧文件的对比结果

本次按要求**不修改**根目录旧稿，但完成了对比记录。结论如下：

| 根目录旧文件 | v2 对应文件 / 协议 | 旧稿状态 | 当前 v2 状态 |
|---|---|---|---|
| `main.txt` | `v2/system-prompt.md` + `v2/protocols/execution-protocol.md` | 仍使用 `files/clients/{客户名称}.json`、`glob("files/clients/*.json")`、`archive_version=1.0` 语义 | 已统一为 safe-name 读取/列举规则，客户存档版本为 1.1 |
| `SKILL3.txt` | `v2/skills/SKILL-03.md` | 仍描述手工 `read/_template/write` 创建档案 | 已改为通过 `archive_writer` 初始化并自动升级 1.1 |
| `SKILL4.txt` | `v2/skills/SKILL-04.md` | 仍描述手工读写客户 JSON | 已改为结构化 patch + `archive_writer` |
| `SKILL5.txt` | `v2/skills/SKILL-05.md` | 仍描述手工读写客户 JSON | 已改为结构化 patch + `archive_writer` |
| `SKILL7.txt` | `v2/skills/SKILL-07.md` | 仍描述手工读写与历史数组回写 | 已改为 `archive_writer`，并补齐 safe-name 读取说明 |
| `SKILL8.txt` | `v2/skills/SKILL-08.md` | 仍包含旧版 read/write 档案流程 | 已改为 `archive_writer`，且人工核验旧档时也要求 safe-name 规则 |
| `SKILL9.txt` | `v2/skills/SKILL-09.md` | 仍描述 read + write 回写 | 已改为 `archive_writer` 统一更新 |
| `SKILL-圆桌.txt` | `v2/skills/SKILL-ROUNDTABLE.md` | 仍直接读取 `files/clients/{客户名称}.json` | 已改为先 safe-name 归一化再读取 |
| `SKILL-END.txt` | `v2/protocols/execution-protocol.md` | 仍保留旧式读档语义 | v2 已将收尾协议收敛到统一协议文件 |

> 说明：根目录旧文件当前保留为历史草稿/旧版参考，不参与本轮修复落地；后续如需彻底收敛，可单独发起“旧稿归档 / 删除 / 跳转”专项。

## 本次落地文件

- `v2/protocols/execution-protocol.md`
- `v2/protocols/tool-strategy.md`
- `v2/system-prompt.md`
- `v2/skills/SKILL-01.md`
- `v2/skills/SKILL-02.md`
- `v2/skills/SKILL-03.md`
- `v2/skills/SKILL-04.md`
- `v2/skills/SKILL-05.md`
- `v2/skills/SKILL-06.md`
- `v2/skills/SKILL-07.md`
- `v2/skills/SKILL-08.md`
- `v2/skills/SKILL-09.md`
- `v2/skills/SKILL-10.md`
- `v2/skills/SKILL-11.md`
- `v2/skills/SKILL-ROUNDTABLE.md`
- `v2/skills/SKILL-TRAINING.md`
- `v2/tools/archive_writer/main.py`
- `v2/tools/archive_writer/tool.json`
- `files/clients/_template.json`
- `UPDATE_ARCHIVE_SAFE_NAME_AND_VALIDATION.md`

## 验收清单

- [x] v2 主协议已定义 safe-name 规则，并用于读取协议
- [x] `/存档` 说明改为 safe-name 解析后读取
- [x] `/存档列表` 说明过滤 `_template.json` 与系统文件
- [x] v2 各 SKILL 头部路径说明已统一
- [x] 圆桌 / 训练 / 健康度趋势 / SKILL-08 人工核验路径说明已统一
- [x] archive_writer 补齐数值范围校验
- [x] tool.json / tool-strategy 文档同步
- [x] 根目录旧稿已完成对比记录（未改动）

## 建议的后续动作

1. 若确认本轮结果无误，可继续做一次“根目录旧稿归档”专项，避免后续再次被误引用。
2. 若需要对 `/存档`、`/存档列表` 做真实运行时落地，还应同步到实际命令执行器实现层（如果该层不止由 prompt 文档驱动）。
