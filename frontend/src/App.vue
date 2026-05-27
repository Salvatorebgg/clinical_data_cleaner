<template>
  <div class="app-container">
    <div class="header hero-card">
      <div class="hero-copy">
        <div class="hero-kicker">CLINICAL DATA WORKBENCH</div>
        <h1>临床数据智能清洗与多重插补工具</h1>
        <p>Clinical Data Cleaning & Multiple Imputation Suite</p>
      </div>
      <div class="hero-stats" aria-label="workflow summary">
        <div class="hero-stat">
          <div class="num">CSV</div>
          <div class="label">Excel / CSV 导入</div>
        </div>
        <div class="hero-stat">
          <div class="num">3</div>
          <div class="label">MICE / RF / KNN</div>
        </div>
        <div class="hero-stat">
          <div class="num">EN</div>
          <div class="label">变量标准命名</div>
        </div>
        <div class="hero-stat">
          <div class="num">0</div>
          <div class="label">最终缺失值</div>
        </div>
      </div>
    </div>

    <StepIndicator :current="currentStep" :steps="steps" />

    <div class="content-area">
      <FileUpload v-if="currentStep === 0" @uploaded="onUploaded" />
      <DataPreview v-if="currentStep === 1" :data="uploadedData" @next="currentStep = 2" />
      <CleanConfig v-if="currentStep === 2" :session-id="sessionId" @cleaned="onCleaned" />
      <ProcessingView v-if="currentStep === 3" :session-id="sessionId" @done="onImputed" />
      <ResultDownload v-if="currentStep === 4" :session-id="sessionId" :report="finalReport" />
    </div>

    <div class="actions glass-card" v-if="currentStep > 0">
      <el-button @click="reset">重置</el-button>
      <el-button @click="goBack" :disabled="currentStep === 0">上一步</el-button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import StepIndicator from './components/StepIndicator.vue'
import FileUpload from './components/FileUpload.vue'
import DataPreview from './components/DataPreview.vue'
import CleanConfig from './components/CleanConfig.vue'
import ProcessingView from './components/ProcessingView.vue'
import ResultDownload from './components/ResultDownload.vue'

const currentStep = ref(0)
const sessionId = ref('')
const uploadedData = ref(null)
const finalReport = ref(null)
const steps = ['上传数据', '预览数据', '配置清洗', '插补处理', '下载结果']

const onUploaded = (data) => {
  sessionId.value = data.session_id
  uploadedData.value = data
  currentStep.value = 1
}
const onCleaned = () => { currentStep.value = 3 }
const onImputed = (report) => {
  finalReport.value = report
  currentStep.value = 4
}
const goBack = () => { if (currentStep.value > 0) currentStep.value-- }
const reset = () => {
  currentStep.value = 0
  sessionId.value = ''
  uploadedData.value = null
  finalReport.value = null
}
</script>

<style scoped>
.hero-card {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(360px, 0.75fr);
  gap: 28px;
  align-items: center;
  margin-bottom: 14px;
}

.hero-copy {
  min-width: 0;
}

.hero-kicker {
  display: inline-flex;
  align-items: center;
  color: #54746b;
  font-size: 12px;
  font-weight: 880;
  letter-spacing: .08em;
  margin-bottom: 11px;
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(120px, 1fr));
  gap: 12px;
}

.hero-stat {
  background: #f8fbfa;
  border: 1px solid #e3ece9;
  border-radius: 10px;
  padding: 17px 12px;
  text-align: center;
  transition: transform .18s ease, box-shadow .18s ease;
}

.hero-stat:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 24px rgba(98,126,118,.10);
}

.hero-stat .num {
  color: #15343f;
  font-size: 28px;
  line-height: 1;
  font-weight: 860;
}

.hero-stat .label {
  color: #607178;
  font-size: 12px;
  margin-top: 8px;
  line-height: 1.35;
}

.content-area {
  min-height: 300px;
}

.actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 24px;
}

@media (max-width: 900px) {
  .hero-card {
    grid-template-columns: 1fr;
  }

  .hero-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 560px) {
  .hero-stats {
    grid-template-columns: 1fr;
  }
}
</style>
