import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import BandPowerChart from '../src/components/BandPowerChart.vue'
import EegWaveformChart from '../src/components/EegWaveformChart.vue'
import VoiceWaveformChart from '../src/components/VoiceWaveformChart.vue'
import SpectrogramChart from '../src/components/SpectrogramChart.vue'

const CHANNELS = ['Fp1', 'F3', 'C3', 'P3', 'O1']

function bandPowers(globalPower) {
  return {
    bands: ['delta', 'theta', 'alpha', 'beta'],
    global_relative_power: globalPower,
    channel_order: CHANNELS,
    channel_relative_power: {},
  }
}

function waveform(channels, points = 11) {
  const times = Array.from({ length: points }, (_, i) => Number((i / 10).toFixed(2)))
  const data = {}
  channels.forEach((channel, index) => {
    data[channel] = times.map((t) => Number((Math.sin(t + index) * (index + 1)).toFixed(3)))
  })
  return { channel_order: channels, times_sec: times, channels: data, window_sec: 1 }
}

describe('可视化组件', () => {
  it('BandPowerChart 完全由传入的真实功率数据决定', () => {
    const wrapper = mount(BandPowerChart, {
      props: { bandPowers: bandPowers({ delta: 0.11, theta: 0.22, alpha: 0.33, beta: 0.44 }) },
    })
    const texts = wrapper.findAll('text').map((t) => t.text())
    expect(texts).toContain('0.110')
    expect(texts).toContain('0.440')
    expect(texts).toContain('Delta')
    expect(texts).toContain('Beta')
    expect(wrapper.findAll('rect')).toHaveLength(4)

    const other = mount(BandPowerChart, {
      props: { bandPowers: bandPowers({ delta: 0.05, theta: 0.06, alpha: 0.07, beta: 0.08 }) },
    })
    expect(other.text()).toContain('0.080')
    expect(other.text()).not.toContain('0.440')
  })

  it('EegWaveformChart 为每个导联绘制一条真实数据折线', () => {
    const wrapper = mount(EegWaveformChart, {
      props: { waveform: waveform(CHANNELS, 11) },
    })
    expect(wrapper.findAll('polyline')).toHaveLength(CHANNELS.length)
    const first = wrapper.find('polyline').attributes('points')
    expect(first.split(' ')).toHaveLength(11)
    const labels = wrapper.findAll('text').map((t) => t.text())
    CHANNELS.forEach((channel) => expect(labels).toContain(channel))
  })

  it('VoiceWaveformChart 使用后端返回的幅度数组绘制折线', () => {
    const wrapper = mount(VoiceWaveformChart, {
      props: {
        waveform: {
          sample_rate_hz: 16000,
          times_sec: [0, 0.5, 1.0, 1.5, 2.0],
          amplitude: [0.1, -0.2, 0.3, 0.0, -0.1],
        },
      },
    })
    const points = wrapper.find('polyline').attributes('points')
    expect(points.split(' ')).toHaveLength(5)
    expect(wrapper.text()).toContain('相对幅度')
  })

  it('SpectrogramChart 在无 canvas 2D 上下文时安全降级（不崩溃）', () => {
    const wrapper = mount(SpectrogramChart, {
      props: {
        spectrogram: {
          freqs_hz: [0, 100, 200],
          times_sec: [0, 0.1],
          power_db: [
            [-40, -30],
            [-50, -20],
            [-60, -10],
          ],
        },
      },
    })
    expect(wrapper.find('[data-test="spectrogram-canvas"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('频率')
  })
})
