<template>
  <div class="glass-card">
    <h2>下载结果</h2>
    <p style="color:#66777d;margin:10px 0 20px;">下载清洗与插补后的数据集及完整报告</p>

    <div class="download-grid">
      <div class="dl-card" @click="download('csv')">
        <el-icon size="40" color="#15343f"><Document /></el-icon>
        <div class="dl-title">CSV 数据</div>
        <div class="dl-desc">cleaned_imputed.csv</div>
      </div>
      <div class="dl-card" @click="download('xlsx')">
        <el-icon size="40" color="#15343f"><Grid /></el-icon>
        <div class="dl-title">Excel 数据</div>
        <div class="dl-desc">cleaned_imputed.xlsx</div>
      </div>
      <div class="dl-card" @click="download('report')">
        <el-icon size="40" color="#15343f"><DocumentChecked /></el-icon>
        <div class="dl-title">PDF 报告</div>
        <div class="dl-desc">清洗与插补报告</div>
      </div>
      <div class="dl-card primary" @click="download('all')">
        <el-icon size="40" color="#fff"><FolderOpened /></el-icon>
        <div class="dl-title" style="color:#fff">一键打包</div>
        <div class="dl-desc" style="color:rgba(255,255,255,0.9)">数据 + 报告</div>
      </div>
    </div>

    <div v-if="report" class="report-summary">
      <el-divider content-position="left">报告摘要</el-divider>
      <el-descriptions :column="2" border>
        <el-descriptions-item label="插补算法">{{ report.method }}</el-descriptions-item>
        <el-descriptions-item label="插补次数">{{ report.n_imputations }}</el-descriptions-item>
        <el-descriptions-item label="随机种子">{{ report.random_state }}</el-descriptions-item>
        <el-descriptions-item label="缺失值（前）">{{ report.total_missing_before }}</el-descriptions-item>
        <el-descriptions-item label="缺失值（后）">{{ report.total_missing_after }}</el-descriptions-item>
      </el-descriptions>
    </div>
  </div>
</template>

<script setup>
import { Document, Grid, DocumentChecked, FolderOpened } from '@element-plus/icons-vue'
import { downloadFile } from '../api/index.js'

const props = defineProps({
  sessionId: { type: String, default: '' },
  report: { type: Object, default: null }
})

function download(type) {
  downloadFile(props.sessionId, type)
}
</script>

<style scoped>
h2 { font-size: 20px; color: #102a35; }
.download-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 16px;
  margin-top: 16px;
}
.dl-card {
  background: linear-gradient(180deg, #ffffff, #fbfdfc);
  border: 1px solid #e3ece9;
  border-radius: 12px;
  padding: 24px;
  text-align: center;
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}
.dl-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 16px 30px rgba(98,126,118,.10);
}
.dl-card.primary {
  background: #15343f;
  border-color: #15343f;
}
.dl-title {
  margin-top: 12px;
  font-weight: 850;
  color: #102a35;
}
.dl-desc {
  margin-top: 4px;
  font-size: 12px;
  color: #66777d;
}
.report-summary { margin-top: 24px; }
</style>
