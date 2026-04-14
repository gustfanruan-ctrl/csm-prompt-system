# Tool Result Contract

用于统一自定义工具的兜底与错误处理字段，目标是让大模型专注业务判断，工具负责状态约束、失败分流和稳定提示。

## 标准字段
- `status`：工具主状态。
- `message`：工具的主说明。
- `error_code`：稳定错误码；成功时为 `null`。
- `retryable`：是否允许修正后重试。
- `fallback_action`：推荐的下一步动作，如 `continue` / `ask_user_confirmation` / `continue_without_archive` / `wait_for_human_verification`。
- `user_message_template`：面向最终回复的稳定提示模板。

## 使用原则
1. 工具先返回结构化状态，再由 Skill 决定如何向用户解释。
2. 对同一类失败，优先复用同一 `error_code` 和 `fallback_action`，避免模型临场发挥。
3. 当工具已给出 `fallback_action` 时，Skill 不再自行发明分流逻辑。
4. 工具错误提示应覆盖：可否继续、是否可重试、是否需要人工确认。
