# Homework 自动化实践学习计划

本计划由用户与 AI 讨论，并由 AI 辅助整理。最近核对日期：2026 年 12 月 3 日。它持续记录整体方向、实际进度和当前任务，每完成一步同步更新，再根据结果决定后续安排。

## 计划的使用与更新

- 每次确定或执行“下一步”前，先核对“当前进度”、所属阶段和文末“当前下一步”，再按需读取相关代码与测试。恢复上下文时也从这里核对。
- 完成一个小任务后，在同一轮更新完成状态、验证依据、剩余问题和下一步。实现存在但未验证、仅有临时检查、已经有持久化测试，应分别说明。
- 文档用于表达目标与决定，实际代码和测试用于核验实现。发现不一致时先查明原因，再修正文档或实现；不能仅靠测试通过判断方向正确。
- 用户的新要求和仓库安全规则继续适用。重要范围或架构调整先说明取舍；候选方案不能直接记成已经确定的决定。
- 概念问答不必逐次记日志。主线进度改变或形成重要决定时才更新，保持一份计划即可。

## 项目目标与协作方式

本项目同时服务于两个目标。一方面，让计算机承担重复、规则明确的作业管理操作。另一方面，通过实际开发学习 Python、测试、调试和工程判断。

- 本地确定性程序负责获取数据、识别变化、归档文件、维护映射、检查状态，以及执行已经授权的操作。
- Codex 负责题目转录、公式与图形处理、必要的翻译、知识问答、只读检查，以及辅助设计和审查代码。
- 用户负责作业内容的编写与校对、课程和作业对应关系的确认，以及远程 Git、文件覆盖和正式提交等操作的授权。
- 简单功能优先由用户设计和实现。AI 先审查、解释和提示，修改方案保持在用户能够理解的范围内。
- 用户说“下一步”默认是布置一个可由用户尝试的小任务，不等于授权 AI 代写业务实现。只有用户明确交给 AI，或双方已明确该部分由 AI 主导时，才直接实现；稍复杂的任务先说明分工。代码审查以反馈为先，不直接接管用户代码。
- 用户于 2026-12-02 再次明确：不得擅自完成应由用户实践的部分。不能仅凭“简单、重复”就自行认定 Python 业务实现已交给 AI；未明确归属时按用户先尝试处理。一次代写委托只适用于指定任务，已明确由 AI 主导的 Node 适配和常规测试继续按既定分工执行。
- 用户现已将常规自动化测试委托给 AI 编写和运行，以减少学习负担；AI 简要说明覆盖的预期行为和验证局限。该分工不扩展为代写业务实现，用户想亲自练习测试时再调整。
- 2026-12-02 用户明确委托 AI 讲解并实现便捷的长期登录。本次授权覆盖钥匙串凭据存储、SDK 自动重登与相应 CLI/测试/文档；不扩展为接管后续作业业务学习任务，也不授权 Agent 收集真实凭据、读取真实钥匙串项目或代做账号登录。
- 每个小阶段重点学习一两个概念，使用与风险相称的测试验收。明确交给工具的重复操作直接执行；不以此扩大代写授权。

## 当前进度

| 阶段 | 状态 | 已有结果或下一步 |
|---|---|---|
| 0. 学习当前已有代码 | 当前阅读目标已完成 | 已理解入口、公共模块和部分 Action，其余 Action 按需要补读 |
| 1. 本地调用 | 已完成 | VS Code 的 Homework Status Task 与终端输出一致 |
| 2. 离线识别与映射 | 已完成（离线范围） | 2.7 跨 Action 场景已通过；完整 96 项测试通过 |
| 3. 网络学堂只读读取 | 进行中 | 3.5.3 响应结构与总数检查已通过离线及本次真实验证；下一步确定首次快照保存的 CLI 契约 |
| 4. 附件归档 | 待开展 | 先用本地假文件验证，再接入实际下载 |
| 5. 初始化与转录整合 | 待开展 | 对接现有 Manager 和 Problem Importer |
| 6. 辅助提交 | 待开展 | 准备 PDF、人工提交和核验服务端状态 |

已有新增实现与配置如下。

- [VS Code Task](/Users/chenghaoyi/Homework/.vscode/tasks.json)
- [Homework Manager 使用手册](tools/homework/README.md)：面向使用者的业务流程、JSON 约定、CLI 参数与示例；由 AI 辅助编写。
- [数据处理与类型约定](tools/homework/scripts/assignment_data.py)：比较、课程映射、绑定索引和新增绑定。
- [JSON 存储](tools/homework/scripts/assignment_storage.py)：读取快照、课程映射、绑定；新增 save_assignments 默认拒绝覆盖，显式 overwrite=True 才替换；绑定仍按原逻辑保存及备份到固定 `.bak` 文件。
- [比较 Action](tools/homework/scripts/actions/compare_assignments.py)：`CompareAssignments --previous ... --current ... [--course-mapping ...] [--bindings ...]`，只读显示新增、更新、默认课程和具体绑定；默认课程差异仅提示。
- [绑定 Action](tools/homework/scripts/actions/bind_assignment.py)：默认预览，`--apply` 时先备份再保存；相同绑定不写入，失败不报告成功。
- [平台数据适配](tools/homework/scripts/learn_data.py)及[对应测试](tools/homework/tests/test_learn_data.py)：作业记录转换复用重复身份检查；新增 validate_course_list 校验课程输出，5 项原有转换测试与 8 项新增校验测试通过。
- [Node 进程通信](tools/homework/scripts/learn_bridge.py)：作业桥接已接会话路径并通过 SDK 假响应跨进程链路，两处 expanduser 修正已验证；课程桥接 read_node_courses 已验收。均捕获 UTF-8 输出与诊断，30 秒进程上限，解析后复用数据校验。[课程桥接测试](tools/homework/tests/test_learn_course_bridge.py)11 项与[作业桥接测试](tools/homework/tests/test_learn_bridge.py)14 项均通过。
- [Node 客户端目录](tools/homework/node/)：`package.json` 固定客户端 9.1.4，锁文件保留实际依赖版本；本地加载检查已通过，`node_modules` 被局部忽略。
- [会话接口测试](tools/homework/node/session.test.mjs)：假 Cookie、假令牌与模拟 fetch 验证恢复、失效及令牌缺失；不访问真实账号。
- [Node 会话转换与加载](tools/homework/node/session.mjs)及[对应测试](tools/homework/node/session-client.test.mjs)：AI 按既定 Node 分工实现 createLearnClient 和异步 loadLearnClient；12 项转换与假文件测试通过，不访问网络或读取真实会话。
- [Node 课程读取](tools/homework/node/read-courses.mjs)及[对应测试](tools/homework/node/read-courses.test.mjs)：两次学生课程查询输出英文课程协议；8 项模拟 SDK 和隔离进程测试通过，未访问真实平台。
- [Node 作业读取](tools/homework/node/read-homeworks.mjs)及[对应测试](tools/homework/node/read-homeworks.test.mjs)：读取三类普通作业并输出 baseId/title/deadline；真实作业核对已通过。前置结构/计数检查在取消不必要的起始位置约束后，本次真实重读成功；作业读取测试共 19 项。
- [ReadCourses Action](tools/homework/scripts/actions/read_courses.py)：用户实现路径检查与课程展示，AI 保持源码不变并补充 7 项 Action、5 项 CLI 测试，已注册统一入口并同步手册与 Skill。
- [ReadHomeworks Action](tools/homework/scripts/actions/read_homeworks.py)：用户实现并注册入口，AI 按明确委托修正两处参数条件；[8 项 Action 测试](tools/homework/tests/test_read_homeworks.py)和 5 项 CLI 测试已通过，手册和 Skill 已同步。
- [会话导入模块](tools/homework/scripts/actions/import_session.py)及[对应测试](tools/homework/tests/test_import_session.py)：用户已实现并注册 ImportSession，AI 按用户标注补齐创建/替换预览；15 项输入与 Action 测试及 5 项新增 CLI 测试通过，手册和 Skill 已同步。
- [会话路径检查与保存](tools/homework/scripts/session_storage.py)及[对应测试](tools/homework/tests/test_session_storage.py)：22 项存储测试通过，已由 ImportSession CLI 调用；仅用假数据验收，未用于真实会话。
- [钥匙串存取](tools/homework/scripts/login_keychain.py)、[保存登录编排](tools/homework/scripts/saved_login.py)和 [Node 自动重登读取](tools/homework/node/saved-reader.mjs)：本次按用户委托由 AI 实现；Login/ForgetLogin 默认预览，读取不传 --session-file 时使用钥匙串，旧会话文件模式保留。[Python 测试](tools/homework/tests/test_saved_login.py)19 项与 [Node 测试](tools/homework/node/saved-reader.test.mjs)8 项通过，另补 3 项 CLI 测试；未使用真实凭据或钥匙串项目。
- [数据处理测试](tools/homework/tests/test_assignment_data.py)、[存储测试](tools/homework/tests/test_assignment_storage.py)、[CLI 与管理行为测试](tools/homework/tests/test_homework.py)。

最近验证：2026-12-03，最近完整 Python 248 项、Node 64 项及客户端加载检查通过，无跳过，退出码均为 `0`；取消 iDisplayStart 响应约束后，用户本机重读成功并反馈返回全部作业，3.5.3 本次真实兼容验证通过。本轮仅据反馈更新文档，没有修改代码或重复运行测试；AI 未访问真实账号/钥匙串。快照保存最近 58 项存储测试包含在 Python 完整回归中，自动快照保存仍未接入。

```sh
python3 -B -m unittest discover -s tools/homework/tests -v
```

已有覆盖包括比较及重复身份、课程映射与输入保持、绑定唯一性与重复添加、文件读取异常、安全保存及失败时保留原记录，以及 CLI 的预览、写入、差异提示、错误处理和跨 Action 的离线流程。2026-12-02 用户确认真实课程列表输出正确；该结果只验证本次课程读取，不代表真实作业列表、附件或提交接口已经验证。

## 整体架构

以独立程序的 Python CLI 为共同入口，终端、VS Code Task、AI Skill 和未来的轻量插件调用同一套规则与操作。

**程序与 Skill 的边界（用户于 2026-11-23 确定，AI 辅助迁移）**

- `tools/homework/` 保存程序的 `scripts/`、`tests/`、`node/` 和 README。业务规则、输入校验与文件及 Git 操作均由程序执行；运行程序不需要加载 Skill。
- `.agents/skills/homework-manager/SKILL.md` 只指导 AI 选择公开 Action、核对授权与处理失败，通过 CLI 调用程序。参数和业务流程手册统一放在程序 README，Skill 链接引用。
- 本轮保留现有模块和导入组织，只迁移位置与相关路径；入口为 `python3 tools/homework/scripts/homework.py <Action> [options]`。默认仓库仍从程序位置解析，`--repo-path` 保持原有用途；旧入口已移除，仓库内引用与 VS Code Task 已更新。
- 程序继续维护在当前仓库。以后是否打包安装或迁往独立仓库，按实际需要决定；当前无需增加发布与安装流程。

```mermaid
flowchart TD
    Terminal[终端] --> CLI[Python CLI]
    Task[VS Code Task] --> CLI
    Skill[Codex 与 Homework Manager Skill] --> CLI
    Extension[未来的 VS Code 插件] --> CLI
    CLI --> Actions[Action 安排步骤]
    Actions --> Rules[作业比较与映射]
    Actions --> Platform[网络学堂适配模块]
    Actions --> Storage[本地状态与原件归档]
    Actions --> Manager[现有 Git 与编译功能]
    Platform --> Learn[网络学堂]
    Storage --> Sources[原始附件]
    Sources --> Importer[Codex 与 Problem Importer]
    Importer --> Review[人工校对与编写]
    Review --> Manager
```

| 部分 | 职责与接口方向 |
|---|---|
| CLI 与 Action | 解析参数、安排步骤、展示结果，执行前核对目标和授权 |
| 作业数据处理 | 接收普通 Python 数据，返回比较结果和映射判断，便于独立测试 |
| 网络学堂适配 | 封装选定客户端，将平台字段、分页和会话行为转换为内部约定 |
| 本地存储 | 保存完整快照、平台与本地作业的绑定、原件及归档记录 |
| 现有 Manager | 复用课程和作业初始化、Git 检查、同步、合并及编译功能 |
| Codex 转录 | 根据明确的原件、目标文件和题目范围执行现有 Importer 流程 |

新增模块围绕已经出现的职责逐步组织。优先使用普通函数、字典、列表、JSON 和现有工具。

## 阶段 0 · 学习当前已有代码

