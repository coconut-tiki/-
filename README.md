# Perovskite Solar Cell Tools

这个仓库用于管理钙钛矿太阳能电池数据清洗和绘图工具。

## Version 1.0

1.0 版本包含两个核心脚本：

- `plot_all.py`: JV、BOX、EQE 等数据的综合绘图工作流。
- `data_cleaner.py`: 太阳能电池实验数据清洗工作流。

## Version 2.0

2.0 版本修复了 JV 和 EQE 数据清洗时按 `name` 排序的问题，并同步调整绘图标签顺序。

## Version 3.0

3.0 版本增加了 JV 清洗后的通道与名称对应摘要，并完善了绘图分组、配色和实验配置。

其余本地分析输出目录和缓存文件已通过 `.gitignore` 排除。
