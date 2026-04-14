# 城市交通流量大数据可视化与预测分析平台

基于 Django + Vue 3 + PyTorch 的全栈交通大数据分析平台，集成实时流量监测、LSTM 时序预测、知识图谱、智能出行建议等功能。

## 功能模块

| 模块 | 说明 |
|------|------|
| 实时大屏 | 交通流量实时监测，ECharts 可视化大屏 |
| 数据分析 | 多维度流量数据查询、趋势图表、时段对比 |
| LSTM 预测 | 基于 LSTM 神经网络的未来 12 小时流量预测 |
| 对比分析 | 双路段预测结果对比，辅助路线决策 |
| 模型训练 | 支持 CSV 上传训练和数据库历史数据训练，可新建路段 |
| 知识图谱 | NetworkX 构建交通关系图谱，D3.js 力导向图渲染 |
| 智能出行 | 调用 Claude API，基于实时路况数据生成中文出行建议 |
| 道路数据 | 路段信息管理、实时热力图 |
| 用户系统 | JWT 认证、注册登录、个人信息管理 |

## 技术栈

**后端**
- Python 3.11 / Django 4.2 / Django REST Framework
- PyTorch 2.x（LSTM 时序预测模型）
- MySQL 8.0（业务数据 + 时序流量）/ Redis 7（缓存）
- Celery + Redis（异步任务队列）

**前端**
- Vue 3 + Vite + Pinia
- ECharts 5（图表可视化）/ D3.js v7（知识图谱渲染）
- Element Plus（UI 组件库）/ Axios

**AI**
- Claude API（智能出行建议生成）

## 项目结构

```
traffic-platform/
├── backend/
│   ├── apps/
│   │   ├── users/          # 用户认证（JWT）
│   │   ├── traffic/        # 路段 + 流量核心
│   │   ├── prediction/     # LSTM 预测 + 模型训练
│   │   ├── knowledge/      # 知识图谱（NetworkX）
│   │   ├── ai_advice/      # 智能出行建议（Claude API）
│   │   └── amap/           # 高德地图服务
│   ├── config/             # Django 配置（base/dev/prod）
│   ├── data_pipeline/      # 数据生成 + Celery 任务 + 训练脚本
│   ├── ml_models/saved/    # 训练好的模型文件 lstm_{road_id}.pt
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── views/          # 页面组件（13 个视图）
│       ├── api/            # Axios 接口封装
│       ├── stores/         # Pinia 状态管理
│       └── router/         # Vue Router 路由
└── datasets/               # 训练数据集（CSV）
```

## 快速启动

### 环境要求

- Python 3.11+
- Node.js 18+
- MySQL 8.0
- Redis 7

### 后端

```bash
cd traffic-platform/backend

# 创建虚拟环境
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
# 复制 .env.example 为 .env，填写数据库和 API 密钥

# 数据库迁移
set DJANGO_SETTINGS_MODULE=config.settings.dev
python manage.py migrate

# 生成模拟数据
python data_pipeline/mock_generator.py

# 训练 LSTM 模型
python data_pipeline/train_lstm.py

# 启动后端服务
python manage.py runserver
```

### 前端

```bash
cd traffic-platform/frontend

npm install
npm run dev
# 访问 http://localhost:5173
```

### 环境变量（.env）

```env
SECRET_KEY=your-secret-key
DEBUG=True
DB_NAME=traffic_db
DB_USER=root
DB_PASSWORD=your-password
DB_HOST=localhost
DB_PORT=3306
REDIS_URL=redis://localhost:6379/0
AI_API_KEY=your-claude-api-key
AI_BASE_URL=https://api.anthropic.com
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/users/register/` | 用户注册 |
| POST | `/api/users/login/` | 登录（返回 JWT） |
| POST | `/api/users/token/refresh/` | 刷新 Token |
| GET | `/api/users/profile/` | 获取个人信息 |
| GET/POST | `/api/traffic/roads/` | 路段列表 / 新建路段 |
| GET | `/api/traffic/flow/` | 流量时序数据 |
| GET | `/api/traffic/heatmap/` | 热力图数据 |
| GET | `/api/prediction/?road_id=1` | LSTM 预测 |
| GET | `/api/prediction/compare/` | 双路段对比预测 |
| POST | `/api/prediction/train/` | 上传 CSV 训练模型 |
| POST | `/api/prediction/train/db/` | 使用数据库数据训练 |
| GET | `/api/prediction/models/` | 模型状态查询 |
| POST | `/api/advice/` | 智能出行建议 |
| GET | `/api/knowledge/graph/` | 知识图谱数据 |
| GET | `/api/knowledge/search/` | 图谱节点搜索 |

## 数据集

`datasets/` 目录下提供了可直接使用的训练数据：

| 文件 | 行数 | 说明 |
|------|------|------|
| `beijing_main_road_30d.csv` | 720 | 模拟北京主干道 30 天数据 |
| `beijing_expressway_30d.csv` | 720 | 模拟北京快速路 30 天数据 |
| `metro_i94_traffic.csv` | 720 | 美国 I-94 高速公路真实数据 |
| `metro_i94_full.csv` | 48204 | I-94 完整 6 年数据 |
| `urban_traffic_flow.csv` | 744 | 城市道路逐小时数据 |
| `sample_traffic_data.csv` | 168 | 7 天快速测试数据 |

CSV 格式：`volume,speed,congestion_index`

## LSTM 模型说明

- 输入：过去 24 小时的流量、速度、拥堵指数 + 时间编码（sin/cos）
- 输出：未来 12 小时逐小时预测（滚动预测）
- 网络：2 层 LSTM（hidden=128）+ 全连接层
- 时间特征：sin/cos 小时编码，捕捉周期性规律
- 训练数据按小时聚合，避免数据频率不匹配问题

## 许可证

MIT License
