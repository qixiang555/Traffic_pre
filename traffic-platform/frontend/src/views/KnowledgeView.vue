<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as d3 from 'd3'
import { knowledgeApi } from '@/api/http'

const keyword = ref('')
const searchResults = ref([])
const graphData = ref({ nodes: [], edges: [] })
let svg = null

const typeColors = {
  root: '#f56c6c', infrastructure: '#4fc3f7', road_type: '#67c23a',
  transit: '#e6a23c', metric: '#9b59b6', factor: '#e74c3c',
  technology: '#1abc9c', industry: '#3498db',
}

async function loadGraph() {
  const res = await knowledgeApi.getGraph()
  graphData.value = res.data.data
  renderGraph(graphData.value)
}

async function search() {
  if (!keyword.value.trim()) { searchResults.value = []; return }
  const res = await knowledgeApi.search(keyword.value)
  searchResults.value = res.data.data
}

function renderGraph(data) {
  const container = document.getElementById('graph-container')
  if (!container) return
  d3.select('#graph-container').selectAll('*').remove()

  const W = container.clientWidth || 800
  const H = 520

  svg = d3.select('#graph-container').append('svg').attr('width', W).attr('height', H)
  const g = svg.append('g')

  svg.call(d3.zoom().scaleExtent([0.3, 3]).on('zoom', e => g.attr('transform', e.transform)))

  const sim = d3.forceSimulation(data.nodes)
    .force('link', d3.forceLink(data.edges).id(d => d.id).distance(80))
    .force('charge', d3.forceManyBody().strength(-200))
    .force('center', d3.forceCenter(W / 2, H / 2))
    .force('collision', d3.forceCollide(30))

  const link = g.append('g').selectAll('line').data(data.edges).enter().append('line')
    .attr('stroke', 'rgba(79,195,247,0.25)').attr('stroke-width', 1.5)

  const node = g.append('g').selectAll('g').data(data.nodes).enter().append('g')
    .call(d3.drag()
      .on('start', (e, d) => { if (!e.active) sim.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y })
      .on('drag', (e, d) => { d.fx = e.x; d.fy = e.y })
      .on('end', (e, d) => { if (!e.active) sim.alphaTarget(0); d.fx = null; d.fy = null })
    )

  node.append('circle')
    .attr('r', d => d.type === 'root' ? 18 : 12)
    .attr('fill', d => typeColors[d.type] || '#4fc3f7')
    .attr('fill-opacity', 0.85)
    .attr('stroke', '#fff').attr('stroke-width', 1.5)

  node.append('text')
    .text(d => d.label)
    .attr('text-anchor', 'middle').attr('dy', '0.35em')
    .attr('font-size', '11px').attr('fill', '#e0e6f0')
    .attr('pointer-events', 'none')

  node.append('title').text(d => `${d.label}\n${d.desc}`)

  sim.on('tick', () => {
    link.attr('x1', d => d.source.x).attr('y1', d => d.source.y)
        .attr('x2', d => d.target.x).attr('y2', d => d.target.y)
    node.attr('transform', d => `translate(${d.x},${d.y})`)
  })
}

onMounted(loadGraph)
onUnmounted(() => { if (svg) d3.select('#graph-container').selectAll('*').remove() })
</script>

<template>
  <div class="knowledge">
    <div class="page-header"><h2>交通知识图谱</h2></div>

    <div class="search-bar">
      <el-input v-model="keyword" placeholder="模糊搜索节点（如：交通、LSTM、产业...）" prefix-icon="Search" style="width:360px" clearable @keyup.enter="search" />
      <el-button type="primary" @click="search">搜索</el-button>
      <el-button @click="keyword=''; searchResults=[]">清除</el-button>
    </div>

    <div v-if="searchResults.length" class="search-results">
      <div class="section-title">搜索结果（{{ searchResults.length }} 个节点）</div>
      <div class="result-list">
        <div v-for="node in searchResults" :key="node.id" class="result-item">
          <div class="node-label">
            <span class="dot" :style="{ background: typeColors[node.type] || '#4fc3f7' }"></span>
            {{ node.label }}
            <el-tag size="small" style="margin-left:8px">{{ node.type }}</el-tag>
          </div>
          <div class="node-desc">{{ node.desc }}</div>
          <div class="node-neighbors">关联节点：{{ node.neighbors.join('、') }}</div>
        </div>
      </div>
    </div>

    <div class="graph-card">
      <div class="section-title">
        知识图谱可视化
        <span style="font-size:12px;color:#7a8ba0;margin-left:12px">（可拖拽节点、滚轮缩放）</span>
      </div>
      <div class="legend">
        <span v-for="(color, type) in typeColors" :key="type" class="legend-item">
          <span class="dot" :style="{ background: color }"></span>{{ type }}
        </span>
      </div>
      <div id="graph-container" style="width:100%;height:520px;background:rgba(0,0,0,0.2);border-radius:8px"></div>
    </div>
  </div>
</template>

<style scoped>
.knowledge { padding: 24px; }
.page-header { margin-bottom: 20px; }
.page-header h2 { font-size: 20px; color: #e0e6f0; }
.search-bar { display: flex; gap: 12px; margin-bottom: 20px; }
.search-results {
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(79,195,247,0.1);
  border-radius: 12px;
  padding: 20px;
  margin-bottom: 20px;
}
.section-title { font-size: 15px; color: #a0b0c0; margin-bottom: 12px; font-weight: 600; }
.result-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; }
.result-item { background: rgba(79,195,247,0.05); border: 1px solid rgba(79,195,247,0.1); border-radius: 8px; padding: 12px; }
.node-label { display: flex; align-items: center; font-size: 14px; color: #e0e6f0; font-weight: 600; margin-bottom: 4px; }
.node-desc { font-size: 12px; color: #7a8ba0; margin-bottom: 4px; }
.node-neighbors { font-size: 12px; color: #4fc3f7; }
.dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; flex-shrink: 0; }
.graph-card { background: rgba(255,255,255,0.02); border: 1px solid rgba(79,195,247,0.1); border-radius: 12px; padding: 20px; }
.legend { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }
.legend-item { display: flex; align-items: center; font-size: 12px; color: #7a8ba0; }
</style>
