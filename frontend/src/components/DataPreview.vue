<template>
  <div class="glass-card">
    <h2>数据预览</h2>
    <div class="summary" v-if="data">
      <el-descriptions :column="3" border>
        <el-descriptions-item label="文件名">{{ data.filename }}</el-descriptions-item>
        <el-descriptions-item label="行数">{{ data.shape[0] }}</el-descriptions-item>
        <el-descriptions-item label="列数">{{ data.shape[1] }}</el-descriptions-item>
      </el-descriptions>

      <div class="missing-summary" v-if="missingData.length">
        <h4>缺失值概览</h4>
        <el-table :data="missingData" size="small" max-height="220" style="width: 100%">
          <el-table-column prop="column" label="列名" show-overflow-tooltip />
          <el-table-column prop="missing" label="缺失数" width="100" />
          <el-table-column prop="rate" label="缺失率" width="220">
            <template #default="scope">
              <el-progress :percentage="scope.row.rate" :color="scope.row.rate > 50 ? '#ea580c' : '#4d8f7f'" />
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div class="table-wrap">
        <div class="preview-toolbar">
          <el-input
            v-model="columnKeyword"
            clearable
            placeholder="搜索列名"
            style="max-width: 260px;"
          />
          <span class="hint">当前显示 {{ columns.length }} / {{ allColumns.length }} 列，避免超宽表卡顿</span>
        </div>

        <el-table
          :data="displayData"
          stripe
          size="small"
          style="width: 100%"
          :cell-style="cellStyle"
          max-height="500"
        >
          <el-table-column
            v-for="col in columns"
            :key="col"
            :prop="col"
            :label="col"
            show-overflow-tooltip
            min-width="140"
          />
        </el-table>
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="tableData.length"
          layout="prev, pager, next"
          style="margin-top: 12px; justify-content: center;"
        />
      </div>

      <div class="actions">
        <el-button type="primary" @click="$emit('next')">下一步：配置清洗</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  data: { type: Object, default: null }
})

defineEmits(['next'])

const page = ref(1)
const pageSize = ref(10)
const columnKeyword = ref('')
const maxPreviewColumns = 40

const allColumns = computed(() => props.data?.columns || [])

const columns = computed(() => {
  const keyword = columnKeyword.value.trim().toLowerCase()
  const source = keyword
    ? allColumns.value.filter((col) => String(col).toLowerCase().includes(keyword))
    : allColumns.value
  return source.slice(0, maxPreviewColumns)
})

const tableData = computed(() => props.data?.preview_data || [])

const displayData = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return tableData.value.slice(start, start + pageSize.value)
})

const missingData = computed(() => {
  const counts = props.data?.missing_counts || {}
  const total = props.data?.shape?.[0] || 1
  return Object.entries(counts).map(([column, missing]) => ({
    column,
    missing,
    rate: Math.round((missing / total) * 100)
  })).sort((a, b) => b.rate - a.rate).slice(0, 80)
})

watch(columnKeyword, () => {
  page.value = 1
})

function cellStyle({ row, column }) {
  const val = row[column.property]
  if (val === '' || val === null || val === undefined) {
    return { background: 'rgba(234, 88, 12, 0.10)' }
  }
  return {}
}
</script>

<style scoped>
h2 { font-size: 20px; color: #102a35; margin-bottom: 16px; }
.summary { margin-top: 10px; }
.missing-summary { margin: 20px 0; }
.missing-summary h4 { margin-bottom: 8px; color: #102a35; }
.table-wrap { margin-top: 16px; }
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
.actions { margin-top: 24px; text-align: right; }
</style>
