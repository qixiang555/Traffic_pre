"""Traffic knowledge graph built with NetworkX, loaded at startup."""
import networkx as nx

_graph: nx.Graph | None = None


def build_graph() -> nx.Graph:
    G = nx.Graph()

    nodes = [
        # 交通基础设施
        ('交通系统', {'type': 'root', 'desc': '城市交通综合系统'}),
        ('道路网络', {'type': 'infrastructure', 'desc': '城市道路基础设施'}),
        ('公共交通', {'type': 'infrastructure', 'desc': '公共交通体系'}),
        ('交通信号', {'type': 'infrastructure', 'desc': '交通信号控制系统'}),
        ('停车设施', {'type': 'infrastructure', 'desc': '城市停车场所'}),
        # 道路类型
        ('高速公路', {'type': 'road_type', 'desc': '城市快速路/高速'}),
        ('主干道', {'type': 'road_type', 'desc': '城市主要干道'}),
        ('次干道', {'type': 'road_type', 'desc': '城市次要干道'}),
        ('支路', {'type': 'road_type', 'desc': '城市支路'}),
        # 公共交通
        ('地铁', {'type': 'transit', 'desc': '城市轨道交通'}),
        ('公交车', {'type': 'transit', 'desc': '城市公共汽车'}),
        ('出租车', {'type': 'transit', 'desc': '出租车服务'}),
        ('共享单车', {'type': 'transit', 'desc': '共享自行车'}),
        # 交通流量
        ('交通流量', {'type': 'metric', 'desc': '单位时间通过车辆数'}),
        ('拥堵指数', {'type': 'metric', 'desc': '道路拥堵程度指标'}),
        ('平均速度', {'type': 'metric', 'desc': '车辆平均行驶速度'}),
        ('占有率', {'type': 'metric', 'desc': '道路占用率'}),
        # 影响因素
        ('天气', {'type': 'factor', 'desc': '天气对交通的影响'}),
        ('节假日', {'type': 'factor', 'desc': '节假日出行规律'}),
        ('早晚高峰', {'type': 'factor', 'desc': '早晚高峰时段'}),
        ('大型活动', {'type': 'factor', 'desc': '大型活动对交通影响'}),
        # 技术
        ('LSTM预测', {'type': 'technology', 'desc': '长短期记忆神经网络预测'}),
        ('大数据分析', {'type': 'technology', 'desc': '交通大数据分析技术'}),
        ('智能信号控制', {'type': 'technology', 'desc': 'AI驱动的信号灯控制'}),
        ('车联网', {'type': 'technology', 'desc': 'V2X车联网技术'}),
        # 产业
        ('智慧交通产业', {'type': 'industry', 'desc': '智慧交通相关产业链'}),
        ('汽车制造', {'type': 'industry', 'desc': '汽车制造业'}),
        ('交通软件', {'type': 'industry', 'desc': '交通信息化软件'}),
        ('物流运输', {'type': 'industry', 'desc': '物流与运输行业'}),
    ]

    edges = [
        ('交通系统', '道路网络'), ('交通系统', '公共交通'), ('交通系统', '交通信号'), ('交通系统', '停车设施'),
        ('道路网络', '高速公路'), ('道路网络', '主干道'), ('道路网络', '次干道'), ('道路网络', '支路'),
        ('公共交通', '地铁'), ('公共交通', '公交车'), ('公共交通', '出租车'), ('公共交通', '共享单车'),
        ('道路网络', '交通流量'), ('交通流量', '拥堵指数'), ('交通流量', '平均速度'), ('交通流量', '占有率'),
        ('天气', '交通流量'), ('节假日', '交通流量'), ('早晚高峰', '交通流量'), ('大型活动', '交通流量'),
        ('交通流量', 'LSTM预测'), ('交通流量', '大数据分析'), ('交通信号', '智能信号控制'),
        ('车联网', '交通流量'), ('车联网', '智能信号控制'),
        ('智慧交通产业', 'LSTM预测'), ('智慧交通产业', '大数据分析'), ('智慧交通产业', '车联网'),
        ('智慧交通产业', '汽车制造'), ('智慧交通产业', '交通软件'), ('智慧交通产业', '物流运输'),
    ]

    G.add_nodes_from([(n, d) for n, d in nodes])
    G.add_edges_from(edges)
    return G


def get_graph() -> nx.Graph:
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


def search_nodes(keyword: str) -> list[dict]:
    G = get_graph()
    result = []
    kw = keyword.lower()
    for node, data in G.nodes(data=True):
        if kw in node.lower() or kw in data.get('desc', '').lower():
            neighbors = list(G.neighbors(node))
            result.append({
                'id': node,
                'label': node,
                'type': data.get('type', ''),
                'desc': data.get('desc', ''),
                'neighbors': neighbors,
            })
    return result


def graph_to_json() -> dict:
    G = get_graph()
    nodes = [{'id': n, 'label': n, **d} for n, d in G.nodes(data=True)]
    edges = [{'source': u, 'target': v} for u, v in G.edges()]
    return {'nodes': nodes, 'edges': edges}
