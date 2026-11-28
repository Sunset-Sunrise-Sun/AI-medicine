// Vitest 环境准备：jsdom 不实现 canvas 2D，这里显式降级，
// 让“无 canvas 上下文时安全跳过绘制”的组件逻辑在测试中干净运行。
if (typeof HTMLCanvasElement !== 'undefined') {
  HTMLCanvasElement.prototype.getContext = () => null
}
