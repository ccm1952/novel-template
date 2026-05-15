# character-trajectory.branches 提示

为单个角色填充 `modules.trajectory`。

## 任务

1. mainLine：基于 arc 的轨迹做一份"主线摘要"+ 3-6 个里程碑；
2. branches：列 1-3 条备选分支：
   - divergencePoint 指向 outline.node 或 arc.turningPoint；
   - endStateSketch 与主线 toState 明显不同；
   - probability 在 0-1，越小越不可能；
   - triggers 至少 1 条具体的剧情触发条件。

## 约束

- 不要让 branches 的 endStateSketch 互相重复；
- 不要让 branches 与 brief.constraints.mustAvoid 冲突；
- branches 仅作"备选"，不要写得过详。

## 输出

仅输出 `modules.trajectory` 对象。
