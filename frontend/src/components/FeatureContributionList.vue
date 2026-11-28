<template>
  <div class="contribution-box" :data-test="`contributions-${direction}`">
    <div class="contribution-head-row">
      <h3>{{ title }}</h3>
      <button
        v-if="items.length > limit"
        type="button"
        class="link-button"
        data-test="toggle-more"
        @click="expanded = !expanded"
      >
        {{ expanded ? '收起' : `显示全部 ${items.length}` }}
      </button>
    </div>
    <p v-if="!items.length" class="note">无可用特征贡献。</p>
    <ul v-else class="contribution-list">
      <li
        v-for="(item, index) in items"
        v-show="expanded || index < limit"
        :key="item.name"
        class="contribution-item"
      >
        <div class="contribution-line">
          <span class="contribution-name">{{ item.label || item.name }}</span>
          <span class="contribution-value" :class="tone(item.contribution)">
            {{ formatSigned(item.contribution) }}
          </span>
        </div>
        <div class="contribution-meta">
          <span v-if="item.raw_value != null">原始值 {{ formatNumber(item.raw_value) }}</span>
          <span v-if="item.z != null">z = {{ formatSigned(item.z) }}</span>
        </div>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  title: { type: String, required: true },
  direction: { type: String, required: true }, // 'pt' | 'hc' | 'eeg-mdd' | 'eeg-hc'
  items: { type: Array, default: () => [] },
  limit: { type: Number, default: 3 },
})

const expanded = ref(false)

function formatNumber(value) {
  if (typeof value !== 'number') return '—'
  if (Math.abs(value) >= 100) return value.toFixed(1)
  return value.toFixed(3)
}

function formatSigned(value) {
  if (typeof value !== 'number') return '—'
  return `${value >= 0 ? '+' : ''}${value.toFixed(3)}`
}

function tone(contribution) {
  if (typeof contribution !== 'number') return ''
  return contribution >= 0 ? 'contribution-positive' : 'contribution-negative'
}
</script>
