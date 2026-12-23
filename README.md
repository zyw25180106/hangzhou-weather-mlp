# 杭州 2027-01-15 15:00 天气预测（MLP）

《人工智能导论》第六章“深度学习与神经网络”实验。使用 rp5.ru 杭州机场站（WMO 58457）2005—2026 年的历史地面观测，手写 NumPy MLP，预测 **2027-01-15 15:00（UTC+8）** 的气温与相对湿度，并按课程网站的 **2026 年回测**口径另做短时效验证。

## 结果摘要

| 口径 | 目标 | 结果 |
|---|---|---|
| 正式预测（长时效，24 天） | 2027-01-15 15:00 | **8.9°C，相对湿度 52%** |
| 课程网站回测（短时效，1 天） | 2026-01-15 15:00 | 稳健预测 **19.1°C / 32.3%**（实测 19.7°C / 30.3%） |

长时效模型的留一年（LOYO）气温 MAE 为 4.8°C，未超过气候平均；在 24 天时效下该预测的参考价值有限。详细讨论、误差分析和图表见报告。

## 数据

- 站点：杭州机场（WMO 58457，30.23°N / 120.43°E，UTC+8）
- 来源：Reliable Prognosis / rp5.ru（实验期间主站下载接口不稳定，使用镜像 `ru8.rp5.ru` 的 30 天归档页）
- 抓取：43 个 30 天页面，解析后 8,657 行观测，时间 2005-11-21 至 2026-12-21
- 目标时刻 15:00 由 14/17 时插值；4 次/天年份用 14/20 时插值
- 气候指数：NOAA CPC 的 ONI 与 AO

`raw/` 目录下的原始 HTML、缓存不纳入版本管理。复现时先运行：

```bash
node pipeline/fetch_ru8_pages.js 2005-12-21 2006-01-31 ... 2026-12-21
```

完整抓取与训练流程见 `pipeline/` 脚本和报告附录 B。

## 方法

- **MLP-A**：449 个 1 月日样本，19 个特征，32→16→2 隐藏层，300 轮，20 个随机种子
- **MLP-B**：18 个年份的 1 月 15 日样本，11 个特征，16 隐藏单元，200 轮，20 个随机种子
- **集成**：按 15 个共同年份的 LOYO 结果加权（气温 0.8 A + 0.2 B；湿度 0.2 A + 0.8 B）
- **短时效**：前 7 天 14 维输入；直接 7 天 MLP 与“持续性残差”MLP 两种
- 验证：leave-one-year-out（按年份留一），标准化只在训练折内拟合
- 实现：纯 NumPy 手写 MLP（无 PyTorch / scikit-learn）

## 文件结构

```text
pipeline/
  fetch_ru8_pages.js      抓取 rp5 镜像 30 天归档页
  parse_ru8.py            解析归档页
  build_model_data.py     特征构造 + 2027 输入
  ensemble.py             两个 MLP 的 LOYO、集成与预测
  short_lead.py           直接 7 天模型 + 2026 回测
  short_lead_residual.py  残差模型 + 2026 回测
  make_charts.py          训练曲线、LOYO 图、MAE 对比图
  train_mlp.py/train_annual.py/train_final.py  探索性训练记录
data/                     处理后特征与短时效结果
results/                  LOYO 与最终预测 JSON、训练历史
docs/figures/             报告插图
report/                   实验报告 DOCX / PDF 与生成脚本
```

## 报告

- [实验报告-郑逸雯-25180106.docx](report/实验报告-郑逸雯-25180106.docx)
- [实验报告-郑逸雯-25180106.pdf](report/实验报告-郑逸雯-25180106.pdf)

报告同时说明日期口径：当前日期为 2026-12-23，正式目标取下一个 1 月 15 日（2027）；课程网站页面和 `weather.py` 写的是 2026-01-15，因此另做 2026 回测。若老师按 2026 口径评分，请使用 19.1°C 的回测结果；若按 2027 评分，请使用 8.9°C 的正式预测。

## 数据与资料

- rp5.ru 杭州机场归档：<https://rp5.ru/Weather_archive_in_Hangzhou_(airport)>
- 课程网站第六章：<https://relumeow.top/AIIntroduceCourse/ch6-dl/index.html#mlp>
- 工作台：<https://relumeow.top/AIIntroduceCourse/ch6-dl/playground.html>
- NOAA ONI / AO、Open-Meteo Seasonal API、中国天气网 90 天趋势等外部参考仅用于结果讨论，详见报告参考文献。

数据版权归 Reliable Prognosis（rp5.ru）等原始提供方；本仓库仅用于课程实验。
