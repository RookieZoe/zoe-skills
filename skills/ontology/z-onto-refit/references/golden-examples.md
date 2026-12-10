# 正反标尺

示例只示范形式和硬度。里面的路径、函数名、提交哈希、测试数量都是为演示编的；正在改造的项目恰好也是图书馆借阅时，内容一律从它的文件和命令输出里来，不沿用这里的。

## 标尺 1：执行记录

- ❌ 已完成状态机重构，所有写入点均已迁移，测试全部通过。
  错在哪：没有位置、没有命令输出，读者没法复核，换个会话也接不上。
- ✅

```markdown
### M1：把 Loan.status 的 6 处写入收进一个流转函数
- 分支与基线提交：refit/m1，基线 8c1d2e4
- 测试基线：`pytest -q` → 41 passed
- 完成判据基线：`grep -rn "\.status = " app | grep -v "app/domain/loan_flow.py" | wc -l` → 6
- 状态：进行中，下一步：改 app/admin/fix.py:12

| 步骤 | 位置 | 做了什么 | 测试结果（汇总行） | 提交 |
| --- | --- | --- | --- | --- |
| 1 验收用例 | tests/test_loan_flow.py | 新增 V1–V5，V2 跳过（待校准） | 41 passed, 3 failed, 1 skipped | a11f0b3 |
| 2 集中位置 | app/domain/loan_flow.py | 新增 `transition()` 和流转表 | 44 passed, 1 skipped | 5e7c9d0 |
| 3 旧写入点 1/6 | app/api/loans.py:88 | 改成 `transition(loan, "return", "RETURNED")` | 44 passed, 1 skipped | 0b4a6f1 |
| 3 旧写入点 2/6 | app/jobs/overdue.py:31 | 改成 `transition(loan, "mark_overdue", "OVERDUE")`；`test_overdue_job_marks_all` 原来断言已归还的也被标逾期，改成断言被拒绝（D1） | 44 passed, 1 skipped | 9d2e3c7 |

未落地：

| 规则 | 原因 | 该问谁 |
| --- | --- | --- |
| R5 `loan.unpaid_fine == 0` | 待校准；代码里现在没有这个判定，没有加 | 馆长 |
```

## 标尺 2：规则旁的注释

- ❌ `if fine > 30:  # 业务规则`
- ✅

```python
# R4：逾期罚金上限。来源 app/jobs/overdue.py:44 原有判定（A·用户材料）
MAX_OVERDUE_FINE = 30
```

## 标尺 3：遇到规格里没有的流转

- ❌ 发现 `LOST → ACTIVE` 被拒绝导致测试失败，已在流转表里补上这条流转，测试恢复通过。
  错在哪：该不该允许是业务上的事，这里替用户决定了，规格和代码也分了叉。
- ✅ 停下并问：「改到 `app/admin/fix.py:12` 后，`test_admin_restores_lost_loan` 失败：`LOST` 到 `ACTIVE` 这条流转规格的流转表里没有，现在被拒绝了。它该允许吗？」用户回答「该允许，读者找回书的时候用」之后：先在体检书 M1 的流转表里加这一行（evidence 写 `B·口述` 或 `A·拍板人确认`）并记一行更新记录，再改代码里的流转表。
