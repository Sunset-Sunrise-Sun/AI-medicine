<template>
  <section class="hero">
    <p class="eyebrow">研究演示原型 · 非临床诊断</p>
    <h1>AI+医学双模态辅助分析平台</h1>
    <p class="lead">
      从预置样本中分别选择语音与脑电记录，平台会运行两个相互独立的模型，
      并在报告页以医学报告风格并列展示两项分析结果与对应可视化。
    </p>

    <div class="module-grid">
      <article class="module-card">
        <h2>语音分析</h2>
        <p>
          基于 Androids 数据集，输出混合患者组 PT 与健康对照 HC 的分类结果，
          以及 0–100 的模型输出分数与音频质量信息。
        </p>
      </article>
      <article class="module-card">
        <h2>脑电分析</h2>
        <p>
          基于 NEMAR nm000114 脑电数据集的档案标签，输出 MDD / HC 档案标签分类结果，
          并展示 19 导联波形与 Delta / Theta / Alpha / Beta 四频段相对功率。
        </p>
      </article>
    </div>

    <RouterLink class="btn btn-primary" to="/analysis" data-test="start-button">
      开始综合分析
    </RouterLink>

    <p class="disclaimer">
      提示：语音与 EEG 使用不同数据来源、不同标签空间，两个结果相互独立，
      不生成综合患病概率；本平台不是临床诊断工具，模型分数不代表患病概率。
    </p>
  </section>
</template>

<script setup>
import { RouterLink } from 'vue-router'
</script>