用 AI 辅助理解此前由 AI 编写的实现，沿着一次命令追踪参数、函数调用、结果和失败路径。已阅读的主线包括 `homework.py`、`common.py`、`Status`、`NewHomework`、`Compile` 和 `Sync`。其余 Action 在实际需要时补读。

学习方式以自己预测、源码核对和小范围验证为主。能解释操作在哪里发生、错误如何传回入口，以及失败后留下什么状态，即可继续开发。

## 阶段 1 · 本地调用

**实际问题**　日常状态查询需要一个便捷入口，使已经确定的命令可以直接运行。

**技术方案**　配置 VS Code 的 `process` Task，指定 Python 程序、参数数组和仓库工作目录，调用现有 `Status`。

**用户实践**　亲自编写 Task，对照终端运行结果核对配置。此步骤已经完成。

**重点知识**　可执行程序与参数的关系、工作目录及退出码。

**验收与风险**　Task 和终端指向同一仓库，显示一致的分支和工作区状态，正常结束并可重复调用。新增 Task 时继续明确工作目录和具体命令。

## 阶段 2 · 离线识别、JSON 快照与本地映射

**实际问题**　程序需要识别同一份平台作业的新增和更新，并记住它对应哪份本地作业。

**技术方案**

- 用 `(course_id, assignment_id)` 识别平台作业，初期记录包含 `title` 和 `due_at`，时间先使用统一格式的字符串。
- `compare_assignments(previous, current)` 返回 `(new, updated)`，两个列表保存当前快照的完整记录，并保持当前顺序。
- 相同身份的标题或截止时间变化时归入更新。任意一份输入中出现重复身份时抛出 `ValueError`。
- 将列表输入接到 JSON 文件读取，先用手写的旧、新快照练习，再加入课程和作业绑定。
- 课程映射提供未绑定作业的默认课程建议；具体作业绑定保存经人工确认的完整本地位置。已有作业绑定优先，标题、截止时间或默认课程变化不自动改写它，详见下文“绑定语义与处理顺序”。
- 本地状态初期采用 JSON，放在仓库外的可配置数据目录，便于跨作业分支使用和备份。

**用户实践**　用户已实现比较、映射、绑定、JSON 读写和 Action 保存的主要逻辑。AI 负责审查、备份函数、测试与 CLI 接通；按用户本轮请求，用一个可重复运行的集成测试完成 2.7，复用已有夹具，没有新增生产函数或测试框架。

**重点知识**　已经练习 JSON、异常、临时文件、稳定身份查询、预览与执行的边界，以及重复执行与数据保存。2.7 重点是从业务预期设计集成测试：通过真实 CLI 的输出和保存结果核对模块配合。类型标注整理已暂时收尾。

### 阶段 2 的小任务与边界

| 小任务 | 状态 | 结果与验收 |
|---|---|---|
| 2.1 离线比较与课程映射 | 已完成 | 普通字典与列表输入；区分新增、更新、已映射和未映射；不修改输入 |
| 2.2 读取 JSON | 已完成，读取回归已修复 | 身份校验已移到字段与类型检查之后，当前 37 项存储测试通过 |
| 2.3 绑定处理与保存函数 | 已完成 | 双向唯一性、重复添加不重复记录、冲突拒绝；保存前校验，失败保留原记录 |
| 2.4 比较与课程映射 CLI | 已完成 | 新旧快照与可选课程映射接入；显示身份、标题、截止时间和本地课程；顺序与原件保持 |
| 2.5 只读绑定查询 CLI | 已完成 | 绑定展示、顺序、输入保持、默认课程差异提示、错误处理与只读约束通过持久化测试，已更新 Skill 文档 |
| 2.6 人工确认绑定并落盘 | 已完成 | CLI 已开放 `--apply`；预览、保存、重复执行、重新读取及失败处理通过隔离测试，Skill 已同步 |
| 2.7 离线流程验收 | 已完成 | 一个集成测试串联比较、绑定预览、保存和查询，验证其他绑定保留、快照缺项不删除、重复执行不改备份；完整测试通过 |

`BindAssignment` 的入口与预览/执行方式已确定。当前所有数据文件通过路径参数指定；实际状态按原设计保存在仓库外，默认目录及配置方式尚未实现，不因此增加通用工作流框架。

### 已确定的接口选择

- 平台身份使用 `(course_id, assignment_id)`；本地位置使用 `(local_course, local_number)`，标题和截止时间不参与身份判断。
- 数据结构的字段约定集中在 `assignment_data.py`，存储校验放在 `assignment_storage.py`，Action 安排步骤与展示结果。
- `TypedDict` 说明已有字典记录，保留普通字典及运行时校验。新增公共接口优先标注；只读输入可用 `Sequence`、`Mapping`，返回类型说明实际容器。旧模块暂不批量补标注，不引入复杂泛型或新的检查框架。
- CLI 不传可选参数时保持已有输出；错误写入 `stderr`，非零退出。只读查询不自动创建、保存或修复绑定。
- `save_bindings` 是底层保存函数，调用方必须先取得相应写入授权；临时文件替换不能替代备份，也不代表支持并发写入或保证断电恢复。现阶段按单进程、串行的模拟流程验收。

### 绑定语义与处理顺序

本节于 2026-11-20 根据用户要求、由 AI 辅助明确，作为后续实现和验收依据。它替代此前“默认课程与绑定课程不同就终止只读查询”的规则；查询与差异提示已在 2.5 接通，确认与保存已在 2.6 验收。

| 数据 | 含义 | 权限与用途 |
|---|---|---|
| `course_mapping[course_id] = local_course` | 为尚未绑定的作业提供默认课程建议 | 不确定具体编号，不自动创建作业，也不修改已有绑定 |
| `bindings` 中的 `(course_id, assignment_id) → (local_course, local_number)` | 这项作业经人工确认的完整本地位置 | 已绑定作业的目标依据；保留自身的 `local_course`，不从当前默认值重新推导 |
| `MappedAssignment` | 根据默认映射补充了候选课程的临时记录 | 尚不表示人工确认，也不表示已经创建本地作业 |
| `binding_index` | 根据绑定列表生成的内存查询字典 | 用于查询与唯一性检查，不是第三份持久化关系 |

**查询与目标准备**

1. 加载绑定记录后，先按 `(course_id, assignment_id)` 查询已有绑定。有绑定就使用其完整目标，不用默认课程替换它。
2. 确认未绑定后，才用课程映射建议课程。没有课程映射则等待用户选择；有默认课程仍然不能推导本地作业编号。
3. 未提供 `--bindings` 只表示本次没有查询绑定，不能据此断言作业尚未绑定。后续写入前必须读取实际要更新的绑定文件。
4. 标题、截止时间或默认课程变化，以及一次快照缺项，都不自动更新或删除已有绑定。不按标题相似度重新绑定。

**默认课程与已有绑定不同**

- 这表示默认建议与已确认位置有差异，不等同于绑定记录无效。只读查询继续展示，目标以具体作业绑定为准。
- 在同时提供两份数据且本次显示记录确有差异时，向 `stderr` 输出 `WARNING:` 提示，包含平台两个 ID、默认课程和已绑定课程；正常结果写入 `stdout`，仅此差异不改变成功退出码 `0`。
- 默认映射缺少课程键、未提供其中一个来源，或差异只涉及未显示的作业时，不产生这项提示。不得自动修改任意来源。
- 保留现有 `Local course` 标签，明确它展示课程映射中的默认建议；`Local assignment` 展示具体绑定目标。两行可不同，差异用上述提示解释。

例如默认课程为 `Analysis-1`，已有绑定为 `Algebra-1/7` 时，继续显示这两个值并提示差异；查询和后续针对既有作业的操作使用 `Algebra-1/7`。显示绑定不代表已经验证本地目录或 PDF 存在，执行实际操作前仍由对应管理流程检查。

**确认与保存**

1. 写入 Action 加载实际绑定存储，先查已有关系。相同关系重复确认时保持原样；试图给已有平台身份换目标，或占用已被其他作业绑定的本地目标时，拒绝自动修改。
2. 对未绑定作业，用默认课程准备建议，允许用户明确选择其他课程。展示最终的平台身份、课程、编号及数据文件，取得确认后再执行。默认值不是写入授权。
3. 阶段 2.6 只处理人工确认的现有本地作业对应关系，并检查目标。实际新建目录和分支留到阶段 5，复用 `NewHomework`，核验创建结果与确认目标一致后再登记绑定。
4. 确认后调用 `add_assignment_binding` 生成新列表，再调用 `save_bindings` 保存整份列表，保留其他记录。不能用当前快照重建并覆盖绑定列表，也不能把新默认值套到旧绑定上后强行保存。
5. 真正的数据错误仍报错：无效 JSON、错误字段、重复平台身份或重复本地目标等。原文件不自动修复。首次使用由用户显式准备 `[]` 绑定文件，缺失文件不能默认为已有空记录。
6. 当前不提供改绑或迁移功能；将来确有需求时单独设计授权、目标核验和恢复方式。

**实现职责**

- Action 安排读取、先查绑定、查询默认建议、展示和确认的顺序；2.5 只读 Action 不调用保存函数。
- `assignment_data.py` 保留纯数据规则：课程映射、建立索引、绑定唯一性和重复添加。只有规则出现多个调用位置或明显变复杂时，再提取共同的目标解析函数。
- `assignment_storage.py` 负责单份文件的读取、字段校验和保存，不替用户选择目标，也不隐式读取另一份文件决定优先级。
- 本节是已确定的行为规范，不能仅凭现有类型定义或某个函数存在就认定整条流程已实现。

**验收与风险**

- [x] 比较函数识别新增和更新，并检查两份列表内的重复身份。
- [x] 从两份 JSON 快照读取列表并比较，通过 CLI 显示结果。
- [x] 身份校验放在字段与类型检查之后，文件缺失、JSON 格式错误和数据结构错误的既有处理通过存储测试；快照重复身份由共享函数检查。
- [x] 课程映射读取及 CLI 显示，未映射记录不丢失，数量和顺序保持。
- [x] 函数层验证绑定双向唯一性、重复添加、标题或截止时间变化后绑定保持。
- [x] 保存前校验，通过临时文件替换正式文件，测试写入和替换失败时保留原记录。
- [x] 绑定查询 CLI 遵循已有绑定优先，课程映射差异仅提示，有对应的持久化测试。
- [x] 预览后显式执行绑定并保存、重读的实际 CLI 调用流程，在隔离仓库通过验证。
- [x] 模拟快照缺项后核对旧绑定仍完整保留，不根据一次缺项自动删除绑定。
- [x] 完成 2.7 自动化离线验收，已满足本阶段约定范围；下一步进入阶段 3 的公开资料调查，尚未开展真实账号访问。

真实平台接入时还需要核实两个 ID 的作用范围、学期区分和截止时间格式。当前只比较时间字符串，不能据此判断时区、逾期或平台数据完整性。阶段 2 不要求提前解决平台登录、下载、GUI 或提交。

## 阶段 3 · 网络学堂只读读取

**实际问题**　将人工准备的列表替换为真实平台数据，减少手动发现新作业和截止时间变化的工作。

**技术方案**　先核实平台允许的访问方式，在独立适配模块中封装选定客户端。先读取一个学期的一门课程，将结果转换成阶段 2 使用的记录格式，再验证分页和列表完整性。

已有公开资料初查涉及以下项目。选型时重新核对维护状态、许可证、认证方式、依赖和真实兼容性。

