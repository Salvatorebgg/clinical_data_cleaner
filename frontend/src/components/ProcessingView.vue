<template>
  <div class="glass-card">
    <h2>多重插补处理</h2>
    <p class="intro">
      选择插补算法并执行缺失值填补。异常值已在清洗阶段转为缺失值，会一起进入插补矩阵。
    </p>

    <el-alert
      class="method-alert"
      title="系统会根据清洗后数据的行数、列数和缺失比例自动调整三种算法的执行参数：小数据尽量按用户设置运行，大宽表会自动控制迭代次数、邻近特征数或参考样本规模，避免长时间卡死。"
      type="info"
      show-icon
      :closable="false"
    />

    <el-form :model="config" label-width="180px" label-position="left">
      <el-form-item label="插补算法">
        <el-radio-group v-model="config.method">
          <el-radio-button label="mice">MICE</el-radio-button>
          <el-radio-button label="rf">随机森林</el-radio-button>
          <el-radio-button label="knn">KNN</el-radio-button>
        </el-radio-group>
      </el-form-item>

      <el-form-item label="插补次数">
        <el-input-number v-model="config.n_imputations" :min="1" :max="20" />
      </el-form-item>
      <el-form-item label="最大迭代次数">
        <el-input-number v-model="config.max_iter" :min="1" :max="50" />
      </el-form-item>
      <el-form-item label="随机种子">
        <el-input-number v-model="config.random_state" :min="0" :max="9999" />
      </el-form-item>
    </el-form>

    <div class="actions">
      <el-button type="primary" :loading="loading" @click="runImpute">执行插补</el-button>
    </div>

    <div v-if="loading" class="processing">
      <el-progress
        :percentage="progress"
        :stroke-width="12"
        color="#15343f"
        striped
        :indeterminate="progress >= 88"
      />
      <div class="processing-hint">{{ processingHint }}</div>
      <div class="log-stream">
        <div v-for="(log, i) in logs" :key="i" class="log-line">{{ log }}</div>
      </div>
    </div>

    <div v-if="result && !loading" class="result-preview">
      <el-divider content-position="left">插补结果预览</el-divider>
      <el-alert
        :title="`插补完成：缺失值 ${result.report.total_missing_before} -> ${result.report.total_missing_after}`"
        type="success"
        :closable="false"
        style="margin-bottom:16px;"
      />
      <el-alert
        v-if="result.report?.convergence_notes?.length"
        class="method-alert"
        :title="result.report.convergence_notes[0]"
        type="info"
        :closable="false"
      />
      <div class="preview-toolbar">
        <el-input v-model="columnKeyword" clearable placeholder="搜索列名" style="max-width:260px;" />
        <span class="hint">当前显示 {{ columns.length }} / {{ allColumns.length }} 列</span>
      </div>
      <el-table :data="result.preview_data" stripe size="small" max-height="400" style="width:100%">
        <el-table-column
          v-for="col in columns"
          :key="col"
          :prop="col"
          :label="col"
          show-overflow-tooltip
          min-width="140"
        />
      </el-table>
      <div class="actions" style="margin-top:16px;">
        <el-button type="primary" @click="finish">完成，下载结果</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { imputeData } from '../api/index.js'

const props = defineProps({
  sessionId: { type: String, default: '' }
})

const emit = defineEmits(['done'])

const loading = ref(false)
const progress = ref(0)
const logs = ref([])
const result = ref(null)
const columnKeyword = ref('')
const maxPreviewColumns = 40

const config = reactive({
  session_id: props.sessionId,
  method: 'mice',
  n_imputations: 5,
  random_state: 42,
  max_iter: 10
})

const allColumns = computed(() => {
  if (!result.value?.preview_data?.length) return []
  return Object.keys(result.value.preview_data[0])
})

const columns = computed(() => {
  const keyword = columnKeyword.value.trim().toLowerCase()
  const source = keyword
    ? allColumns.value.filter((col) => String(col).toLowerCase().includes(keyword))
    : allColumns.value
  return source.slice(0, maxPreviewColumns)
})

const processingHint = computed(() => {
  if (config.method === 'rf') {
    return '随机森林正在拟合非线性插补模型，大宽表会自动采用更稳妥的交互式参数。'
  }
  if (config.method === 'knn') {
    return 'KNN 正在根据相似病例填补缺失值，超大样本会自动使用确定性参考样本。'
  }
  return 'MICE 正在进行链式方程迭代插补，大宽表会自动控制迭代轮数和邻近特征数。'
})

async function runImpute() {
  loading.value = true
  progress.value = 0
  result.value = null
  logs.value = ['开始多重插补...']
  config.session_id = props.sessionId

  const interval = setInterval(() => {
    if (progress.value < 88) progress.value += Math.floor(Math.random() * 5) + 1
    const messages = [
      '初始化插补模型...',
      '异常值已作为缺失值进入插补矩阵...',
      '评估数据规模并选择自适应参数...',
      '拟合缺失模式...',
      '执行迭代或相似病例插补...',
      '合并插补结果...',
      '生成统计摘要...'
    ]
    if (Math.random() > 0.65 && logs.value.length < 16) {
      logs.value.push(messages[Math.floor(Math.random() * messages.length)])
    }
  }, 1000)

  try {
    const res = await imputeData(config)
    result.value = res.data
    progress.value = 100
    logs.value.push('插补完成')
    ElMessage.success('插补完成')
    emit('done', result.value.report)
  } catch (err) {
    const detail = err.response?.data?.detail
      || (err.code === 'ECONNABORTED' ? '插补请求超时，请降低迭代参数后重试' : '插补失败')
    logs.value.push(detail)
    ElMessage.error(detail)
  } finally {
    clearInterval(interval)
    loading.value = false
  }
}

function finish() {
  emit('done', result.value?.report)
}
</script>

<style scoped>
h2 {
  font-size: 20px;
  color: #102a35;
}
.intro {
  color: #66777d;
  margin: 10px 0 20px;
}
.method-alert {
  margin: 0 0 18px;
}
.actions {
  margin-top: 24px;
  text-align: right;
}
.processing {
  margin-top: 24px;
}
.processing-hint {
  margin-top: 10px;
  color: #777;
  font-size: 13px;
}
.log-stream {
  margin-top: 16px;
  background: rgba(0, 0, 0, 0.03);
  border-radius: 12px;
  padding: 12px 16px;
  max-height: 200px;
  overflow-y: auto;
  font-family: monospace;
  font-size: 12px;
  color: #555;
}
.log-line {
  line-height: 1.8;
}
.result-preview {
  margin-top: 24px;
}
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
