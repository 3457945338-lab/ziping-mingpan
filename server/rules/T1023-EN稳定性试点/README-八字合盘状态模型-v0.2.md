# T1023 Stability · 八字合盘状态模型 v0.2

状态：样板待审，不扩其他维度。

## 文件

- 架构规格：`docs/透视镜/Stability八字合盘状态模型-v0.2-20261105.md`
- 蒸馏规则：`server/rules/T1023-EN稳定性试点/rules-bazi-state-v0.2.json`
- 生成器：`tools/透视镜qa/build_stability_bazi_state_v2.py`
- 产出：`server/rules/T1023-EN稳定性试点/_产出-八字状态模型v0.2/`

## 实现方式

生成器先处理全部 13 男 × 13 女 = 169 对，不按 pid 写结论分支。每对都计算：

- 双方日主、旺衰和扶抑方向；
- 十神透藏与加权证据；
- 病机、喜用、次喜用、忌神；
- 单盘合会刑冲害、天干五合和四库同见；
- 跨盘天干五合、六合、三合、半合、三会、冲、刑、害、破、四库同见；
- 喜用同气、相生供给、忌神直克、忌神同党和喜用互制；
- `supported / mixed / pressured / conflicted / unresolved` 五类裁决。

样例不是手选。程序按结构覆盖增益从 169 对中自动抽取 3 对，再生成中英各一份。

## 规则边界

第一批只编译 9 条可稳定机器化的 reference 级扶抑规则；另 58 条有条件的 reference 规则和 113 条空壳/未决原料明确保留为未覆盖。报告中不得把未覆盖项补猜成结论。

## 运行

```powershell
& "C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe" `
  -X utf8 "tools/透视镜qa/build_stability_bazi_state_v2.py" `
  --out "D:\agent-tools\Codex交付\EN-02-Stability八字合盘状态模型-v0.2-20261105\run"
```

## 验收

- 169 对全部计算；
- 169 对状态签名彼此不同；
- 自动抽 3 对，输出 6 篇；
- 每对双方均有日主、强弱、喜用、忌神；
- 英文绝对词、中文绝对断语、正文规则编号均为 0；
- 同一输入双跑逐字节一致；
- PR #20/#21 不合、不扩、不合并。
