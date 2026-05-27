<template>
  <div class="glass-card">
    <h2>上传临床数据</h2>
    <p style="color:#66777d;margin:10px 0 20px;">支持 CSV、XLS、XLSX 格式，自动识别编码</p>

    <el-upload
      drag
      :action="uploadUrl"
      :on-error="handleError"
      :on-progress="handleProgress"
      :before-upload="beforeUpload"
      accept=".csv,.xls,.xlsx"
      :http-request="customUpload"
    >
      <div class="upload-area">
        <el-icon size="60" color="#15343f"><UploadFilled /></el-icon>
        <p style="margin-top:15px;font-size:16px;">拖拽文件到此处，或<em>点击上传</em></p>
        <p style="color:#aaa;font-size:12px;margin-top:8px;">最大文件大小：100MB</p>
      </div>
    </el-upload>

    <el-progress v-if="uploading" :percentage="progress" :stroke-width="8" color="#15343f" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { uploadFile } from '../api/index.js'

const emit = defineEmits(['uploaded'])
const uploading = ref(false)
const progress = ref(0)
const uploadUrl = '/api/upload'

const handleProgress = (event) => {
  if (event?.percent != null) {
    progress.value = Math.round(event.percent)
  }
}

const beforeUpload = (file) => {
  if (file.size > 100 * 1024 * 1024) {
    ElMessage.error('文件大小不能超过 100MB')
    return false
  }
  uploading.value = true
  progress.value = 0
  return true
}

const customUpload = async (options) => {
  try {
    const res = await uploadFile(options.file, (p) => {
      progress.value = p
      if (options.onProgress) {
        options.onProgress({ percent: p })
      }
    })
    options.onSuccess?.(res.data)
    handleSuccess(res.data)
  } catch (err) {
    options.onError(err)
  }
}

const handleSuccess = (res) => {
  uploading.value = false
  ElMessage.success('上传成功！')
  emit('uploaded', res)
}
const handleError = (err) => {
  uploading.value = false
  const status = err?.response?.status
  const detail = err?.response?.data?.detail || err?.message
  if (status === 413) {
    ElMessage.error('文件超过服务器上传限制，请重新构建前端容器后再试')
  } else if (detail) {
    ElMessage.error(`上传失败：${detail}`)
  } else {
    ElMessage.error('上传失败，请重试')
  }
}
</script>

<style scoped>
h2 {
  font-size: 20px;
  color: #102a35;
}
.upload-area {
  padding: 40px;
  text-align: center;
}
.upload-area em {
  color: #15343f;
  font-style: normal;
  font-weight: 850;
}
</style>
