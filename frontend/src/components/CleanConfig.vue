<template>
  <div class="glass-card">
    <h2>清洗配置</h2>
    <p style="color:#66777d;margin:10px 0 20px;">自定义数据清洗参数，异常值会先转为缺失值再进入插补流程。</p>

    <el-form :model="config" label-width="180px" label-position="left">
      <el-divider content-position="left">通用清洗</el-divider>
      <el-form-item label="列名规范化">
        <el-switch v-model="config.normalize_columns" />
      </el-form-item>
      <el-form-item label="修剪字符串空格">
        <el-switch v-model="config.trim_strings" />
      </el-form-item>
      <el-form-item label="统一日期格式">
        <el-switch v-model="config.standardize_dates" />
      </el-form-item>

      <el-divider content-position="left">缺失值处理</el-divider>
      <el-form-item label="缺失率删除阈值">
        <el-slider v-model="config.missing_threshold" :min="0" :max="1" :step="0.05" show-stops />
        <span style="color:#66777d;margin-left:12px;">{{ Math.round(config.missing_threshold * 100) }}%</span>
      </el-form-item>

      <el-divider content-position="left">异常值处理</el-divider>
      <el-form-item label="检测方法">
        <el-radio-group v-model="config.outlier_method">
          <el-radio-button label="IQR">IQR</el-radio-button>
          <el-radio-button label="zscore">Z-Score</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="处理方式">
        <el-radio-group v-model="config.outlier_action">
          <el-radio-button label="to_nan">转为缺失值</el-radio-button>
          <el-radio-button label="drop_row">删除整行</el-radio-button>
        </el-radio-group>
      </el-form-item>
    </el-form>

    <div class="actions">
      <el-button type="primary" :loading="loading" @click="runClean">执行清洗</el-button>
    </div>

    <div v-if="result" class="result-preview">
      <el-divider content-position="left">清洗结果预览</el-divider>
      <el-alert
        :title="`清洗完成：${result.report.original_shape[0]} 行 x ${result.report.original_shape[1]} 列 -> ${result.report.cleaned_shape[0]} 行 x ${result.report.cleaned_shape[1]} 列`"
        type="success"
        :closable="false"
        style="margin-bottom:16px;"
      />
      <div class="preview-toolbar">
        <el-input v-model="columnKeyword" clearable placeholder="搜索列名" style="max-width:260px;" />
        <span class="hint">当前显示 {{ previewColumns.length }} / {{ result.columns.length }} 列</span>
      </div>
      <el-table :data="result.preview_data" stripe size="small" max-height="400" style="width:100%">
        <el-table-column
          v-for="col in previewColumns"
          :key="col"
          :prop="col"
          :label="col"
          show-overflow-tooltip
          min-width="140"
        />
      </el-table>
      <div class="actions" style="margin-top:16px;">
        <el-button type="primary" @click="$emit('cleaned')">下一步：多重插补</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { cleanData } from '../api/index.js'

const props = defineProps({
  sessionId: { type: String, default: '' }
})

defineEmits(['cleaned'])

const loading = ref(false)
const result = ref(null)
const columnKeyword = ref('')
const maxPreviewColumns = 40

const config = reactive({
  session_id: props.sessionId,
  missing_threshold: 0.5,
  outlier_method: 'IQR',
  outlier_action: 'to_nan',
  normalize_columns: true,
  trim_strings: true,
  standardize_dates: true
})

const previewColumns = computed(() => {
  const cols = result.value?.columns || []
  const keyword = columnKeyword.value.trim().toLowerCase()
  const source = keyword ? cols.filter((col) => String(col).toLowerCase().includes(keyword)) : cols
  return source.slice(0, maxPreviewColumns)
})

async function runClean() {
  loading.value = true
  config.session_id = props.sessionId
  try {
    const res = await cleanData(config)
    result.value = res.data
    ElMessage.success('清洗完成')
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '清洗失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
h2 { font-size: 20px; color: #102a35; }
.actions { margin-top: 24px; text-align: right; }
.result-preview { margin-top: 24px; }
.preview-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.hint {
  color: #66777d;
  font-size: 12px;
}
</style>
