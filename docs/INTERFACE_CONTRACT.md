# 统一模型调用接口契约（Round 1 冻结）

- 状态：Round 1 交付，第二轮前后端集成的依据
- 代码实现：`src/common/contract.py`（唯一权威定义，本文档为其说明）
- EEG 适配器：`src/eeg/predict.py`
- 语音适配器：`src/voice/adapter.py`（见语音模块状态文档）

## 1. 设计原则

1. **两个模块严格独立**：语音与 EEG 分别调用、分别返回，互不作为输入。
2. **禁止分数融合**：两个 `model_score` 不得相加、平均、加权，不得生成任何"综合患病概率"。
3. **标签空间不同且不得混用**：
   - 语音：`PT` / `HC`（Androids 混合患者组 vs 健康对照），**不是**单相 MDD 分类器。
   - EEG：`archive_MDD` / `archive_HC`（NEMAR nm000114 数据集**档案标签**），**不是**临床诊断。
4. **分数不是概率**：`model_score` 是研究用模型输出，必须通过 `score_description` 说明方向与含义。
5. **失败即失败**：失败结果不得携带 `predicted_label` / `model_score` / `visualization`，不得用假数据补齐。
6. **所有可视化数据必须来自本次调用的真实信号**，不得使用静态图片或预先算好的数组。
7. 结构仅为 JSON 兼容的 `dict`，第二轮可直接由 FastAPI 返回，无需转换层。

## 2. 顶层字段（两个模块共用）

| 字段 | 类型 | 成功时必填 | 说明 |
|---|---|---|---|
| `module` | `"voice"` \| `"eeg"` | 是 | 模块标识 |
| `status` | `"success"` \| `"failed"` | 是 | 运行状态 |
| `sample_id` | string | 是 | 样本 ID，例如 `EEG-01`、`VOICE-01` |
| `predicted_label` | string \| null | 是 | 语音 `PT`/`HC`；EEG `archive_MDD`/`archive_HC`；失败时为 `null` |
| `model_score` | number \| null | 是 | 模型输出分数；失败时为 `null` |
| `score_description` | string | 是 | 分数含义与方向，必须说明"不是患病概率" |
| `score_range` | `[number, number]` | 否 | 分数的典型取值范围 |
| `score_direction` | string | 否 | 例如 `positive -> archive_MDD` |
| `quality` | object | 是 | 样本质量信息，见下 |
| `visualization` | object | 是 | 绘图数据，见下 |
| `source_note` | string | 是 | 数据来源与方法说明（中文，可直接展示） |
| `error` | object | 失败时必填 | `{"code": "...", "message": "..."}` |

## 3. 语音模块专有结构

`quality`：

```json
{
  "status": "ok",
  "duration_sec": 6.2,
  "sample_rate": 44100,
  "channels": 1,
  "bit_depth": 16,
  "rms_dbfs": -27.4,
  "peak_dbfs": -6.1,
  "clipping_ratio": 0.0,
  "notes": []
}
```

`visualization`：

```json
{
  "waveform": {
    "sample_rate_hz": 44100,
    "times_sec": [0.0, 0.01, "..."],
    "amplitude": [0.0, 0.031, "..."]
  },
  "spectrogram": {
    "freqs_hz": [0, 100, "..."],
    "times_sec": [0.0, 0.02, "..."],
    "power_db": [[...], ["..."]]
  }
}
```

- 波形与频谱由适配层直接从同一 WAV 计算，**不得冒充模型特征解释**。
- 模型分数语义由原始 Androids V2 代码决定（0–100，未校准，不是患病概率）。

## 4. EEG 模块专有结构

`quality`：

```json
{
  "status": "ok",
  "sfreq_hz": 256.0,
  "duration_sec": 300.0,
  "n_channels_total": 21,
  "n_signal_channels": 20,
  "n_scalp_channels_used": 19,
  "usable_channels": ["Fp1", "F3", "..."],
  "excluded_channels": [],
  "n_epochs_total": 150,
  "n_epochs_clean": 150,
  "artifact_fraction": 0.0,
  "epoch_sec": 2.0,
  "imputed_channels": [],
  "reject_rules": {"abs_uv": 150.0, "ptp_uv": 250.0}
}
```

`visualization`：

