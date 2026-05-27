<template>
  <div class="step-indicator glass-card">
    <div class="steps">
      <div
        v-for="(step, index) in steps"
        :key="index"
        class="step"
        :class="{ active: index === current, completed: index < current }"
      >
        <div class="step-circle">
          <el-icon v-if="index < current"><Check /></el-icon>
          <span v-else>{{ index + 1 }}</span>
        </div>
        <div class="step-label">{{ step }}</div>
        <div v-if="index < steps.length - 1" class="step-line" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { Check } from '@element-plus/icons-vue'

defineProps({
  current: { type: Number, default: 0 },
  steps: { type: Array, default: () => [] }
})
</script>

<style scoped>
.steps {
  display: flex;
  align-items: center;
  justify-content: space-between;
  position: relative;
}
.step {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  position: relative;
}
.step-circle {
  width: 38px;
  height: 38px;
  border-radius: 999px;
  background: #f8fbfa;
  border: 1px solid #dce8e4;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 850;
  color: #5c7f76;
  transition: all 0.3s ease;
  z-index: 2;
}
.step.active .step-circle {
  background: #15343f;
  color: white;
  border-color: #15343f;
  box-shadow: 0 9px 22px rgba(21, 52, 63, 0.14);
}
.step.completed .step-circle {
  background: #eef7f3;
  color: white;
  border-color: #cfded8;
}
.step.completed .step-circle :deep(svg) {
  color: #4d8f7f;
}
.step-label {
  margin-top: 8px;
  font-size: 13px;
  color: #65767c;
  text-align: center;
  font-weight: 680;
}
.step.active .step-label {
  color: #102a35;
  font-weight: 850;
}
.step-line {
  position: absolute;
  top: 19px;
  left: 50%;
  width: 100%;
  height: 1px;
  background: linear-gradient(to right, #cfded8, rgba(207, 222, 216, 0));
  z-index: 1;
}
@media (max-width: 768px) {
  .step-label { font-size: 11px; }
  .step-circle { width: 32px; height: 32px; font-size: 12px; }
  .step-line { top: 16px; }
}
</style>