- [learn2018-autodown](https://github.com/Trinkle23897/learn2018-autodown)
- [thulearn2018](https://github.com/euxcet/thulearn2018)
- [learnX](https://github.com/robertying/learnX)
- [原始上游 thu-learn-lib](https://github.com/Harry-Chen/thu-learn-lib)
- [learnX 使用的独立 thu-learn-lib 分支](https://github.com/robertying/thu-learn-lib)

### 3.1 公开调查结果

以下由 AI 于 2026-11-23 核对 README、许可证、默认分支提交、依赖及相关源码；没有安装、运行客户端或登录真实账号。提交时间表示维护证据，不等于兼容性证明。

| 项目 | 默认分支最近提交 | 许可证 | 复用判断 |
|---|---|---|---|
| learn2018-autodown | [2025-09-19，4b5bd470](https://github.com/Trinkle23897/learn2018-autodown/commit/4b5bd47070f51a49ba8a6eab323eddf6f5e5923e) | [MIT](https://github.com/Trinkle23897/learn2018-autodown/blob/4b5bd47070f51a49ba8a6eab323eddf6f5e5923e/LICENSE) | Python 下载工具；可参考接口和浏览器登录，读取与下载/归档耦合，不能直接整套接入 |
| thulearn2018 | [2024-09-17，01c1e51d](https://github.com/euxcet/thulearn2018/commit/01c1e51d393105542f36828dcceb54fff3ce81c9) | [MIT](https://github.com/euxcet/thulearn2018/blob/01c1e51d393105542f36828dcceb54fff3ce81c9/LICENSE) | Python CLI；功能齐全，但认证、凭据存储和读取副作用不适合直接沿用 |
| learnX | [2026-11-23，2c148b0f](https://github.com/robertying/learnX/commit/2c148b0f804b6062dd5ffa0d647f145c50960a5e) | [带额外限制的 MIT 文本](https://github.com/robertying/learnX/blob/2c148b0f804b6062dd5ffa0d647f145c50960a5e/LICENSE)，不能简称标准 MIT | 完整 React Native 应用，整体接入成本高；当前依赖独立库 9.1.4，可作为使用线索 |
| Harry-Chen/thu-learn-lib | [2026-10-02，07fac46a](https://github.com/Harry-Chen/thu-learn-lib/commit/07fac46a3cee98fc88cb76faf4344ea67697b274) | [标准 MIT](https://github.com/Harry-Chen/thu-learn-lib/blob/07fac46a3cee98fc88cb76faf4344ea67697b274/LICENSE) | 原始上游也在维护，仓库版本 4.2.6；课程与作业接口覆盖当前需求，应纳入首轮对照验证 |
| robertying/thu-learn-lib | [2026-11-22，0305ee55](https://github.com/robertying/thu-learn-lib/commit/0305ee55364546bc604c7af8bae183400956a952) | [标准 MIT](https://github.com/robertying/thu-learn-lib/blob/0305ee55364546bc604c7af8bae183400956a952/LICENSE) | 用户已选择作为验证对象；独立 TypeScript 库，调查版本 9.1.4，Node 运行要求为 >=22，真实兼容性待验证 |

**具体证据与局限**

- autodown 的依赖包含 `requests`、Beautiful Soup、`tqdm`、`gmssl` 和 Selenium。[登录源码](https://github.com/Trinkle23897/learn2018-autodown/blob/4b5bd47070f51a49ba8a6eab323eddf6f5e5923e/login_manager.py) 使用浏览器交互和会话文件，但会打印 Cookie/XSRF 值的部分内容、保存调试响应；`verify_session` 最终无条件返回成功。[作业同步源码](https://github.com/Trinkle23897/learn2018-autodown/blob/4b5bd47070f51a49ba8a6eab323eddf6f5e5923e/learn.py) 还会跳过单类作业列表的异常，存在部分数据被当成完整结果的风险。[2026-06 的 issue #38](https://github.com/Trinkle23897/learn2018-autodown/issues/38) 有用户修复编码后下载成功的报告，仅是局部使用证据。
- thulearn 的 [browser.py](https://github.com/euxcet/thulearn2018/blob/01c1e51d393105542f36828dcceb54fff3ce81c9/thulearn2018/browser.py) 用旧式账号密码表单登录，POST 设置 `verify=False`；读取截止时间会进入下载与文件写入流程。[README](https://github.com/euxcet/thulearn2018/blob/01c1e51d393105542f36828dcceb54fff3ce81c9/README.md) 说明会本地保存账号密码，[2026-01 的 issue #18](https://github.com/euxcet/thulearn2018/issues/18) 报告 `XSRF-TOKEN` 缺失。暂不作为直接依赖。
- learnX 主应用的额外许可条件涉及特定任职背景和项目资助来源。本项目无需复制主应用代码；独立库须按它自己的许可证评估，不能混用两者的许可结论。[应用 package.json](https://github.com/robertying/learnX/blob/2c148b0f804b6062dd5ffa0d647f145c50960a5e/package.json) 确认使用 `@robertying/thu-learn-lib` 9.1.4。
- 独立库的 [README](https://github.com/robertying/thu-learn-lib/blob/0305ee55364546bc604c7af8bae183400956a952/README.md) 提供 `getCurrentSemester`、`getCourseList`、`getHomeworkList`；Node 使用 Cookie jar。凭据登录涉及设备指纹，设备未获信任时不能靠反复重试解决；也支持携已有 Cookie 的会话，但能否复用实际账号会话尚未验证。[CHANGELOG](https://github.com/robertying/thu-learn-lib/blob/0305ee55364546bc604c7af8bae183400956a952/CHANGELOG.md) 有近期认证、超时和敏感 URL 处理修复，仓库包含真实环境测试代码，但本轮没有执行这些测试。
- 该库的真实环境测试也使用了开启旧式 TLS 重协商的 [OpenSSL 配置](https://github.com/robertying/thu-learn-lib/blob/0305ee55364546bc604c7af8bae183400956a952/test/live/openssl.cnf)。后续需先验证默认 TLS 环境，不能因库较新就假定网络环境问题已经解决，也不把放宽配置直接写入全局环境。

**补充原始上游与 fork 的比较（同日按用户提供的链接核对）**

初查只详细核对了 fork，候选比较不完整。原始上游并非停止维护；[package.json](https://github.com/Harry-Chen/thu-learn-lib/blob/07fac46a3cee98fc88cb76faf4344ea67697b274/package.json) 中的包名为 `thu-learn-lib`，仓库版本 4.2.6；fork 使用另一个包名 `@robertying/thu-learn-lib`，两者不能靠版本数字大小判断优劣。

- [上游源码](https://github.com/Harry-Chen/thu-learn-lib/blob/07fac46a3cee98fc88cb76faf4344ea67697b274/src/index.ts) 具备课程、学期和作业列表读取接口；作业列表默认逐项读取页面和描述，fork 则可只获取基本列表、按需加载详情。只做变化识别时，fork 的请求范围更贴合当前需求。
- 上游的 [Cookie 实现](https://github.com/Harry-Chen/thu-learn-lib/blob/07fac46a3cee98fc88cb76faf4344ea67697b274/src/cookie.ts) 在 Node 中维护一个封闭的简易内存 jar，忽略 Cookie 路径等属性；[HelperConfig](https://github.com/Harry-Chen/thu-learn-lib/blob/07fac46a3cee98fc88cb76faf4344ea67697b274/src/types.ts) 当前没有导入现有 jar、自定义 fetch 或请求超时的配置。fork 提供独立的 Node jar 接入和 `requestTimeout`，更方便隔离进程复用会话与控制读取失败。
- 上游 README 的“无需凭据登录”对应 `login()` 先尝试读取有效会话中的 CSRF token；这不意味着未认证也能读私有课程，Node 进程也不会自动继承浏览器会话。登录过期后仍需满足平台认证条件。
- 上游作业截止时间是 `Date`，源码使用 `new Date(h.jzsj)`；fork 通常返回带北京时间偏移的字符串。接入时必须验证服务端原始值和时区，不能直接混用两套时间处理方式。上游也有旧式 TLS 重协商配置，真实环境问题仍需验证。

**当前选择（2026-11-23）**　用户明确决定先使用 robertying fork，作为阶段 3 的接入验证对象。原始上游的对照记录保留，当前不再反复选型。2026-12-02 用户确认 fork 的真实课程列表读取成功；作业接口及原始上游的本账号兼容性仍未验证。

**字段身份需要单独确认**　[学生作业源码](https://github.com/robertying/thu-learn-lib/blob/0305ee55364546bc604c7af8bae183400956a952/src/homework.ts) 将 `xszyid` 映射为 `id`，将 `zyid` 映射为 `baseId`；`title`、`deadline` 可对应内部标题和截止时间。候选方案是以课程上下文的 ID 和 `baseId` 构造内部作业身份，保留学生记录 ID 供将来提交使用；选择须在真实课程中核对，不直接用字段名猜测。截止时间通常带 `+08:00`，但库对不能识别的形态可能保留原字符串，实际格式仍需确认。

**平台使用要求**　查到 [2025 学生手册中的网络学堂管理办法，第十三条（PDF 第 161–162 页）](https://www.rxc.tsinghua.edu.cn/__local/A/DC/57/5676BB00C2D673752ADBA0D52D6_B626842D_1D58BD.pdf#page=161)：要求通过官方网站和入口访问，对其他访问方式不保证安全保护。本轮未找到公开开发者 API 或明确授权此类自动化的说明；开源实现和用户报告均不能替代适用要求的核对。真实验证前需明确合适的访问与人工认证方式，不绕过双因素认证。

**最小接入边界**　按已选择的 fork 推进：Python 保留当前 CLI、规则与存储，小型 Node 进程负责调用该库读取并输出 JSON，Python 将它转换为既有快照。网络与认证接入由 AI 主导，数据转换由用户实践。ReadCourses 公开入口与 Python/Node 链路已离线验证，用户也已完成真实课程读取；真实作业列表尚未验证。不创建 HTTP 服务、GUI、常驻进程，也不另写一套 Python 登录协议。

阶段二总流程、2.7 验收流程和阶段三目标流程，统一记录在 [程序 README 的业务流程部分](tools/homework/README.md)。阶段三图描述整体目标；当前 CLI 已接入课程与作业只读查询，用户已确认真实作业与网页一致；保存快照及自动推进比较基准未实现。具体推进状态如下：

| 小步 | 状态 | 本步完成依据 |
|---|---|---|
| 3.1 客户端调查与选择 | 已完成 | 已核对公开源码与许可证，用户选择 fork；真实兼容性仍待验证 |
| 3.2 字段转换 | 已完成（约定输入范围） | 5 项新增测试通过，覆盖字段、顺序、输入保持、空列表和重复身份 |
| 3.3 最小 Node/Python 进程通信 | 模拟作业链路与真实课程链路已验证 | 原有作业通信测试通过；ReadCourses 已通过真实验证，作业读取仍需接入会话 |
| 3.4 一门真实课程只读验证 | 本轮真实使用验收通过 | 网页数据一致；2026-12-03 用户确认间隔 12 小时后登录和作业读取正常，不据此推断永久有效或精确超时规则 |
| 3.5 快照与比较衔接 | 3.5.1–3.5.3 已完成 | 保存函数与读取检查已验收，用户反馈本次返回全部作业；下一步确定首次保存的 CLI 契约 |
| 3.6 阶段验收 | 待开展 | 模拟网络/会话/部分列表失败，核对旧快照保持；人工与官方网页逐项比对真实数据 |

推进比较基准表示已读取新信息，不表示作业已处理。首次基准及推进后未绑定记录的查询方式留到 3.5 明确，避免仅显示新增/更新导致待处理记录被忽略；不提前引入另一套任务状态模型。

**用户实践**　使用脱敏响应样本实现字段转换，核对平台页面与程序结果。AI 协助调查客户端、认证和网络失败行为。

**重点知识**　HTTP 响应、身份认证与会话失效，以及模块接口。

**验收与风险**

- 官方网页与程序读取的课程、作业、截止时间和附件描述逐项对应。
- 覆盖分页、字段缺失、超时和会话过期，读取失败时保留上一次完整快照。
- 原始账号凭据、Cookie 和令牌仅在明确授权的本地认证流程中处理，妥善存放并控制日志内容。
- 对外传给比较模块的数据使用内部格式，使平台变化集中在适配模块中处理。

## 阶段 4 · 附件下载与原件归档

**实际问题**　完整保存原始题目及其更新版本，并在下载中断后能够继续处理。被 Git 忽略的 PDF 需要独立的恢复途径。

**技术方案**　原件首先归档到仓库外，记录平台身份、附件来源、原始文件名和内容哈希。相同内容复用，同名新版独立保存。下载先写临时文件，验证成功后进入正式归档。

**用户实践**　先用本地假文件完成命名、哈希比较和归档记录，再接入网络下载。

**重点知识**　`pathlib`、文件哈希、临时文件与中断恢复。

**验收与风险**

- 覆盖中断、重复下载、同名不同内容、异常文件名和路径越界。
- 验证下载结果确为预期附件，识别会话过期返回的登录页等异常内容。
- 分别记录附件已被发现和已完整归档的事实，未完成项在下次运行时继续处理。
- 归档和映射纳入备份，并实际恢复一份文件验证恢复流程。
- 将所需原件复制到作业目录时遵循现有 Skill 的保留与冲突处理规则，并核对暂存范围。

## 阶段 5 · 初始化与题目转录整合

**实际问题**　把平台作业准确关联到本地分支、目录和转录目标，处理初始化中途失败与重复执行。

**技术方案**　准备包含平台作业、课程、编号、分支和远程动作的初始化计划。人工确认后调用现有 `NewHomework`，核对实际创建结果后更新绑定与进度。随后准备原件和目标 `.tex`，使用现有 Problem Importer。

**用户实践**　实现待确认摘要，使用隔离仓库和一份历史作业验证整条流程，并对照原件校对转录结果。

**重点知识**　多步骤操作的失败状态、重试与结果核验。

**验收与风险**

- 修复更新 `main` 后重新计算编号可能偏离预览目标的问题。执行前核对确认过的目标，变化时返回新的计划。
- 在隔离仓库验证目录或分支已存在、推送失败和重复执行，避免重复初始化或错误绑定。
- 本地创建与远程推送的进度根据实际结果记录，失败后能够检查并继续处理同一作业。
- 原件完整保留，转录后的公式、语言、题目顺序和图形由用户对照检查。
- 编译验证通过后检查相关页面的布局，结合原件确认内容。
- 若扩展合并与清理操作，核对分支 tip 的包含关系和远程清理目标。对同一仓库的自动写操作进行串行控制。

转录初期通过现有 Skill 交接。出现稳定的批处理需求时，再评估官方模型调用方式的必要性、可靠性和复杂度。

## 阶段 6 · 辅助提交

**实际问题**　确认待提交 PDF 对应正确作业，并取得服务端实际提交状态。

**技术方案**　复用 `Compile`，准备包含目标平台作业、截止时间和 PDF 的提交前摘要。初期由用户在官方网页提交，再核对服务端记录。提交接口的集成在平台要求和技术可行性明确后单独评估。

**用户实践**　编写提交前检查与摘要，学习如何选择可验证的完成依据。

**重点知识**　产物有效性、目标匹配，以及本地状态与服务端状态的关系。

**验收与风险**

- 测试 PDF 缺失、编译失败、产物过期和错误映射。
- 编译结果、Git 同步情况和平台提交状态分别根据实际证据更新。
- 正式提交前明确授权，提交结果通过对应作业的服务端记录核对。
- 上传中断或结果不明确时，先查服务端状态，再决定后续处理。

## 未来的轻量 VS Code 插件接口

插件先提供刷新和展示，再按实际需要逐项接入写操作。

- 以现有 CLI 作为进程接口。TypeScript 收集选择并展示结果，Python 执行规则和文件、Git 操作。
- 第一条机器接口拟为 `Status --json`。届时提取状态收集逻辑，让文本展示和 JSON 展示使用同一份数据。
- JSON 带 `schema_version`。成功结果写入标准输出，诊断写入标准错误，失败返回非零退出码。`next_number` 作为显示提示，创建时重新校验。
- 插件集中解析 JSON，检查返回结构和接口版本。测试中文与空格路径、进程启动失败和非零退出码。
- 从受信任的工作区调用选定仓库入口，通过 `spawn` 的参数数组启动，并明确工作目录。
- 接入写操作时，CLI 提供结构化计划，插件展示并收集确认，Python 执行前复核目标与状态。

## 当前下一步

**任务：3.5.4a 给 ReadHomeworks 增加可选快照保存。状态：用户已委托 AI 确定新方案，接口现已确定，待用户实现；程序尚未支持 --output。3.5.3 本次真实兼容验证已通过。**

**已确定方案（2026-12-03）**　不新增 ExportAssignments，不新建 export_assignments.py。在 ReadHomeworks 增加可选 --output（Path），复用原有 --apply/--overwrite。读取与存储仍是独立函数，但 CLI 同一个入口可查询或保存。保留 CompareAssignments 的离线比较和 BindAssignment 的独立确认写入；日常认证用 Login/自动重登，ImportSession 仅保留已有备用模式。暂不增加独立校验、保存基准、推进基准等 Action，也不提前固定平台同步/附件/提交命令。后续根据端到端使用结果再设计必要的便捷编排。

行为契约：

- 不带 --output：维持现有立即查询和显示；--apply 或 --overwrite 没有保存目标，明确报参数错误。
- 带 --output、不带 --apply：检查课程 ID、输出路径及覆盖许可，显示课程、绝对目标路径、创建/替换操作，然后 preview 返回；不读平台/钥匙串/会话内容，不写快照或建目录。此时没有本次在线数据，不显示作业数量。
- 带 --output 和 --apply：预检后沿用现有钥匙串或显式 --session-file 的读取选择，获得完整三类普通作业，再调用 save_assignments(path, assignments, overwrite=args.overwrite)。保存成功后再显示原有作业结果和已保存路径/数量。允许合法空列表；读取/校验/写入异常向上传播，不能打印保存成功，不修改绑定或 Git。
- 输出路径展开 ~，相对路径沿用当前工作目录。拒绝目标符号链接、已有非普通文件及不存在的父目录；已有普通文件默认拒绝，只有 --overwrite 才允许替换。若要 resolve，应先检查目标符号链接，并保留对原目标的检查；不要因规范化提前丢失符号链接信息。快照不含认证数据，建议存仓库外，但不强制拒绝仓库内路径；不复用会话专用路径校验，不新增通用路径框架。
- 不增加备份轮换、网络重试或另一套 JSON 写入；save_assignments 保持现有的再次校验、默认不覆盖及临时文件发布规则。预检服务于预览和早报错，真正保存仍依赖该函数，不能用预先 exists 检查替代安全发布。
- --output 仅用于 ReadHomeworks，给其他 Action 时明确报参数错误。既有 Action 的 --apply 规则保持；仅调整 ReadHomeworks 为“有 --output 才可 --apply”。

**当前用户小任务**　只修改 scripts/homework.py 与 scripts/actions/read_homeworks.py：入口添加 --output 的 Path 参数及上述参数组合检查；Action 保持 run 签名，增加输出预检、preview 分支及读取成功后的 save_assignments 调用，复用原读取和展示代码，不复制两套读取流程。docstring 仍用一句话。先完成这两个文件，不写测试，不改 Node、公共存储或另建 Action。

用户完成后由 AI 审查、编写并运行隔离 Action/CLI 测试，同步 README 和 Skill 的模式/授权规则。重点验证无输出时原行为、输出预览完全不读取、不同登录源成功保存、空结果、缺参/错误参数组合、中文与空格及相对路径、已有目标/符号链接/父目录、网络或保存失败时旧文件保持及无成功提示。实现未通过前不修改已发布手册为“支持”，不执行真实账号读取。本轮只确定方案、布置用户任务并更新计划，不代写程序。

3.5.4 后续先导出 current.json，再复用 CompareAssignments 与 previous.json 验证变化。首次导出不自动推进基准；基准更新及全部未绑定记录查询另做小步，避免推进后遗漏待处理记录。旧的独立 ExportAssignments 候选已被本方案替代，不继续布置其实现。

**3.5.3c 真实验收结果（2026-12-03）**　用户明确反馈修正后重新运行返回全部作业；此前也已确认不带 --session-file 的课程读取成功。3.5.3 的结构与总数检查完成本次离线/真实验收，无需再要求重登或重复读取。此反馈验证本账号本次请求兼容，不推断平台所有未来结果绝对完整或认证永久有效。阶段三整体未完成，首次快照 CLI、基准推进及阶段验收仍待开展；本轮仅更新文档，未执行网络请求或 Git 写操作。

**3.5.3c 起始位置约束修正（2026-12-03，AI 完成）**　用户反馈课程读取成功，作业报 zyListWj 的 iDisplayStart missing/invalid/not-zero；该诊断不能区分具体原值，也不推断用户设备信任失效。核对 [DataTables 协议](https://legacy.datatables.net/usage/server-side.html)后确认 iDisplayStart/iDisplayLength 是客户端请求分页参数，不是必需响应字段；已安装 SDK 9.1.4 的表单只按课程 ID 过滤，不发送这些参数。原实现把浏览器中的回显字段推广为所有 SDK 响应必须提供，是不必要的约束。

现已删除起始位置校验及对应诊断白名单，以 aaData 数组、有效 iTotalDisplayRecords、两者条数一致作为本阶段完整性条件。依赖服务端正确报告筛选后总数，重复身份仍由 Python 拒绝；不依赖起始位置元数据、不新增分页请求，不绕过条数不符。更新既有 12 项响应测试，覆盖空/非空列表的分页参数缺失/null/其他回显，截断测试不再提供起始位置且明确验证条数失败项；手动与钥匙串 SDK 及 Python 桥接假响应移除起始位置，验证实际链路正常。完整 Python 248 项、Node 64 项及加载检查通过，无跳过，退出码 0。未访问真实账号/钥匙串、修改正文或执行 Git 写操作；修正后的真实验证尚待用户反馈。

**3.5.3c 本次诊断改进（2026-12-03，AI 完成）**　通用 missing/invalid/incomplete 报错不足以定位真实失败，因此在既有 Node 校验处增加固定 homework_list/check，钥匙串进程及 Python 显示各自校验端点/检查名白名单。只区分数组、筛选总数、起始位置及条数是否一致，不输出值、响应正文、URL 或凭据；检查规则、请求范围、重登和失败时不保存会话的行为均不变。新增 1 项 Node 及 2 项 Python 测试，完整 Python 248 项、Node 64 项和加载检查通过，无跳过，退出码 0。未访问真实账号/钥匙串，不执行 Git 写操作；当前真实错误原因仍待用户提供更新后的安全报错，不能记录为已修复或已通过。

**3.5.3b 初次离线验收记录（2026-12-03，起始位置条件已由 3.5.3c 修正）**　在既有 homework-response.mjs 增加简短整数解析及条数检查，原先要求 iTotalDisplayRecords、iDisplayStart 存在，接受非负安全整数或纯数字字符串；不把 null/布尔/空字符串等转换为 0。原先要求起点为 0，现已取消；数组长度仍必须等于筛选后总数，合法零条通过。iTotalRecords 和 iDisplayLength 不参与完整性判定。不限制最多 30 条，不新增翻页请求、依赖或 SDK 修改。缺字段/无效总数/部分列表继续使用 INCOMPLETE_HOMEWORK_LIST，安全报错补上 incomplete，认证和课程逻辑不变。

新增 6 项响应层测试、3 项逐状态截断集成测试、1 项自动重登后截断的私有协议测试；原有假响应补齐计数字段，Python 安全错误断言同步。覆盖服务端前后筛选总数不同、31 条完整结果、缺失元数据、非法数值与偏移、30/31 截断、行数多于总数、不返回部分 stdout/新会话及不追加请求。完整 Python 246 项、Node 63 项和加载检查通过，无跳过，退出码 0；未访问真实账号、钥匙串或快照，不执行 Git 写操作。自动快照保存仍未接入，真实兼容待当前用户任务确认。

**3.5.3a 验收结果（2026-12-03，按既定 AI 网络适配分工完成）**　新增 node/homework-response.mjs，利用 SDK 的 fetch 配置在三类普通作业请求的成功 JSON 响应进入 SDK 前检查 object.aaData 必须为数组，明确 [] 仍有效。检查克隆响应，不消耗 SDK 的原响应；仅限 learn.tsinghua.edu.cn 的 zyListWj/zyListYjwg/zyListYpg。课程、登录、可选优秀作业、非 200 响应、登录 HTML、非法 JSON 和业务失败继续由 SDK 按原逻辑处理。没有改动第三方源码、认证协议、请求数量或字段转换；不凭猜测增加分页参数或总数规则。

手动 session.mjs 和钥匙串 saved-reader.mjs 两个工厂均接入保护层；缺失/非法列表返回限定 INCOMPLETE_HOMEWORK_LIST，文件模式内部 Node 给安全诊断，钥匙串模式经 Python 显示明确错误，不把响应结构错误称为密码失效，也不更新保存会话或阻止后续凭据登录。任一普通列表异常不返回部分结果；合法空列表、SDK 过期重登和可选优秀作业失败行为保持。

新增 5 项保护层测试、3 项实际 SDK 的逐状态缺字段失败测试、1 项钥匙串 Node 协议测试及 1 项 Python 错误/会话保持测试。完整 Python 246 项、Node 53 项和加载检查通过，无跳过，退出码 0。测试均使用假响应和假存储；未访问真实账号，不新增快照 CLI 或自动覆盖基准。

**3.5.3b 当前信息与最小方案（2026-12-03）**　用户提供 zyListWj 的脱敏样本：aaData=[]、iDisplayLength="30"、iDisplayStart="0"、iTotalDisplayRecords="0"、iTotalRecords="0"，另有 sEcho 和 sSearch。四类请求指未交、已交未改、已批改和优秀作业，不是作业数量；SDK 已批改端点拼写为 zyListYpg。此样本只说明本次未交列表为空，不能证明所有状态为空或非空时不会分页。

用户主要关注未交作业，并说明通常不超过 30 个。现阶段不实现自动翻页：按 [DataTables 字段约定](https://legacy.datatables.net/usage/server-side.html)，以 iTotalDisplayRecords（筛选后的总数）核对 aaData 条数，不能混用筛选前的 iTotalRecords。若条数不符、总数缺失或无效，整次读取失败，不把部分列表当完整结果。不要求响应回显 iDisplayStart/iDisplayLength。实际分页请求参数未验证，不猜测参数或硬编码“最多 30 个”。服务端计数本身仍须准确，不能据此保证平台绝不会漏报。

现有 ReadHomeworks 仍读取三类普通作业；未来只读未交时，要明确快照范围，已交导致未交列表缺项不删除本地作业或已确认绑定。优秀作业不属于当前新作业发现需求。3.5.3 尚待新增检查的真实兼容反馈，不接入自动快照更新。

**3.5.2 验收结果（2026-12-03）**　用户明确委托 AI 完成这一部分并简要解释。AI 沿用用户已写的函数签名、字段和身份校验，补齐 save_assignments：展开路径、拒绝符号链接、同目录临时 UTF-8 JSON、关闭后通过 link/replace 发布、finally 清理本次临时文件。保留原有加载、绑定保存与备份实现，未新增 CLI 或网络调用。新增 13 项隔离临时目录测试，覆盖中文/空列表/额外字段及输入保持、默认拒绝覆盖、显式替换或新建、非法字段/重复身份在临时文件前拒绝、普通/断链拒绝、父目录不创建、~ 展开、部分写入/中断/序列化/临时创建/发布失败，以及目标在写入期间被其他写入者创建时不覆盖。存储模块 58 项与完整 Python 245 项通过，无跳过，退出码 0；Node 未改未重跑，最近 44 项基线保持。

上述 SDK 核对及最小响应检查现已由 3.5.3a/b 完成，真实兼容待 3.5.3c 用户重读；不直接自动覆盖比较基准。通过后再布置用户参与首次基准、比较和保存的编排，明确课程范围及未绑定记录查询。3.5.2 委托只涵盖此保存函数与测试/文档，不自动接管后续 Python 业务学习任务。

**3.5.1 验收结果（2026-12-03）**　用户已提取 `_validate_assignment_fields(assignments: object) -> None`，load_assignments 依次解析 JSON、校验字段、校验身份唯一性、返回数据；原有规则与报错保持。AI 未修改用户实现，新增 6 项纯校验测试及 2 项加载回归，覆盖空列表/额外字段/字符串空值、输入保持、各结构/字段类型与缺失错误、重复身份留给独立校验，以及加载仍拒绝重复身份。存储模块 45 项与完整 Python 232 项全部通过，无跳过，退出码 0。用户随后已补齐一句话 docstring，3.5.1 完成；本轮只核对这项文档修改，不重复运行测试。

**已实现的 save_assignments 契约**　接口为 `save_assignments(path: Union[str, Path], assignments: list[Assignment], *, overwrite: bool = False) -> None`，有一句话 docstring。这是本地存储函数，不访问平台、Git 或绑定，不新增 CLI，也不自动备份：

- 先复用 `_validate_assignment_fields` 与 `validate_assignment_ids`；空列表和额外字段规则不变，不修改输入。
- 路径支持 str/Path，并展开 ~；拒绝目标符号链接（包括断链），不创建父目录，父目录缺失时让文件系统异常向上传播。
- 在目标同目录写 UTF-8 临时文件，JSON 使用 ensure_ascii=False、indent=2；先写完并关闭，再发布到目标。
- overwrite=False 默认不覆盖。发布使用 os.link(temp_path, path)，目标已存在时抛 FileExistsError，连同“临时写入期间目标刚被创建”的情况也保留该目标；不能仅先 exists 检查后无条件 replace。
- overwrite=True 表示调用者已允许替换，以临时文件 replace 目标。校验、序列化、写入或发布失败不得截断原文件；finally 只清理本次创建的临时文件。成功返回 None，不打印或吞掉异常。

实现沿用现有 save_bindings 的写入/清理及 session_storage.save_session 的 link/replace 发布方式，保持它们原样。测试已覆盖上述正常、错误及竞争情况。此阶段只验证离线保存，首次基准/覆盖确认由未来 CLI 编排，真实自动保存仍须先处理 SDK 完整性限制。

**最新真实反馈（2026-12-03）**　用户此前已确认各状态合计数量、标题和截止时间与网页一致；本次明确补充间隔 12 小时后登录依旧可用，并能正常读取作业列表。原先“暂作假设”的间隔使用检查现已有真实反馈，本轮认证与作业读取使用验收通过。仅凭结果不能区分缓存仍有效或 SDK 自动重登，不推断永久免登录或精确过期规则，也无需为此再等待、清理会话或增加凭据日志。继续当前 3.5.1 用户任务，阶段三整体仍未完成；AI 未读取真实凭据或访问账号。

**3.5 的小步安排**　先在离线范围复用字段校验，再实现快照保存并以临时文件测试；在接入真实自动保存前，由 AI 按网络适配分工处理下文 SDK 缺失列表结构、分页/总数等完整性限制。随后再明确首次基准、比较成功后更新基准的 CLI 以及查询未绑定记录的方法。明确课程范围，失败保留旧快照、不修改绑定；推进比较基准不等于完成或绑定作业。不为这一阶段增加另一套任务状态框架。

**已验收的字段校验边界**　`_validate_assignment_fields` 只校验列表/字典结构及四个必需字符串字段，不读写文件、不改输入；合法返回 None、非法抛 ValueError，允许空列表与额外字段。重复身份检查继续由 validate_assignment_ids 承担。此提取供后续保存复用，不扩展校验规则或重构其他模块。

**已确定并实现的方案（2026-12-02）**　目标是一次设置后按需自动重新登录，平台仍可撤销设备信任或要求二次认证，不承诺永久有效。一个 macOS 钥匙串 generic-password 项目（service=Homework.network-learning，account=default）保存 credential（username/password/fingerPrint）、session（完整 cookie_jar/csrf_token）及必要时 blocked_reason；不落仓库或普通 JSON。Python 标准库 ctypes 封装 Apple Security/CoreFoundation API，不引入第三方 Python 依赖，钥匙串保护依赖本机权限，不能保证与同用户所有程序完全隔离。

Login 默认预览；用户本机 Login --apply 隐藏输入账号、密码、已通过官方认证的设备指纹，SDK 登录并探测成功后才保存；替换必须 --overwrite，失败不覆盖旧保存。ForgetLogin 默认预览，--apply 仅删除这一项目，不注销浏览器或删除旧 JSON。设置和忘记操作不由 Agent 代执行。初次 Chrome 获取 fingerPrint 的一次性步骤已记入 README 4.8；没有实现自动浏览器控制或后台保活。

ReadCourses 和 ReadHomeworks 缺省从钥匙串读取，经私有 stdin 管道交给 saved-reader.mjs；进程参数、环境变量和用户输出不含秘密。Node 复用 SDK 的 Cookie jar 与 CredentialProvider，有效会话直接查询，失效时重登并重试一次，再经捕获的管道返回业务数据和更新会话。Python 校验业务结果后更新钥匙串，随后 Action 展示结果。单请求 10 秒、含登录的子进程总上限 120 秒；显式 --session-file 仍用原有 30 秒旧模式，不自动密码登录。

密码错误/设备不受信任时仅输出限定错误码，记录 blocked_reason；以后读取先停止，直到用户成功 Login --apply --overwrite。网络故障保留原数据，钥匙串保存失败不报告成功。保存登录、查询和忘记操作使用本机非阻塞文件锁，拒绝多进程同时更换会话；锁文件位于用户临时目录，无凭据内容。SDK 仍统一处理并行作业请求的单次登录。没有修改第三方源码、升级依赖或复制登录协议。

**离线验收**　新增 19 项 Python 保存登录/钥匙串测试、8 项实际 SDK 模拟 SSO 测试及 3 项 CLI 测试；既有测试同步缺省登录语义并显式 mock，测试不会访问真实钥匙串。覆盖有效缓存不登录、过期更换 Cookie/CSRF、并行列表共享一次登录、初次验证后保存、重复项目拒绝/显式更新、失败保留/阻止后续重试、错误脱敏、隐藏输入与中断、同机并发锁、Python→Node stdin 真子进程假网络。完整 Python 224 项、Node 44 项、加载检查及 Python 3.14 下新增 19 项均通过，无跳过，退出码 0。原生符号和 CF 字典构造检查通过，但未实际创建/读取/删除任何真实钥匙串项目；真实 ACL/授权提示、本账号设备信任及自动重登仍需用户确认。

**认证使用验收（2026-12-03）**　间隔 12 小时后登录及作业读取正常，用户已补充真实验证结果；无需重复布置登录/等待任务。缓存复用与自动重登的内部路径由现有模拟测试分别覆盖，真实反馈验证了本次间隔使用的结果，不是永久免登录保证。后续出现设备信任撤销或密码变化时仍由用户在本机处理，凭据不进入对话。

**会话过期补充调查（2026-12-02，AI 按用户请求搜索公开仓库）**　用户反馈约一小时后缓存失效，官方网页闲置约半小时也会要求登录；这是用户观察，未核实精确超时规则，真实作业核对仍未通过。核对 fork 当前 README、认证源码、更新记录及上游 issue 后，确认：

- [上游 #11](https://github.com/Harry-Chen/thu-learn-lib/issues/11)讨论 token 失效后通过凭据回调重新登录并重试，维护者确认由 #14 解决；[上游 #49](https://github.com/Harry-Chen/thu-learn-lib/issues/49)讨论复用仍有效的 CSRF 和 Cookie，不能据此认为失效会话可以直接恢复。
- [fork 登录文档](https://github.com/robertying/thu-learn-lib/blob/main/README.md#logging-in)及[请求实现](https://github.com/robertying/thu-learn-lib/blob/main/src/request.ts)已有 CredentialProvider 自动重登并重试一次；需用户名、密码及有效设备 fingerPrint。与本机锁定 9.1.4 对照，该能力已经存在，无需为了获得它先升级。当前程序只导入 Cookie/CSRF，没有 provider，因此会话过期时停止属于所选接入方式的限制。ensureSession 是检查并在具备凭据时重新登录，不保证延长会话或让旧 Cookie 重新有效。
- [上游 #73 的维护者讨论](https://github.com/Harry-Chen/thu-learn-lib/issues/73#issuecomment-3093160058)给出通过浏览器/WebView 完成交互并取得设备指纹的线索；[fork 9.1.0 更新记录](https://github.com/robertying/thu-learn-lib/blob/main/CHANGELOG.md)明确指纹不再受信任时返回 DEVICE_NOT_TRUSTED，重复同样凭据不能完成二次认证，需要回到浏览器处理。讨论是技术线索，不是本账号自动重登已验证的证据。
- [上游当前 login 实现](https://github.com/Harry-Chen/thu-learn-lib/blob/master/src/index.ts)先尝试从已有登录态页面取 CSRF；这解释了“无需凭据登录”的版本说明，不表示匿名访问或保证恢复完全失效的会话。

当时调查只提出 provider 与简化浏览器交接两个候选；用户随后明确委托 AI 实现，现已选择上述钥匙串 + provider 方案。该选择不表示本账号兼容性已验证；后续解释继续区分“旧手动模式需要重新导入”和“所有方案都只能手动导入”。

**3.4.10c 验收结果（2026-12-02）**　用户已正确注册 ReadHomeworks → read_homeworks，并将其加入拒绝 --apply 的集合。AI 未改入口或 Action 源码，新增 5 项 CLI 测试，覆盖帮助、--apply 退出 2、缺参/纯空白 ID/非法路径/缺失文件退出 1、真实解析与分派下的模拟展示和空列表，以及业务错误/文件错误/中断退出 1/130。验证中文与空格路径规范化、假会话文件、脏工作区文件和 Git 引用保持，无部分输出。完整 Python 202 项通过，无跳过，退出码 0；所有 Git 测试操作在隔离本地仓库中，不访问真实账号。README 与 SKILL.md 已同步；quick_validate 因缺少 PyYAML 未成功，改用标准库检查 frontmatter、围栏与本地链接，未新增依赖。

**真实作业核对记录**　用户已反馈可读取真实作业，并明确确认网页比较的数量、标题和截止时间正确。本次不索取平台请求、HAR 或认证内容；后续平台更新仍需结合完整性校验判断，不能由一次人工核对推导所有未来列表都完整。

真实作业仍由用户本机查询指定课程，不授权 AI 打开真实凭据或扩展到其他课程、作业详情、附件或提交；不保存快照、修改绑定或 Git。旧模式过期仍用 ImportSession，缺省钥匙串模式沿用 3.4.12 的自动重登及失败阻止规则。真实结果核对后，仍须处理下文 SDK 缺失列表结构及总数/分页检测限制，再决定 3.5 的快照保存接口。

**3.4.10b 验收结果（2026-12-02）**　用户已实现展示 Action 并修正 assignment_id 拼写。按用户“你帮我修一下”的明确委托，AI 只将两个条件修为 `if not args.session_file` 和 `if not args.course_id or not args.course_id.strip()`，保留其余实现。前者适配 argparse 的 Path/None，后者先用短路判断排除 None 再检查字符串空白。8 项 Action 测试与完整 Python 197 项全部通过，无跳过，退出码 0。

test_read_homeworks.py 的 8 项覆盖展示及输入/文件保持、模块资源定位、空列表、缺少会话参数、缺少/纯空白课程 ID、路径拒绝与规范化、桥接错误/中断无部分输出，以及不存在会话交给加载层，均使用临时假文件与模拟桥接，不访问真实账号。

**已完成的入口接入**　在 scripts/homework.py 的 ACTIONS 注册 ReadHomeworks → read_homeworks，并拒绝 --apply。复用 --session-file 和 --course-id，不新增参数或特殊分派。注册由用户完成，AI 负责 CLI 测试与 README、SKILL.md 同步。

**3.4.10a 验收结果（2026-12-02）**　用户已添加 session_file 类型标注、脚本/会话/课程 ID 参数顺序、四处 from None，并补齐两处 expanduser().resolve()。原有解析与转换保持；AI 未修改用户桥接实现。此前 AI 已同步 test_learn_bridge.py、mock_learn.mjs 和 README，增加参数与预算检查、路径展开、启动/解码错误脱敏及 Python→Node→SDK 假响应链路。假 SDK 成功和普通列表失败均验证，未访问网络或真实会话。

本轮完整 Python 189 项全部通过，无跳过，退出码 0，原先路径展开失败已消除。Node 实现未改，本轮未重复运行，最近 36 项基线保持。用户实现中较长的参数列表行不影响验收，不将可选排版整理作为主线任务。

**已验收的 Action 行为**　scripts/actions/read_homeworks.py 定义 run(repo: Repository, args: Namespace) -> None，含一句话 docstring。检查 --session-file 与非空白 --course-id，复用 validate_session_path，按模块位置定位 node/read-homeworks.mjs，调用 read_node_homeworks(args.course_id, session_path, script_path)。完整读取成功后再打印 course_id、作业总数及各条 assignment_id/title/due_at；字段使用桥接返回的内部名称，空 due_at 显示 (not given)。空列表正常显示 0；异常沿用入口处理，不捕获后冒充空列表，不写文件、绑定或 Git。

公开命令现为 ReadHomeworks --session-file <path> --course-id <id>，立即只读且拒绝 --apply，已通过离线 CLI 验收；不直接运行内部 Action 脚本。真实平台核对由用户在本机完成，AI 的开发测试继续只用假数据。

3.4.8 已通过：2026-12-02 用户明确确认 ReadCourses“输出了正确的课程列表”。这是用户本机的真实验证反馈，AI 未读取会话或自行访问账号；不据此宣称作业列表、下载或提交已验证。

**3.4.9 验收结果（2026-12-02，AI 按既定 Node 分工实现）**　新增 read-homeworks.mjs 与 13 项测试。入口接收会话路径和 course_id，复用 loadLearnClient，显式调用 getHomeworkList(courseId, {details: "none"})，只输出 baseId/title/deadline 列表；不查询学期或课程、不请求单份作业详情或下载附件。SDK 将未交、已交未批和已批三类列表合并，额外并行查询优秀作业元数据，共四个请求。普通列表任何一个失败则无部分输出；优秀作业列表失败仍可成功，不将优秀作品另算普通作业。单请求上限 10 秒，失败不自动重试或登录；已启动的并行请求可能继续到完成或超时。退出码 0/1/2 分别表示成功、执行失败、参数错误，错误不附带 SDK 原文或 cause。

13 项测试使用实际 SDK 与假 fetch，覆盖三类状态合并、baseId 而非学生 id、标题与时区转换、合法空列表、会话文件不变、优秀列表失败、各普通列表失败无部分输出、403 不重登、实际 SDK 超时、非法 JSON 错误脱敏、重复 ID 保持，以及真实 Node 子进程的参数与缺失文件退出码。Node 全部 36 项、npm run check 均通过，无跳过，退出码 0。本步只新增两个 Node 文件并更新手册与计划，Python/依赖/Skill 未改；未读取真实会话或访问平台。

**完整性边界（后续快照流程继续遵守）**　固定 SDK 的作业请求只按课程 ID 传 aoData，自身无分页循环或返回总数核对。前置响应检查拒绝缺失数组、缺失/无效筛选总数及条数不符，不依赖响应中的分页参数回显；修正后用户本次真实重读成功。未实现自动翻页，依赖服务端准确报告筛选后总数，不能将一次真实通过视为所有未来结果完整的保证。重复 ID 仍交给 Python 拒绝，不静默去重。

**已验收的作业桥接接口**　read_node_homeworks(course_id, session_file, script_path) -> list[Assignment]。Node 参数依次为脚本绝对路径、会话绝对路径、课程 ID，两个路径均展开 ~；使用参数列表、独立捕获 UTF-8 输出及 30 秒进程上限。JSON/记录检查后调用 normalize_homeworks；启动、超时、解码、JSON 解析异常用 from None。没有兼容旧模拟参数的双模式。

旧测试、mock_learn.mjs 和 README 示例已由 AI 同步新签名，不再有旧调用参数不匹配问题。桥接验收后再由用户实现作业展示 Action；之后才在本机针对代数-1 核对真实数据。已有 read_courses.py 保持原样。

**已确定的首次验证方式（2026-12-02，用户明确选择）**　使用现有仓库外明文 JSON，路径为 ~/Library/Application Support/Homework/session.json；不需要再次询问同一存储选择。用户已知文件权限 600、专用新目录 700 不等于加密，同用户程序仍可能读取。选择仅针对首次验证，长期是否迁入钥匙串以后按实际需要决定，不因此先增加存储框架。

**已完成的本机验证步骤**　用户在 Chrome 官方网页正常登录，从同一成功请求取得 Cookie 请求头值与解码后的 _csrf 参数值，在本机通过 ImportSession 隐藏输入保存，并运行 ReadCourses，已确认输出正确课程列表。Cookie/token、含令牌的完整 URL 或请求截图不进入对话。失效时重新网页登录，再显式更新本机缓存，不自动密码重登。

已完成的首次真实访问范围为本账号当前学期的学生课程列表，用于确认代数-1 的平台 ID。下一步用户本机作业核对仅针对代数-1，物理-1 案例留待后续；不读单份作业详情或附件、不修改映射或快照。AI 不运行真实会话的查询或打开该文件。

**准备检查结果（2026-12-02）**　本地 Status 退出码 0；先在临时路径验证 ImportSession 默认预览不读输入、不创建目标目录，再对上述候选真实位置只做预览，显示 create session file，退出码 0。未运行 --apply 或创建真实会话文件。已核对 Chrome 官方 Network 文档的 Request Headers、Payload/Query String Parameters 与解码显示；实际平台页面的字段是否出现仍由用户核对。用户只需反馈课程是否与网页一致、命令退出码或简短 ERROR 行，未反馈前不标记本任务完成。

**另记的非阻塞问题**　本轮 Status 将根目录 tools 列为课程，这是程序迁出 Skill 后课程目录识别应单独核查的小问题；不影响当前 ReadCourses 链路。本轮不修改其实现，后续修复先按协作约定明确用户和 AI 分工。

**3.4.7c 验收结果（2026-12-02）**　用户实现的 read_courses.py 原样保留：模块位置确定 Node 脚本，规范化路径传给桥接，获取并校验全部数据后打印学期、数量、课程 ID 和英文名；空名显示 not given 并保留 ID，空列表显示零条。AI 新增 7 项 Action 测试和 5 项 CLI 测试，注册 ReadCourses 并拒绝 --apply，同步 README 和 Skill。验证路径/输入不变、程序资源定位不依赖工作目录或目标仓库、缺参/不合适路径、同名及空英文名、错误与中断无部分输出、脏工作区与 Git 引用保持。真实子进程 CLI 的缺失文件错误在加载阶段停止，不发平台请求。

完整 Python 185 项、Node 23 项与加载检查通过，无跳过，退出码均为 0。Skill 专用 quick_validate 因缺少 PyYAML 未运行成功；标准库 frontmatter、代码围栏和本地链接检查及 git diff --check 通过，未安装额外依赖。本次只修改入口注册、测试及文档，不改写用户 Action，不进行真实凭据或平台访问。

路径检查语义已重新核对：validate_session_path 为保存目标设计，允许不存在的仓库外路径；`path.exists() and not path.is_file()` 只拒绝已经存在的非普通文件，不保证文件存在。沿用用户当前实现，将不存在文件交给底层加载报错；提前检查仅是诊断优化，不作为验收阻塞项，不修改共用函数以免破坏保存新文件的用途。

**当前环境检查**　用户安装后，已实际确认 `node --version` 为 `v26.13.1`，`command -v node` 为 `/opt/homebrew/bin/node`，满足所选库 Node >=22 的运行要求。

**3.4.7b 桥接验收（2026-12-02，AI 实现，事前未单独明确负责人）**　AI 当时将本步判断为重复接入而代写；用户随后要求不得擅自接管应由用户完成的任务，按上文协作规则执行。用户未要求撤回该实现，现有代码保留。在 learn_bridge.py 增加 read_node_courses(session_file, script_path) -> dict，路径展开并转换为绝对路径后通过参数列表传给 Node；stdin 关闭，stdout/stderr 分别捕获为 UTF-8，进程总上限 30 秒。先检查退出码再解析 JSON，随后调用 validate_course_list，成功返回完整对象；不更改原有 read_node_homeworks，不抽取通用框架。启动、超时、解码及解析错误转换为简短 HomeworkError，使用 from None 抑制可能带有原始输出的异常链，校验错误保留安全的字段与索引提示。

新增 test_learn_course_bridge.py 共 11 项测试，覆盖启动/超时/解码诊断与预算、路径单参数、UTF-8 数据及日志分流、空课程、非零退出拒绝合法 JSON、非法 JSON/结构/重复 ID，以及 Python→Node→实际 SDK 的全链路假 fetch。后者只读写临时假会话，验证两次请求与文件保持；依赖缺失时会跳过，不能据此认定链路已通过。本轮完整 Python 173 项、Node 23 项及加载检查通过，无跳过，退出码 0。

**3.4.7a Node 读取验收（2026-12-02，AI 按既定分工实现）**　新增 read-courses.mjs，导出 readCourses(sessionFile, options) 与 main(args)，内部进程只接收一个会话文件路径。顺序调用 getCurrentSemester、getCourseList，输出约定的 semester_id/courses/course_id/english_name；没有额外 ensureSession 或课表查询。读取失败不输出部分 JSON，SDK 的原始响应、URL 和错误 cause 不进入诊断；失效和超时分别给简短提示。进程退出码为成功 0、执行失败 1、参数错误 2。完整记录字段校验仍由 Python validate_course_list 在进程边界承担。

课程单请求暂设 10000 毫秒，经 loadLearnClient → createLearnClient 的可选 requestTimeout 传入 SDK；未传时保留 SDK 默认值。正常两次串行请求的请求预算约 20 秒，Python 课程桥接的 30 秒整体上限已在 3.4.7b 接入并测试，覆盖启动和读取开销。开发初值可在真实网络验证后调整。

新增 8 项测试覆盖 SDK 实际字段转换、同英文名/空英文名、合法空列表、JSON 输出与日志分流、课程查询失败无部分结果、会话失效不重登、缺失学期 ID 提前停止、可配置 SDK 超时，以及真实 Node 子进程退出码。测试只用假会话与模拟 fetch，超时用 5 毫秒触发，未访问网络。完整 Python 162 项、Node 23 项及客户端加载检查通过，退出码均为 0，无跳过。

**课程校验验收（2026-12-02，用户明确委托 AI 实现）**　在 learn_data.py 增加 validate_course_list(data: object) -> None，先检查顶层与必需字段，再检查课程记录类型与字段，最后用 set 检查 ID 重复。只读取内存数据，成功返回 None，失败抛 ValueError 并指出字段或记录索引；保留额外字段与输入内容。未增加新类型类、依赖或通用校验框架，已有 normalize_homeworks 保持。

**已确定的课程输出约定（2026-12-02，用户设计与选择，AI 辅助记录）**　结构为 `{semester_id: str, courses: [{course_id: str, english_name: str}, ...]}`。用户出于英文命名偏好选择英文名；Unicode 支持不是限制。Node 将 semester.id 写为 semester_id，将课程 id、englishName 写为 course_id、english_name。course_id 保持平台原值，与现有映射的键及作业记录 course_id 相同；英文显示名不用于推导或改写本地目录。

校验范围：顶层为 dict，semester_id 是非空且非纯空白的字符串；courses 为 list，可为空。每项为 dict，必须包含非空且非纯空白的字符串 course_id，以及字符串 english_name；英文名允许为空，保留课程记录，将来展示时可用 course_id 兜底，不自动切换中文或翻译。一个列表内 course_id 不能重复，英文名可以重复。允许额外字段，保持输入不变，不检查名称与仓库目录是否相同。

AI 新增 8 项测试覆盖正常与空课程、同名不同 ID、重复 ID、缺字段和错误类型、空/空白 ID、空英文名、额外字段及输入保持，含先验证字段类型再做重复检查的边界。该文件 13 项测试及完整 Python 162 项、Node 15 项、客户端加载检查均通过，退出码 `0`。Node 网络适配和测试仍由 AI 主导，Python 展示等学习任务另按用户水平安排。课程读取走独立入口，不改变 read_node_homeworks 的作业返回约定。

输出通道沿用既有原则：成功时 stdout 输出一份 JSON 数据；失败时用 stderr 和非零退出码，不用成功的空课程列表掩盖错误。Node 课程入口已验证该行为，接下来由 Python 解析与校验。

课程读取使用单请求 10 秒、Python 进程 30 秒的预算，两次正常串行请求与进程上限均已离线验证。此预算暂不推广到尚未实现的作业详情和附件读取；那些流程的请求数需另行核对。正式 Action 仍需接入仓库外路径校验；真实凭据采集与服务端核对在入口就绪后另行安排。

**3.4.6b 验收结果（2026-12-02，AI 辅助实现）**　在 session.mjs 增加异步 loadLearnClient(sessionFile)：await readFile(sessionFile, 'utf8')、JSON.parse、createLearnClient。加载和解析失败分别返回简短 Error/SyntaxError，不附带原异常或文件内容；有效 JSON 的字段错误由已有转换函数处理，不重复校验，不修改文件或发请求。模块首行说明同步更新为支持加载。

新增 5 项测试：中文与空格路径加载返回 Promise、文件保持及显式调用探测前不请求（探测使用假 fetch）；缺失文件；目录误用；含假凭据的错误 JSON 不泄露原文；合法 JSON 中错误字段及 Cookie 复用 TypeError。测试文件在仓库外临时目录创建并清理。完整 Python 154 项、Node 15 项及 npm run check 通过，无跳过，退出码均为 `0`。本轮仅改 Node 模块、对应测试、README 和计划，未读取真实会话或执行平台请求。

**3.4.6a 验收结果（2026-12-02，AI 辅助实现）**　核对已安装 9.1.4 的 cookies、request、index 源码与 tough-cookie 6.1.0 的解析行为后，新增 node/session.mjs。公开同步函数 createLearnClient(session) 接收 cookie_header、csrf_token 两字段对象，返回 Learn2018Helper；只检查和构造内存对象。按分号拆开 Cookie 项，保留值中等号与空值；Cookie 用当前 HTTPS 主机、Path=/、Secure、HttpOnly 初始化，不恢复原请求头缺失的路径与到期元数据。重复名称拒绝，避免相同路径下被静默覆盖；控制字符、字段类型、空输入及不合适名称报 TypeError。错误不暴露输入值或附带底层 Cookie 异常。

新增 node/session-client.test.mjs 的 7 项测试：构造不请求且输入保持；模拟探测收到多 Cookie、空值、含等号值与 CSRF；无效字段；无效/重复 Cookie；重定向到子域不带导入 Cookie；降级 HTTP 不带 Secure Cookie；403 后停止且不尝试密码登录。测试均替换全局 fetch，无真实网络。完整 Node 10 项、Python 154 项及 npm run check 通过，无跳过，退出码均为 `0`。SDK 的 cookieHeader 配置仅供下载 transport 使用，本步没有将它误用为所有请求的 Cookie 注入接口，也没有另写网络传输层。

**3.4.5b 验收结果（2026-11-29）**　用户已注册 ImportSession，并增加 type=Path 的 --session-file 和 store_true 的 --overwrite；AI 按用户明确标注，仅补充 run 中的创建/替换预览。新增 5 项 CLI 测试，复用隔离仓库：帮助信息；含中文与空格的相对路径、新建/替换预览及脏工作区保持；缺参和不合适路径；真实参数解析与分派下用假输入创建/覆盖；输入错误、发布失败及中断的退出码与旧文件保留。已有 Action 预览测试同步核对操作说明。15 项导入测试、5 项 CLI 测试及完整 Python 154 项、Node 3 项均通过，无跳过，退出码均为 `0`。

程序 README 和 SKILL.md 已同步命令、覆盖授权及凭据边界。quick_validate.py 因缺少 PyYAML 未能运行，已用标准库检查 frontmatter、代码围栏和本地文件链接，未额外安装依赖。该验收只验证本地缓存，不收集真实会话、不访问网络或修改实际作业与 Git 状态。

**3.4.5a 验证结果（2026-11-29）**　用户已修正 overwrite 的关键字调用，从 common 导入 Repository，补 run 的一句话 docstring，并明确本地保存成功提示。15 项导入测试全部通过，随后完整 Python 149 项与 Node 3 项通过，无跳过，退出码均为 `0`。该轮 AI 未修改业务实现或新增测试；当时缺少的创建/替换预览已在 3.4.5b 完成。测试只用假输入和临时目录，不验证真实平台认证。

已验收的 ImportSession 参数约定及行为：

- `args.session_file` 为 `Path` 或 `None`；缺少时抛出 `HomeworkError`。`args.overwrite`、`args.apply` 为布尔值。首版要求显式指定目标，不增加默认会话目录。
- 先调用 `validate_session_path(args.session_file, repo.root)`；目标存在且未允许覆盖时，提示需要 `--overwrite` 并停止，在输入凭据前发现问题。
- 展示规范化目标和创建/替换操作。复用 `common.preview(args)`；预览不索取输入、不创建目录或文件。
- 执行时调用 `read_session_input()`，再调用 `save_session(path, session, repo.root, overwrite=args.overwrite)`；底层保留自己的校验与覆盖控制。
- 仅在保存正常返回后报告本地保存成功；不输出会话内容，也不声称平台认证成功。异常沿用已有入口处理，不增加笼统的异常捕获。

`--help` 已列出新 Action 和参数；给定仓库外路径的默认调用显示绝对路径、创建/替换操作及预览提示，不要求输入或创建目录。显式保存和失败路径已由隔离测试验证，不以真实凭据做开发测试。

**3.4.4b 验收结果（2026-11-29）**　用户将规范化结果直接赋给 path，并用于检查、建目录、临时文件及发布；AI 未改业务实现。22 项会话存储测试全部通过，含 `~` 的路径回归、JSON、600/700 权限、默认不覆盖、显式覆盖、失败及中断清理，以及发布期间目标出现的保护。完整 Python 141 项与 Node 3 项通过，无跳过，退出码均为 `0`。测试只使用假值和临时目录，未访问真实会话。模块首行“尚不保存数据”的旧说明及 save_session 的一句话 docstring 可顺手完善，属于非阻塞的文档整理。

**本步保存行为**　UTF-8 JSON；新建的直接父目录权限 700，已有目录权限不改变；临时文件使用 NamedTemporaryFile（仅创建用户可读写），最终文件继承其权限。未授权覆盖时，可先检查已有目标以便清楚报错，最终用 os.link(temp_path, path) 发布，确保写入期间出现目标也不覆盖；允许覆盖时使用 temp_path.replace(path)。finally 只清理本次创建的临时文件。写入或发布失败不报告成功，旧文件不因失败写入而被截断，不保留会话历史备份，不输出 session 内容。正常结束返回 None。

**阶段边界**　用户已选择首次验证的 JSON 方式和课程列表范围，实际操作由用户在本机完成；AI 不读取会话文件或代收令牌。该选择不扩展为作业读取、下载、初始化或提交授权。本地 JSON 权限不等于加密，不能隔离同用户程序；首次选择不意味着必须长期采用该存储方式。

**3.4.4a 验收结果（2026-11-27）**　AI 按用户要求实现 `validate_session_path(path: Path, repo_root: Path) -> Path`，先展开 `~` 并检查目标链接，再 resolve 两条路径，拒绝当前仓库范围和已存在的非普通文件，成功返回绝对路径。不创建目录、不读写文件内容。新增 12 项临时目录测试，覆盖缺失及已有外部文件、相对路径、`~`、根目录及后代、`..`、相似名称目录、父目录/仓库别名、目标链接（含断链）、目录与特殊文件，核对既有内容不变。完整 Python 131 项及 Node 3 项通过，无跳过，退出码 `0`。

**职责边界**　外部尚不存在的目标或外部已有普通文件都可以通过此路径检查；返回只表示位置与类型合适，不授予覆盖权限，后续实际写入仍须独立控制覆盖。该检查只针对所传入的 Homework 仓库范围，用于防误操作，不抵御检查后路径变化等恶意并发情形，也不替代权限或加密存储。测试仅使用临时目录与假文件。

**已验收的文件方案**　JSON 沿用输入字典的 cookie_header、csrf_token 两项字符串；保存函数由用户实现，AI 负责测试。首版导入 Action 要求显式指定仓库外路径；用户已选 ~/Library/Application Support/Homework/session.json 用于首次真实验证。文件是明文会话缓存，不保留历史备份，不改已有绑定存储模块或抽取通用框架。首次选择不意味着已经确定真实凭据的长期存储方式。

**3.4.3 验收结果**　用户自行增加 warnings.catch_warnings/simplefilter 及异常转换，AI 未改实现。新增 4 个测试方法，分别在两次输入的位置模拟真实 warning、EOF 与 Ctrl-C，并检查正常返回、判空、告警、EOF 和中断后的警告过滤设置均恢复。验证了告警发生后不会继续到模拟明文回退；HomeworkError 保留异常原因且提示不含假输入；KeyboardInterrupt 原样传播。判空与 return 放在 with 内也正确，退出时会恢复设置。完整 Python 119 项和 Node 3 项通过且无跳过，退出码 `0`；这是模拟依赖的离线验证，未在真实终端采集凭据。

**3.4.2 验收结果**　用户明确委托 AI 编写测试；新增 `test_import_session.py` 的 3 个 unittest 方法，以 patch/side_effect 提供假值，覆盖正常返回和去除首尾空白、Cookie 为空串/纯空白、CSRF token 为空串/纯空白，并断言异常信息不包含另一项假输入值。完整 Python 115 项与 Node 3 项通过，无跳过，退出码 `0`。没有修改用户函数。这些测试只验证数据处理与判空，不证明实际终端隐藏输入可用。

**后续分工**　Python 业务实现仍以用户先尝试为主；Node 网络与认证适配沿用 AI 主导的分工，先解释模块职责和关键风险。常规测试由 AI 编写运行。CLI 已接通，之后处理 Node 会话转换、文件加载与正式读取，继续核对超时预算和真实平台 ID。实际采集会话留到读取入口就绪后，Agent 不读取真实 Cookie 或令牌内容。

**用户已提供的范围**　Chrome；首轮验证“代数-1”（本地目录为 `Algebra-1`）。“物理-1”有尚未下载的作业，保留为后续新增识别及阶段四附件下载的实际案例，不自动扩大为本轮下载、建作业或提交授权。

本小步重点是把离线测试与真实服务端核对分开，以及凭据存放和使用的边界。已实现模块不因准备真实验证而自动重构，工程分工继续按用户先实践、Node 适配与测试由 AI 承担的既定约定执行。

### 3.4 已核对的会话接口与候选流程

AI 核对已安装 9.1.4 的 request/auth/cookies 源码与对应版本 README。`CookieJar.fromJSON` 可以恢复库自身保存的 Cookie jar，`setCSRFToken` 设置对应令牌，`ensureSession` 发起探测请求。Cookie jar 和浏览器 Cookie 导出不是同一格式，Node 不会自动继承浏览器会话；尚未验证具体浏览器导出及本账号可用性。

新增 `node/session.test.mjs`，用假数据并替换全局 fetch，验证三项行为：恢复 Cookie 和令牌后探测时两者均正确传出；服务端模拟 403 时返回 `NOT_LOGGED_IN` 且不进行密码登录；缺少令牌时返回 `NO_CREDENTIAL`，不把仅有 Cookie 当作可恢复会话。`npm --prefix tools/homework/node test` 的 3 项测试通过，无跳过，退出码 `0`。这些是客户端接口行为验证，不是服务器认证验证，也未新增生产环境会话加载代码。

**真实接入方向，尚未验证**　用户已选本机 JSON，将在官方网页手工登录并在本机准备会话。ImportSession、ReadCourses 与跨进程链路已离线验收；真实会话恢复尚未验证。初期不保存密码或配置 CredentialProvider，会话过期停止并要求重新人工认证；Node 错误只输出可识别的失败原因，不打印完整响应、Cookie 或 URL 查询串。用户尚未反馈真实结果，AI 未采集会话或访问平台。

已核对 [Chrome Network 官方说明](https://developer.chrome.com/docs/devtools/network/reference/#view-http-headers)：单条请求的 Headers 显示 Request Headers，Payload 显示可解码的查询参数。候选交接方式为手工获取成功的网络学堂请求中的 Cookie 与 `_csrf`，通过本地隐藏输入交给工具，在 Node 内构造 Cookie jar；不要求用户直接生成 tough-cookie 序列化数据。此方法仍需实际页面核对。Chrome 默认的脱敏 HAR 会省略 Cookie，不能误当作已包含认证数据；不以导出整份浏览记录作为本步前提。

**正式读取前需处理**　课程链路的单请求 10 秒、进程 30 秒及公开 Action 路径校验已验证；真实会话准备和服务端核对仍未完成。其他客户端调用仍保留 SDK 默认行为。正式作业读取只核对一门课程，读失败不保存新快照，继续复用已有字段转换、比较及绑定规则。

### 已验收的程序与 Skill 分离

程序、测试、Node 依赖和 README 迁至 `tools/homework/`。移动前后校验 1550 份文件内容一致，随后只修改默认根目录层级、合并提交信息中的程序名称、迁移回归测试和手册路径；已有用户实现保持。Skill 精简为调用与安全规则，保留原件保存、完成作业授权及分支清理约定；Importer 的编译命令、VS Code Task、AGENTS、根 README 和计划同步更新。

完整 112 项测试通过，无跳过，退出码 `0`；其中新增一项验证程序可在没有 Skill 的隔离仓库中从外部目录调用。迁移后的 Node 加载检查、从临时目录运行真实 checkout 的只读 Status、VS Code Task 配置中的实际命令与 Node 依赖忽略规则均通过；没有打开 VS Code 界面执行 Task。保留已有 PDF 和其他用户改动，未提交、推送、合并、删除或切换真实仓库分支。文档与 Skill 的格式及链接检查结果见本轮最近记录。

### 3.3 已验收的客户端依赖准备

2026-11-23，AI 核对已调查 commit 的 `package.json`、README 和 Cookie 配置接口，建立独立目录 `tools/homework/node/`。直接依赖固定为 npm 官方仓库的 `@robertying/thu-learn-lib@9.1.4`，使用本机 Node v26.13.1、npm 11.20.0，生成 `package-lock.json`，共安装 32 个依赖包；`node_modules` 由局部 `.gitignore` 忽略。安装使用 `--ignore-scripts --no-audit --no-fund`，未执行依赖安装脚本或改动全局软件配置。

`check-client.mjs` 导入 `Learn2018Helper` 和 `cookieJarConfig`，创建空会话对象并检查 `getCurrentSemester`、`getCourseList`、`getHomeworkList` 存在。`npm run check` 和 `npm ls --depth=0` 均通过，退出码 `0`；实际安装包的名称、版本和仓库字段与预期一致。检查脚本只输出诊断文本，不提供作业列表，也不交给 Python 桥接函数调用；正式读取脚本尚未编写。

在全新临时目录复制配置、锁文件和检查脚本，使用本地缓存执行 `npm ci --offline --ignore-scripts --no-audit --no-fund`，32 个包成功重建，随后加载检查通过，退出码均为 `0`。完整 Python 回归 111 项通过，无跳过，退出码 `0`；文档本地链接、代码围栏和 `git diff --check` 通过。安装提示间接依赖 `whatwg-encoding@3.1.1` 已弃用，当前未因此修改上游依赖树；本次没有执行依赖漏洞审计。库加载成功仅证明本地依赖可用，不证明真实认证、网络接口或列表完整性。

### 3.3 已验收的模拟进程链路

AI 新增 `scripts/learn_bridge.py`，公开函数为 `read_node_homeworks(course_id: str, script_path: Union[str, Path]) -> list[Assignment]`。调用 `node <script_path> <course_id>`，参数通过列表传递，不拼接 shell 命令；分别捕获 UTF-8 标准输出与标准错误，超时为 30 秒。JSON 必须是列表，记录中的 `baseId`、`title`、`deadline` 必须为字符串；校验后调用用户原有 `normalize_homeworks`，未改写转换函数。

本步 Node 脚本位于 `tests/fixtures/mock_learn.mjs`，仅输出假数据和模拟诊断；不需要 npm 依赖。现有 `common.command` 合并标准错误与标准输出，不适合直接解析 JSON，因此此处独立捕获两条流。启动、超时、非零退出或格式错误均报错，不降级为空列表；原始诊断不自动显示。合法空列表仍有效，重复身份复用已有检查。

`test_learn_bridge.py` 的 10 项测试已通过：真实 Node 进程处理中文和空格路径、课程 ID 单参数传递、日志分流、空列表、非零退出，即使其输出是合法 JSON 也拒绝；同时验证无效 JSON、字段缺失或类型错误、重复身份及非 UTF-8。启动失败通过隔离 PATH 验证，超时通过模拟 `TimeoutExpired` 验证，未为测试真实等待 30 秒。缺少 Node 时真实通信测试会跳过，不能据此认定本步通过。

完整回归 111 项测试通过，无跳过，退出码 `0`；README 的调用示例也实际输出了转换后的四字段记录，退出码 `0`。尚未调用客户端的网络接口、认证或获取课程，也没有保存快照或新增 Action。列表完整性、真实身份与时间格式仍须在 3.4 核对。

### 3.2 已验收的字段转换

**已有实现**　下表所列字段映射已实现在 `scripts/learn_data.py` 的纯函数 `normalize_homeworks(course_id: str, homeworks: list[LearnHomework]) -> list[Assignment]` 中。用户选择以三字段 `LearnHomework(TypedDict)` 描述外部最小输入结构，内部继续复用 `Assignment`，没有另建类型模块。此步输入的 `course_id`、`baseId`、`title`、`deadline` 约定为字符串。

| 内部字段 | 来源 |
|---|---|
| `course_id` | 函数参数 `course_id` |
| `assignment_id` | 输入记录的 `baseId` |
| `title` | 输入记录的 `title` |
| `due_at` | 输入记录的 `deadline`，此步保留字符串 |

保留顺序，构造新记录，不修改输入；空列表返回空列表。重复身份复用 `validate_assignment_ids` 检查，不另写去重算法；仅用三字段 TypedDict 描述必要输入，不增加通用校验框架。`baseId` 的映射以已核对源码为当前约定，真实课程验证时再确认；`id` 是不同的学生作业记录身份，不填入 `assignment_id`。一行 docstring 即可。

**验收结果**　AI 新增 `test_learn_data.py`，5 项测试覆盖四字段转换（取 `baseId` 而非学生记录 `id`，忽略无关字段）、空列表、同名不同身份的顺序、输入保持及结果记录独立，以及重复 `baseId` 即使学生记录 ID 不同也报错。完整 101 项测试通过，退出码 `0`；未改用户实现或 docstring。措辞建议属于可选整理，不阻塞下一步。

函数按约定的有效记录输入工作；TypedDict 不提供运行时字段校验。3.3 的进程边界已在 `learn_bridge.py` 中检查列表、记录和三项字符串字段，保留转换函数的简单职责，不增加通用校验框架。学期作用范围、列表完整性、原始身份和时间格式在真实读取阶段核对，不会只因库返回了列表就把它当成完整快照保存。

**2.7 验收记录（2026-11-23，AI 辅助实现）**　按用户要求，将演练简化为现有 `HomeworkTests` 中的一个 `test_offline_assignment_workflow`，复用临时仓库、`write_json` 和真实 CLI 调用，不改生产代码。验收条件与结果如下：

1. 旧快照只有 A，新快照修改 A 的截止时间并新增 B：输出 A 更新、B 新增，显示课程建议及 A 的原绑定。
2. 预览 B 的绑定：原文件不变，备份未创建；显式执行后新增 B 的关系，保留 A，并备份旧列表。
3. 使用同一对快照再次比较：B 仍归为新增，同时显示刚保存的本地位置，验证变化识别和绑定状态相互独立。
4. 后续快照暂时缺少 B：不输出删除操作，绑定文件保持完整；再次用含 B 的快照执行相同绑定，无需修改，备份也不变。
5. 输入快照、课程映射、本地作业源文件、Git 引用和状态均保持不变。

该测试单独运行通过；完整 96 项测试通过，退出码均为 `0`。这是本地离线范围的自动化验收，没有进行真实平台试用，也不新增登录、下载或提交能力。这里 `unittest` 是测试工具，集成测试描述测试范围，验收条件来自上述业务预期；不因工具名含 unit 就把测试限制在单个函数。

单独重跑本场景：

```sh
python3 -B -m unittest discover -s tools/homework/tests \
  -p test_homework.py -k offline_assignment_workflow -v
```

### 2.6 已验收的行为与边界

- `BindAssignment` 要求显式提供快照、两个平台 ID、本地课程和编号，以及已有绑定文件；目录和同名 `.tex` 必须存在。
- 默认仅预览，展示操作、目标、备份路径及覆盖旧备份的提示。`--apply` 是明确的执行选择，不缓存上次预览的绑定列表；每次调用重新读取并校验输入。
- 只有实际新增时才调用 `backup_bindings`，然后调用 `save_bindings`。相同关系重复执行不写入；冲突拒绝自动改绑，不创建课程、作业或分支。
- 备份采用单份固定路径：`bindings.json.bak`，覆盖上一次备份，内容是保存新绑定前的原文件。不增加历史轮换、自动清理或自动回滚。
- 备份失败停止保存；保存失败返回错误，不报告成功，已复制的备份保留。单份备份只提供上一版恢复；恢复由人核对后显式操作，已经在临时数据上验证，不加入恢复命令。
- 首次使用时由用户明确准备 `[]` 绑定文件，缺失仍报错。路径相对终端工作目录解析，存储优先放在仓库外；暂不增加默认状态目录、并发写入或断电恢复机制。
- 简单保留展示与执行各自的相等判断，不为此重构。覆盖提示由 AI 移到预览，用户实现的读取、校验与写入顺序保持原样。

```sh
python3 tools/homework/scripts/homework.py BindAssignment \
  --current snapshot.json \
  --course-id course_1 --assignment-id hw_1 \
  --course Algebra-1 --number 7 \
  --bindings /path/to/bindings.json
```

确认预览后，使用相同目标参数加 `--apply` 执行；示例编号仅作说明，须按实际目标核对。

**最近记录：2026-12-03**　用户明确委托 AI 确定合理方案并分配实践任务。已确定扩展 ReadHomeworks 的可选 --output，取消独立 ExportAssignments；明确查询/预览/执行及覆盖规则，保留两种既有登录源，不将快照路径套用凭据的强制仓库外限制。用户负责入口和 Action 两文件的参数/编排，AI 随后负责审查、测试、手册及 Skill。本轮只更新计划，未代写程序、运行测试、访问真实账号/钥匙串、修改作业内容或执行 Git 写操作。

2026-11-29 的 Skill 更新中，quick_validate.py 因缺少 PyYAML 未能运行；当时已用标准库核对 frontmatter、代码围栏和本地链接，未额外安装依赖。本轮没有修改 Skill。

**本阶段暂缓**　扩大类型体系、批量重构旧 Action、完整 GUI、插件开发、超出已确认范围的真实账号访问、附件下载、自动初始化与提交。阶段 3–6 保留上述路线，具体客户端、接口和依赖在进入对应小任务时重新核实。
