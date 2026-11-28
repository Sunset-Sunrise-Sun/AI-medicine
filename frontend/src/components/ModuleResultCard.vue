<template>
  <article class="result-card" :data-test="`result-card-${moduleType}`">
    <div class="card-head">
      <h3>{{ title }}</h3>
      <span class="tag" :class="success ? 'ready' : 'not-ready'">
        {{ success ? '分析完成' : '暂未就绪' }}
      </span>
    </div>

    <template v-if="success">
      <div class="predicted" data-test="predicted-label">{{ predictedText }}</div>
      <div class="score-label">{{ scoreLabel }}</div>
      <div class="score" data-test="model-score">{{ formattedScore }}</div>
      <table class="kv">
        <tbody>
          <tr v-for="row in qualityRows" :key="row.label">
            <td>{{ row.label }}</td>
            <td>{{ row.value }}</td>
          </tr>
        </tbody>
      </table>
      <p class="note">{{ cardNote }}</p>
    </template>

    <template v-else>
      <p class="muted" data-test="module-unavailable">{{ failedText }}</p>
      <p v-if="failedDetail" class="note">{{ failedDetail }}</p>
    </template>
  </article>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  title: { type: String, required: true },
  moduleType: { type: String, required: true }, // 'voice' | 'eeg'
  result: { type: Object, required: true },
})

const success = computed(() => props.result?.status === 'success')

const predictedText = computed(() => {
  const label = props.result?.predicted_label
  if (props.moduleType === 'eeg') {
    if (label === 'archive_MDD') return 'MDD（数据集档案标签）'
    if (label === 'archive_HC') return 'HC（数据集档案标签）'
    return '未分类'
  }
  if (label === 'PT') return 'PT（混合患者组）'
  if (label === 'HC') return 'HC（健康对照）'
  return '未分类'
})

const scoreLabel = computed(() =>
  props.moduleType === 'eeg'
    ? '模型决策分数（logit，正负号决定类别）'
    : '模型输出分数（0–100，未校准）',
)

const formattedScore = computed(() => {
  const value = props.result?.model_score
  if (typeof value !== 'number') return '—'
  return props.moduleType === 'eeg' ? value.toFixed(3) : value.toFixed(1)
})

const qualityRows = computed(() => {
  const q = props.result?.quality ?? {}
  if (props.moduleType === 'eeg') {
    return [
      { label: '头皮导联数', value: q.n_scalp_channels_used ?? '—' },
      {
        label: '干净分段',
        value:
          q.n_epochs_clean != null && q.n_epochs_total != null
            ? `${q.n_epochs_clean} / ${q.n_epochs_total}`
            : '—',
      },
      {
        label: '伪迹比例',
        value:
          typeof q.artifact_fraction === 'number'
            ? `${(q.artifact_fraction * 100).toFixed(1)}%`
            : '—',
      },
      {
        label: '记录时长',
        value: typeof q.duration_sec === 'number' ? `${q.duration_sec.toFixed(1)} 秒` : '—',
      },
    ]
  }
  return [
    {
      label: '音频时长',
      value: typeof q.duration_sec === 'number' ? `${q.duration_sec.toFixed(1)} 秒` : '—',
    },
    { label: '采样率', value: q.sample_rate ? `${q.sample_rate} Hz` : '—' },
    {
      label: '音量（RMS）',
      value: typeof q.rms_dbfs === 'number' ? `${q.rms_dbfs.toFixed(1)} dBFS` : '—',
    },
    {
      label: '削波比例',
      value:
        typeof q.clipping_ratio === 'number'
          ? `${(q.clipping_ratio * 100).toFixed(2)}%`
          : '—',
    },
  ]
})

const cardNote = computed(() =>
  props.moduleType === 'eeg'
    ? '分数为模型决策值，不是患病概率；结果仅为数据集档案标签分类，不代表临床诊断。'
    : '分数为模型输出分数，不是患病概率，不代表单相抑郁诊断。',
)

const failedText = computed(() =>
  props.moduleType === 'voice' ? '语音模块暂未就绪' : '该模块分析未完成',
)

const failedDetail = computed(() => {
  const err = props.result?.error
  if (!err) return ''
  if (props.moduleType === 'voice' && err.code === 'MODEL_MISSING') {
    return '缺少已训练模型与演示音频，本次不展示语音结果。'
  }
  if (err.code === 'TIMEOUT') {
    return '该模块分析超时，已停止等待；另一模块结果不受影响。'
  }
  return '请重新选择样本或稍后重试。'
})
</script>
