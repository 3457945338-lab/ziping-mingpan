# T1023 Stability · 八字合盘状态模型 v0.2.1

状态：结论层修订版，待审。不扩其他维度。

## 规格

- 核心状态模型：`docs/透视镜/Stability八字合盘状态模型-v0.2-20261105.md`
- 结论层补充：`docs/透视镜/Stability八字报告结论层-v0.2.1-20261105.md`
- 蒸馏规则：`server/rules/T1023-EN稳定性试点/rules-bazi-state-v0.2.json`
- 生成器：`tools/透视镜qa/build_stability_bazi_state_v2.py`
- 产出：`server/rules/T1023-EN稳定性试点/_产出-八字状态模型v0.2.1/`

## v0.2.1 改动

报告开头先给普通人阅读的五段结论：

1. 双方性格属性；
2. 关系走向与支撑/拖累；
3. 关系优点；
4. 缺点和风险；
5. 可回指具体结构的注意事项。

十神证据、合会刑冲害、四库、规则来源统一后置到核验区。

## 运行

```powershell
& "C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe" `
  -X utf8 "tools/透视镜qa/build_stability_bazi_state_v2.py" `
  --out "D:\agent-tools\Codex交付\EN-02-Stability八字合盘状态模型-v0.2.1-20261105\run"
```
