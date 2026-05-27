# 临床数据智能清洗与多重插补交互工具

一款专为临床研究设计的、可视化的数据清洗与多重插补工具。

## 核心功能

- 拖拽上传 CSV/Excel，自动识别编码
- 中文列名自动翻译为规范英文命名
- 智能清洗：缺失值、异常值、日期格式、空白字符
- 多重插补：MICE / 随机森林 / KNN
- 生成专业 PDF 数据清洗报告
- 一键打包下载数据与报告

## 快速开始

### Docker 一键部署

```bash
git clone https://github.com/yourname/clinical-data-cleaner.git
cd clinical-data-cleaner
docker-compose up -d
```

访问 http://localhost:8080 即可使用。

### 嵌入到现有网站

```html
<iframe src="http://your-server:8080" width="100%" height="900px" frameborder="0"></iframe>
```

### 本地开发

**后端：**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

**前端：**
```bash
cd frontend
npm install
npm run dev
```

## 使用流程

1. 上传临床数据文件
2. 预览原始数据
3. 配置清洗参数（缺失阈值、异常值方法等）
4. 选择插补算法与参数
5. 下载清洗后数据与 PDF 报告

## 技术栈

- 后端：FastAPI + Pandas + scikit-learn + ReportLab
- 前端：Vue 3 + Vite + Element Plus + ECharts
- 部署：Docker + Docker Compose + Nginx

## 项目结构

```
clinical-data-cleaner/
├── backend/          # FastAPI 后端
│   ├── src/
│   │   ├── api/      # REST API 路由
│   │   ├── core/     # 清洗、插补、翻译、报告核心逻辑
│   │   ├── models/   # Pydantic 数据模型
│   │   └── utils/    # 工具函数
│   ├── data/         # 临时上传文件
│   └── output/       # 处理结果输出
├── frontend/         # Vue 3 前端
│   ├── src/
│   │   ├── components/  # 功能组件
│   │   ├── views/       # 页面视图
│   │   └── assets/      # 样式与资源
│   └── nginx.conf
├── docker-compose.yml
└── README.md
```

## 许可证

MIT License