```json
{
  "waveform": {
    "sfreq_hz": 256.0,
    "display_sfreq_hz": 25.6,
    "start_sec": 0.0,
    "window_sec": 10.0,
    "unit": "uV (band-passed 1-45 Hz)",
    "channel_order": ["Fp1", "F3", "..."],
    "times_sec": [0.0, 0.039, "..."],
    "channels": {"Fp1": [0.1, -0.2, "..."]}
  },
  "band_powers": {
    "bands": ["delta", "theta", "alpha", "beta"],
    "band_ranges_hz": {"delta": [1, 4], "theta": [4, 8], "alpha": [8, 13], "beta": [13, 30]},
    "total_band_hz": [1, 45],
    "normalization": "relative power = band power / total power (1-45 Hz) per channel",
    "unit": "relative power (dimensionless)",
    "channel_order": ["Fp1", "F3", "..."],
    "channel_relative_power": {"Fp1": [0.31, 0.21, 0.28, 0.19], "...": []},
    "global_relative_power": {"delta": 0.28, "theta": 0.18, "alpha": 0.32, "beta": 0.22},
    "global_absolute_power_uv2": {"delta": 0.0, "theta": 0.0, "alpha": 0.0, "beta": 0.0}
  }
}
```

- `waveform` 为 19 个 10-20 头皮导联、10 秒真实滤波信号（抽取到约 256 点/导联用于绘图）。
- `band_powers.channel_relative_power` 为 19 导联 × 4 频段，与模型输入特征一致。
- `n_channels_total` 含 EDF 注释通道（原始 20 信号通道文件为 21，22 信号通道文件为 23）；`n_signal_channels` 为 EDF 中的信号通道数；`n_scalp_channels_used` 为实际进入模型的头皮导联数（正常为 19）。
- `score_range` 只是**展示参考范围**；Logistic Regression 的决策分数本身无硬边界（本项目测试集实测最大 +5.20，故取 `[-6, 6]`）。

## 5. 失败结果与错误码

失败时返回：

```json
{
  "module": "eeg",
  "status": "failed",
  "sample_id": "EEG-02",
  "predicted_label": null,
  "model_score": null,
  "score_description": "",
  "quality": {},
  "visualization": {},
  "source_note": "...",
  "error": {"code": "SIGNAL_UNUSABLE", "message": "EEG 信号质量不足：..."}
}
```

已约定错误码：

| 模块 | code | 含义 |
|---|---|---|
| eeg | `FILE_NOT_FOUND` | EDF 文件不存在 |
| eeg | `PREPROCESS_FAILED` | EDF 解析或预处理失败 |
| eeg | `SIGNAL_UNUSABLE` | 有效 epoch 数量不足 |
| eeg | `MODEL_MISSING` | 模型文件缺失 |
| eeg | `FEATURE_MISMATCH` | 特征维度与模型不一致 |
| eeg | `MODEL_CLASSES_UNEXPECTED` | 模型类别顺序异常 |
| eeg | `SAMPLE_NOT_FOUND` | 未知演示样本 ID |
| voice | `MODEL_MISSING` | 语音模型文件缺失 |
| voice | `DEP_MISSING` | 依赖未安装 |
| voice | `AUDIO_INVALID` | WAV 无法解析或格式不符 |
| voice | `TOO_SHORT` | 时长不足 5 秒 |
| voice | `QUALITY_REJECTED` | 音量过低/削波被原模型拒绝 |
| voice | `SAMPLE_NOT_FOUND` | 未知演示样本 ID |

## 6. 校验与测试

- `src.common.contract.validate_result(result)` 返回违规列表，空列表表示通过。
- 单元测试：`python -m unittest discover -s tests -v`
- 单样本真实推理：

```bat
python -m scripts.eeg.predict_one --list
python -m scripts.eeg.predict_one --sample EEG-01
```

## 7. 第二轮集成方式（不在本轮实现）

后端只需提供两个薄封装，各自返回上述契约：

```python
# 伪代码，第二轮落地
@app.post("/api/analyze")
def analyze(payload: {"voice_sample_id": str, "eeg_sample_id": str}):
    voice = voice_adapter.predict_demo_sample(payload["voice_sample_id"])
    eeg = eeg_adapter.predict_demo_sample(payload["eeg_sample_id"])
    return {"voice": voice, "eeg": eeg}   # 并列返回，不做任何融合
```

前端分别渲染 `voice` 与 `eeg` 两个卡片；任一 `status == "failed"` 时只提示该模块失败，不影响另一模块的展示。

## 8. Round 5 解释字段（additive）

成功模块结果可额外包含 `explanation` 字典（语音 21 维 / EEG 76 维）：
`available`、`method`、`model`（pipeline/维度/类别映射/decision/一致性误差）、
`features`（原始值、训练集均值/尺度、z、贡献）、`top_positive`、`top_negative`；
EEG 另含 `band_contributions` 与 `channel_contributions`。

- 该字段为 additive：既有字段、预测结果、分数与阈值不变；`validate_result` 不要求该字段。
- 失败模块不含 `explanation`；解释不可用时为 `{available: false, reason: ...}`。
- 解释是线性模型系数×标准化值的分解，不是因果或临床证据。
