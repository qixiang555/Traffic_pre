# 城市交通流量大数据可视化与预测分析平台

## 项目概述
全栈交通大数据分析平台，含实时流量可视化、用户登录、模型训练、LSTM预测、知识图谱、智能出行建议。

## 运行环境
- 操作系统：Windows 本地开发，不使用 Docker
- Python 虚拟环境：backend/venv/，激活命令：venv\Scripts\activate
- 启动后端：python manage.py runserver（需设置 DJANGO_SETTINGS_MODULE=config.settings.dev）
- 启动前端：cd frontend && npm run dev（访问 http://localhost:5173）
- 后端API地址：http://localhost:8000

## 技术栈（严格遵守，不得自行更换）
- 后端：Python 3.11 / Django 4.2 / Django REST Framework / Celery + Redis
- 数据库：MySQL 8.0（所有数据，含时序流量） + Redis 7（缓存+Celery）
- ML：PyTorch 2.x（LSTM） + Prophet（备选）
- 前端：Vue 3 + Vite + Pinia + ECharts 5 + D3.js v7 + Axios
- 知识图谱：用 NetworkX 在内存中构建，D3.js 渲染（暂不引入Neo4j）
- 大模型：Claude API（claude-sonnet-4-20250514）

## 目录结构
```
traffic-platform/
├── CLAUDE.md
├── backend/
│   ├── config/
│   │   ├── __init__.py
│   │   ├── urls.py
│   │   ├── wsgi.py
│   │   └── settings/
│   │       ├── base.py       ← 公共配置（从.env读取）
│   │       ├── dev.py        ← 开发环境（DEBUG=True）
│   │       └── prod.py       ← 生产环境
│   ├── apps/
│   │   ├── users/            ← 用户认证（JWT）
│   │   ├── traffic/          ← 路段+流量核心
│   │   ├── prediction/       ← LSTM预测接口
│   │   ├── knowledge/        ← 知识图谱API（NetworkX）
│   │   └── ai_advice/        ← 大模型出行建议（Claude API）
│   ├── data_pipeline/
│   │   ├── mock_generator.py ← 模拟数据生成（可直接运行）
│   │   └── tasks.py          ← Celery定时任务
│   ├── ml_models/
│   │   └── saved/            ← 训练好的模型文件 lstm_{road_id}.pt
│   ├── manage.py
│   ├── requirements.txt
│   └── .env                  ← 敏感配置（不提交git）
└── frontend/
    ├── package.json
    ├── vite.config.js        ← /api 代理到 localhost:8000
    └── src/
        ├── views/            ← 页面组件
        ├── components/       ← 可复用组件
        ├── stores/           ← Pinia状态管理
        └── api/              ← Axios接口封装
```

## 编码规范
- Python：遵循 PEP 8，函数必须有类型注解，复杂逻辑必须有注释
- 所有 Django Model 必须有 __str__ 方法
- API响应统一格式：{"code": 0, "data": ..., "msg": "success"}
- 前端组件：Composition API + <script setup> 语法
- 变量命名：后端 snake_case，前端 camelCase

## 数据库连接（开发环境）
- MySQL: localhost:3306 / db: traffic_db / user: traffic_user / pwd: dev123
- Redis: localhost:6379

## API 接口规划
- POST   /api/users/register/         注册
- POST   /api/users/login/            登录（返回JWT）
- POST   /api/users/token/refresh/    刷新Token
- GET    /api/users/profile/          个人信息
- PUT    /api/users/profile/          修改个人信息
- POST   /api/users/password/change/  修改密码
- GET    /api/traffic/roads/          路段列表
- GET    /api/traffic/flow/           流量时序数据（支持时间段+路段过滤）
- GET    /api/traffic/heatmap/        热力图数据（当前所有路段拥堵指数）
- GET    /api/prediction/?road_id=1   LSTM预测（未来1小时）
- GET    /api/prediction/compare/     两条路段对比预测
- POST   /api/advice/                 智能出行建议（调用Claude API）
- GET    /api/knowledge/graph/        知识图谱全量数据
- GET    /api/knowledge/search/       模糊搜索节点

## 快速启动
```bash
# 1. 创建并激活虚拟环境
cd backend
python -m venv venv
venv\Scripts\activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 数据库迁移
set DJANGO_SETTINGS_MODULE=config.settings.dev
python manage.py migrate

# 4. 生成模拟数据
python data_pipeline/mock_generator.py

# 5. 启动后端
python manage.py runserver

# 6. 启动前端（新终端）
cd frontend
npm install
npm run dev
```

## 当前开发状态
- [ ] 项目初始化（目录结构、配置、依赖）
- [ ] 用户认证模块（User模型、JWT登录、注册、改密）
- [ ] 数据模型（Road、TrafficFlow、PredictionRecord、AdviceRecord）
- [ ] 模拟数据生成器（data_pipeline/mock_generator.py）
- [ ] ETL数据管道（Celery定时任务，每5分钟生成一次）
- [ ] REST API接口骨架（traffic、prediction、knowledge、ai_advice）
- [ ] LSTM预测模型训练（ml_models/）
- [ ] 前端大屏页面
- [ ] 知识图谱前端渲染（D3.js）

## 重要约定
- 时序数据不用 TimescaleDB，直接存 MySQL 的 traffic_flow 表，用 time 字段索引
- 知识图谱不用 Neo4j，用 Python networkx 库在内存中构建，启动时加载
- 模拟数据生成器：backend/data_pipeline/mock_generator.py
- 训练好的模型：backend/ml_models/saved/lstm_{road_id}.pt
- 所有敏感配置通过 .env 注入，不得硬编码
- 新建文件前先检查是否已存在类似文件
- 每完成一个模块，更新本文件的"当前开发状态"checklist
