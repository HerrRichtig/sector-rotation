"""
etf_map.py - Sector-to-ETF mapping for A-share industry sectors
Maps THS sector names to relevant exchange-traded funds
"""

SECTOR_ETF_MAP = {
    "半导体": [
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
        {"code": "588200", "name": "科创芯片ETF", "type": "主题"},
    ],
    "集成电路": [
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
    ],
    "元件": [
        {"code": "159996", "name": "电子ETF", "type": "行业"},
        {"code": "515260", "name": "电子50ETF", "type": "行业"},
    ],
    "消费电子": [
        {"code": "159996", "name": "电子ETF", "type": "行业"},
        {"code": "159732", "name": "消费电子ETF", "type": "行业"},
    ],
    "光学光电子": [
        {"code": "159996", "name": "电子ETF", "type": "行业"},
        {"code": "159894", "name": "光学光电子ETF", "type": "主题"},
    ],
    "电子化学品": [
        {"code": "159996", "name": "电子ETF", "type": "行业"},
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
    ],
    "其他电子": [
        {"code": "159996", "name": "电子ETF", "type": "行业"},
    ],
    "军工电子": [
        {"code": "512660", "name": "军工ETF", "type": "行业"},
        {"code": "512670", "name": "国防ETF", "type": "行业"},
    ],
    "军工装备": [
        {"code": "512660", "name": "军工ETF", "type": "行业"},
        {"code": "512670", "name": "国防ETF", "type": "行业"},
    ],
    "计算机设备": [
        {"code": "159998", "name": "计算机ETF", "type": "行业"},
        {"code": "512720", "name": "计算机ETF", "type": "行业"},
    ],
    "IT服务": [
        {"code": "159998", "name": "计算机ETF", "type": "行业"},
        {"code": "562030", "name": "信创ETF", "type": "主题"},
    ],
    "软件开发": [
        {"code": "159998", "name": "计算机ETF", "type": "行业"},
        {"code": "562030", "name": "信创ETF", "type": "主题"},
        {"code": "159851", "name": "金融科技ETF", "type": "主题"},
    ],
    "通信设备": [
        {"code": "515880", "name": "通信ETF", "type": "行业"},
        {"code": "159811", "name": "5GETF", "type": "主题"},
    ],
    "通信服务": [
        {"code": "515880", "name": "通信ETF", "type": "行业"},
    ],
    "电池": [
        {"code": "159755", "name": "电池ETF", "type": "行业"},
        {"code": "561910", "name": "锂电池ETF", "type": "主题"},
    ],
    "光伏设备": [
        {"code": "159857", "name": "光伏ETF", "type": "行业"},
        {"code": "515790", "name": "光伏ETF", "type": "行业"},
    ],
    "风电设备": [
        {"code": "159615", "name": "风电ETF", "type": "行业"},
        {"code": "516290", "name": "新能源ETF", "type": "行业"},
    ],
    "电网设备": [
        {"code": "159611", "name": "电力ETF", "type": "行业"},
        {"code": "561170", "name": "绿色电力ETF", "type": "主题"},
    ],
    "电力": [
        {"code": "159611", "name": "电力ETF", "type": "行业"},
        {"code": "561170", "name": "绿色电力ETF", "type": "主题"},
        {"code": "561560", "name": "电力ETF", "type": "行业"},
    ],
    "其他电源设备": [
        {"code": "159611", "name": "电力ETF", "type": "行业"},
        {"code": "516290", "name": "新能源ETF", "type": "行业"},
    ],
    "能源金属": [
        {"code": "159870", "name": "有色ETF", "type": "行业"},
        {"code": "159690", "name": "稀有金属ETF", "type": "主题"},
    ],
    "工业金属": [
        {"code": "159870", "name": "有色ETF", "type": "行业"},
        {"code": "512400", "name": "有色金属ETF", "type": "行业"},
    ],
    "小金属": [
        {"code": "159870", "name": "有色ETF", "type": "行业"},
        {"code": "512400", "name": "有色金属ETF", "type": "行业"},
    ],
    "贵金属": [
        {"code": "518880", "name": "黄金ETF", "type": "商品"},
        {"code": "159934", "name": "黄金ETF", "type": "商品"},
    ],
    "金属新材料": [
        {"code": "159870", "name": "有色ETF", "type": "行业"},
        {"code": "516650", "name": "新材料ETF", "type": "主题"},
    ],
    "非金属材料": [
        {"code": "516650", "name": "新材料ETF", "type": "主题"},
    ],
    "钢铁": [
        {"code": "515210", "name": "钢铁ETF", "type": "行业"},
        {"code": "515220", "name": "煤炭钢铁ETF", "type": "行业"},
    ],
    "煤炭开采加工": [
        {"code": "515220", "name": "煤炭ETF", "type": "行业"},
        {"code": "159790", "name": "能源ETF", "type": "行业"},
    ],
    "油气开采及服务": [
        {"code": "159790", "name": "能源ETF", "type": "行业"},
        {"code": "159697", "name": "油气ETF", "type": "行业"},
    ],
    "石油加工贸易": [
        {"code": "159790", "name": "能源ETF", "type": "行业"},
        {"code": "159697", "name": "油气ETF", "type": "行业"},
    ],
    "化学制品": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
        {"code": "159870", "name": "化工ETF", "type": "行业"},
    ],
    "化学原料": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
    ],
    "化学纤维": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
    ],
    "塑料制品": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
    ],
    "橡胶制品": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
    ],
    "农化制品": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
        {"code": "159825", "name": "农业ETF", "type": "行业"},
    ],
    "养殖业": [
        {"code": "159865", "name": "畜牧养殖ETF", "type": "行业"},
        {"code": "159825", "name": "农业ETF", "type": "行业"},
    ],
    "种植业与林业": [
        {"code": "159825", "name": "农业ETF", "type": "行业"},
        {"code": "562850", "name": "粮食ETF", "type": "主题"},
    ],
    "农产品加工": [
        {"code": "159825", "name": "农业ETF", "type": "行业"},
    ],
    "食品加工制造": [
        {"code": "515170", "name": "食品饮料ETF", "type": "行业"},
        {"code": "159843", "name": "食品饮料ETF", "type": "行业"},
    ],
    "白酒": [
        {"code": "512690", "name": "酒ETF", "type": "行业"},
        {"code": "159843", "name": "食品饮料ETF", "type": "行业"},
    ],
    "饮料制造": [
        {"code": "512690", "name": "酒ETF", "type": "行业"},
        {"code": "159843", "name": "食品饮料ETF", "type": "行业"},
    ],
    "白色家电": [
        {"code": "159996", "name": "家电ETF", "type": "行业"},
        {"code": "561120", "name": "家电ETF", "type": "行业"},
    ],
    "黑色家电": [
        {"code": "159996", "name": "家电ETF", "type": "行业"},
    ],
    "小家电": [
        {"code": "159996", "name": "家电ETF", "type": "行业"},
    ],
    "厨卫电器": [
        {"code": "159996", "name": "家电ETF", "type": "行业"},
    ],
    "汽车整车": [
        {"code": "516110", "name": "汽车ETF", "type": "行业"},
        {"code": "159859", "name": "智能汽车ETF", "type": "主题"},
    ],
    "汽车零部件": [
        {"code": "516110", "name": "汽车ETF", "type": "行业"},
        {"code": "159859", "name": "智能汽车ETF", "type": "主题"},
    ],
    "汽车服务及其他": [
        {"code": "516110", "name": "汽车ETF", "type": "行业"},
    ],
    "专用设备": [
        {"code": "159886", "name": "机械ETF", "type": "行业"},
        {"code": "516960", "name": "高端装备ETF", "type": "主题"},
    ],
    "通用设备": [
        {"code": "159886", "name": "机械ETF", "type": "行业"},
    ],
    "工程机械": [
        {"code": "159886", "name": "机械ETF", "type": "行业"},
        {"code": "516970", "name": "基建ETF", "type": "行业"},
    ],
    "自动化设备": [
        {"code": "159886", "name": "机械ETF", "type": "行业"},
        {"code": "562660", "name": "机器人ETF", "type": "主题"},
    ],
    "电机": [
        {"code": "159886", "name": "机械ETF", "type": "行业"},
        {"code": "562660", "name": "机器人ETF", "type": "主题"},
    ],
    "轨交设备": [
        {"code": "159886", "name": "机械ETF", "type": "行业"},
        {"code": "516960", "name": "高端装备ETF", "type": "主题"},
    ],
    "中药": [
        {"code": "159847", "name": "医药ETF", "type": "行业"},
        {"code": "561500", "name": "中药ETF", "type": "主题"},
    ],
    "化学制药": [
        {"code": "159847", "name": "医药ETF", "type": "行业"},
        {"code": "512010", "name": "医药ETF", "type": "行业"},
    ],
    "生物制品": [
        {"code": "159847", "name": "医药ETF", "type": "行业"},
        {"code": "512170", "name": "医疗ETF", "type": "行业"},
    ],
    "医疗器械": [
        {"code": "512170", "name": "医疗ETF", "type": "行业"},
        {"code": "159883", "name": "医疗器械ETF", "type": "行业"},
    ],
    "医疗服务": [
        {"code": "512170", "name": "医疗ETF", "type": "行业"},
        {"code": "159847", "name": "医药ETF", "type": "行业"},
    ],
    "医药商业": [
        {"code": "159847", "name": "医药ETF", "type": "行业"},
        {"code": "512010", "name": "医药ETF", "type": "行业"},
    ],
    "美容护理": [
        {"code": "159847", "name": "医药ETF", "type": "行业"},
    ],
    "银行": [
        {"code": "512800", "name": "银行ETF", "type": "行业"},
        {"code": "515290", "name": "银行ETF", "type": "行业"},
    ],
    "证券": [
        {"code": "512880", "name": "证券ETF", "type": "行业"},
        {"code": "159841", "name": "证券ETF", "type": "行业"},
    ],
    "保险": [
        {"code": "512880", "name": "证券ETF", "type": "行业"},
        {"code": "159841", "name": "证券ETF", "type": "行业"},
    ],
    "多元金融": [
        {"code": "159851", "name": "金融科技ETF", "type": "主题"},
        {"code": "512880", "name": "证券ETF", "type": "行业"},
    ],
    "房地产": [
        {"code": "512200", "name": "地产ETF", "type": "行业"},
        {"code": "159707", "name": "房地产ETF", "type": "行业"},
    ],
    "建筑材料": [
        {"code": "159745", "name": "建材ETF", "type": "行业"},
        {"code": "516970", "name": "基建ETF", "type": "行业"},
    ],
    "建筑装饰": [
        {"code": "516970", "name": "基建ETF", "type": "行业"},
        {"code": "159754", "name": "建筑ETF", "type": "行业"},
    ],
    "家居用品": [
        {"code": "159996", "name": "家电ETF", "type": "行业"},
    ],
    "轻工制造": [
        {"code": "159996", "name": "家电ETF", "type": "行业"},
    ],
    "包装印刷": [
        {"code": "159996", "name": "家电ETF", "type": "行业"},
    ],
    "造纸": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
    ],
    "纺织制造": [
        {"code": "159825", "name": "农业ETF", "type": "行业"},
    ],
    "服装家纺": [
        {"code": "159998", "name": "消费ETF", "type": "行业"},
        {"code": "510150", "name": "消费ETF", "type": "行业"},
    ],
    "零售": [
        {"code": "159766", "name": "消费ETF", "type": "行业"},
        {"code": "510150", "name": "消费ETF", "type": "行业"},
    ],
    "贸易": [
        {"code": "159766", "name": "消费ETF", "type": "行业"},
    ],
    "互联网电商": [
        {"code": "159766", "name": "消费ETF", "type": "行业"},
        {"code": "513050", "name": "中概互联ETF", "type": "跨境"},
    ],
    "旅游及酒店": [
        {"code": "159766", "name": "消费ETF", "type": "行业"},
        {"code": "562510", "name": "旅游ETF", "type": "主题"},
    ],
    "影视院线": [
        {"code": "159805", "name": "传媒ETF", "type": "行业"},
        {"code": "512980", "name": "传媒ETF", "type": "行业"},
    ],
    "文化传媒": [
        {"code": "159805", "name": "传媒ETF", "type": "行业"},
        {"code": "512980", "name": "传媒ETF", "type": "行业"},
    ],
    "游戏": [
        {"code": "159869", "name": "游戏ETF", "type": "行业"},
        {"code": "516010", "name": "游戏ETF", "type": "行业"},
    ],
    "教育": [
        {"code": "159805", "name": "传媒ETF", "type": "行业"},
    ],
    "港口航运": [
        {"code": "159662", "name": "交运ETF", "type": "行业"},
        {"code": "561320", "name": "交通运输ETF", "type": "行业"},
    ],
    "物流": [
        {"code": "159662", "name": "交运ETF", "type": "行业"},
        {"code": "516780", "name": "物流ETF", "type": "行业"},
    ],
    "公路铁路运输": [
        {"code": "159662", "name": "交运ETF", "type": "行业"},
        {"code": "561320", "name": "交通运输ETF", "type": "行业"},
    ],
    "机场航运": [
        {"code": "159662", "name": "交运ETF", "type": "行业"},
        {"code": "561320", "name": "交通运输ETF", "type": "行业"},
    ],
    "环保设备": [
        {"code": "159861", "name": "环保ETF", "type": "行业"},
        {"code": "561200", "name": "碳中和ETF", "type": "主题"},
    ],
    "环境治理": [
        {"code": "159861", "name": "环保ETF", "type": "行业"},
        {"code": "561200", "name": "碳中和ETF", "type": "主题"},
    ],
    "燃气": [
        {"code": "159861", "name": "环保ETF", "type": "行业"},
        {"code": "159611", "name": "电力ETF", "type": "行业"},
    ],
    "综合": [
        {"code": "510050", "name": "上证50ETF", "type": "宽基"},
        {"code": "510300", "name": "沪深300ETF", "type": "宽基"},
    ],
    "人工智能": [
        {"code": "159819", "name": "人工智能ETF", "type": "主题"},
        {"code": "515070", "name": "人工智能ETF", "type": "主题"},
    ],
    "AIGC概念": [
        {"code": "159819", "name": "人工智能ETF", "type": "主题"},
        {"code": "517200", "name": "互联网ETF", "type": "行业"},
    ],
    "ChatGPT概念": [
        {"code": "159819", "name": "人工智能ETF", "type": "主题"},
        {"code": "517200", "name": "互联网ETF", "type": "行业"},
    ],
    "AI芯片": [
        {"code": "588200", "name": "科创芯片ETF", "type": "主题"},
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
    ],
    "AI手机": [
        {"code": "159732", "name": "消费电子ETF", "type": "行业"},
        {"code": "159996", "name": "电子ETF", "type": "行业"},
    ],
    "AI PC": [
        {"code": "159998", "name": "计算机ETF", "type": "行业"},
        {"code": "159996", "name": "电子ETF", "type": "行业"},
    ],
    "AI眼镜": [
        {"code": "159732", "name": "消费电子ETF", "type": "行业"},
        {"code": "159996", "name": "电子ETF", "type": "行业"},
    ],
    "AI智能体": [
        {"code": "159819", "name": "人工智能ETF", "type": "主题"},
        {"code": "515070", "name": "人工智能ETF", "type": "主题"},
    ],
    "AI语料": [
        {"code": "159805", "name": "传媒ETF", "type": "行业"},
        {"code": "159819", "name": "人工智能ETF", "type": "主题"},
    ],
    "东数西算(算力)": [
        {"code": "516510", "name": "云计算ETF", "type": "主题"},
        {"code": "159890", "name": "云计算ETF", "type": "主题"},
    ],
    "算力租赁": [
        {"code": "516510", "name": "云计算ETF", "type": "主题"},
        {"code": "159890", "name": "云计算ETF", "type": "主题"},
    ],
    "数据中心(AIDC)": [
        {"code": "516510", "name": "云计算ETF", "type": "主题"},
        {"code": "561100", "name": "大数据ETF", "type": "主题"},
    ],
    "液冷服务器": [
        {"code": "516510", "name": "云计算ETF", "type": "主题"},
        {"code": "159890", "name": "云计算ETF", "type": "主题"},
    ],
    "共封装光学(CPO)": [
        {"code": "515880", "name": "通信ETF", "type": "行业"},
        {"code": "159994", "name": "5GETF", "type": "主题"},
    ],
    "光模块": [
        {"code": "515880", "name": "通信ETF", "type": "行业"},
        {"code": "159994", "name": "5GETF", "type": "主题"},
    ],
    "存储芯片": [
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
    ],
    "先进封装": [
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
    ],
    "玻璃基板": [
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
    ],
    "芯片概念": [
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
    ],
    "半导体概念": [
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
    ],
    "光刻胶": [
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
    ],
    "光刻机": [
        {"code": "512480", "name": "半导体ETF", "type": "行业"},
        {"code": "159995", "name": "芯片ETF", "type": "行业"},
    ],
    "信创": [
        {"code": "562030", "name": "信创ETF", "type": "主题"},
        {"code": "159998", "name": "计算机ETF", "type": "行业"},
    ],
    "国产软件": [
        {"code": "562030", "name": "信创ETF", "type": "主题"},
        {"code": "159998", "name": "计算机ETF", "type": "行业"},
    ],
    "网络安全": [
        {"code": "159998", "name": "计算机ETF", "type": "行业"},
        {"code": "562030", "name": "信创ETF", "type": "主题"},
    ],
    "人形机器人": [
        {"code": "562660", "name": "机器人ETF", "type": "主题"},
        {"code": "159886", "name": "机械ETF", "type": "行业"},
    ],
    "机器人概念": [
        {"code": "562660", "name": "机器人ETF", "type": "主题"},
        {"code": "159886", "name": "机械ETF", "type": "行业"},
    ],
    "减速器": [
        {"code": "562660", "name": "机器人ETF", "type": "主题"},
        {"code": "159886", "name": "机械ETF", "type": "行业"},
    ],
    "机器视觉": [
        {"code": "562660", "name": "机器人ETF", "type": "主题"},
        {"code": "159819", "name": "人工智能ETF", "type": "主题"},
    ],
    "传感器": [
        {"code": "159996", "name": "电子ETF", "type": "行业"},
        {"code": "562660", "name": "机器人ETF", "type": "主题"},
    ],
    "工业母机": [
        {"code": "159886", "name": "机械ETF", "type": "行业"},
        {"code": "516960", "name": "高端装备ETF", "type": "主题"},
    ],
    "新型工业化": [
        {"code": "159886", "name": "机械ETF", "type": "行业"},
        {"code": "562660", "name": "机器人ETF", "type": "主题"},
    ],
    "专精特新": [
        {"code": "515290", "name": "银行ETF", "type": "行业"},
        {"code": "159886", "name": "机械ETF", "type": "行业"},
    ],
    "一体化压铸": [
        {"code": "516110", "name": "汽车ETF", "type": "行业"},
        {"code": "159886", "name": "机械ETF", "type": "行业"},
    ],
    "工业互联网": [
        {"code": "159998", "name": "计算机ETF", "type": "行业"},
        {"code": "515880", "name": "通信ETF", "type": "行业"},
    ],
    "黄金概念": [
        {"code": "518880", "name": "黄金ETF", "type": "商品"},
        {"code": "159934", "name": "黄金ETF", "type": "商品"},
    ],
    "稀土永磁": [
        {"code": "159870", "name": "有色ETF", "type": "行业"},
        {"code": "516780", "name": "稀土ETF", "type": "主题"},
    ],
    "小金属概念": [
        {"code": "159870", "name": "有色ETF", "type": "行业"},
        {"code": "512400", "name": "有色金属ETF", "type": "行业"},
    ],
    "页岩气": [
        {"code": "159697", "name": "油气ETF", "type": "行业"},
        {"code": "159790", "name": "能源ETF", "type": "行业"},
    ],
    "氟化工概念": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
        {"code": "159870", "name": "化工ETF", "type": "行业"},
    ],
    "PVDF概念": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
        {"code": "516650", "name": "新材料ETF", "type": "主题"},
    ],
    "有机硅概念": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
        {"code": "516650", "name": "新材料ETF", "type": "主题"},
    ],
    "丙烯酸": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
    ],
    "环氧丙烷": [
        {"code": "516120", "name": "化工ETF", "type": "行业"},
    ],
    "碳纤维": [
        {"code": "516650", "name": "新材料ETF", "type": "主题"},
        {"code": "516120", "name": "化工ETF", "type": "行业"},
    ],
    "低空经济": [
        {"code": "588310", "name": "科创50ETF", "type": "宽基"},
        {"code": "159886", "name": "机械ETF", "type": "行业"},
    ],
    "商业航天": [
        {"code": "512660", "name": "军工ETF", "type": "行业"},
        {"code": "512670", "name": "国防ETF", "type": "行业"},
    ],
    "无人机": [
        {"code": "512660", "name": "军工ETF", "type": "行业"},
        {"code": "512670", "name": "国防ETF", "type": "行业"},
    ],
    "卫星导航": [
        {"code": "512660", "name": "军工ETF", "type": "行业"},
        {"code": "515880", "name": "通信ETF", "type": "行业"},
    ],
    "北斗导航": [
        {"code": "512660", "name": "军工ETF", "type": "行业"},
        {"code": "515880", "name": "通信ETF", "type": "行业"},
    ],
    "新型城镇化": [
        {"code": "516970", "name": "基建ETF", "type": "行业"},
        {"code": "159745", "name": "建材ETF", "type": "行业"},
    ],
    "乡村振兴": [
        {"code": "159825", "name": "农业ETF", "type": "行业"},
        {"code": "562850", "name": "粮食ETF", "type": "主题"},
    ],
    "雄安新区": [
        {"code": "516970", "name": "基建ETF", "type": "行业"},
        {"code": "159745", "name": "建材ETF", "type": "行业"},
    ],
    "一带一路": [
        {"code": "516970", "name": "基建ETF", "type": "行业"},
        {"code": "159662", "name": "交运ETF", "type": "行业"},
    ],
    "国企改革": [
        {"code": "510050", "name": "上证50ETF", "type": "宽基"},
        {"code": "517090", "name": "央企共赢ETF", "type": "主题"},
    ],
    "创新药": [
        {"code": "159847", "name": "医药ETF", "type": "行业"},
        {"code": "512010", "name": "医药ETF", "type": "行业"},
    ],
    "中药概念": [
        {"code": "561500", "name": "中药ETF", "type": "主题"},
        {"code": "159847", "name": "医药ETF", "type": "行业"},
    ],
    "养老概念": [
        {"code": "159847", "name": "医药ETF", "type": "行业"},
        {"code": "512170", "name": "医疗ETF", "type": "行业"},
    ],
    "白酒概念": [
        {"code": "512690", "name": "酒ETF", "type": "行业"},
        {"code": "159843", "name": "食品饮料ETF", "type": "行业"},
    ],
    "高股息精选": [
        {"code": "563300", "name": "红利ETF", "type": "主题"},
        {"code": "510880", "name": "红利ETF", "type": "主题"},
    ],
}


def get_etf_recommendations(sector_name, max_count=3):
    return SECTOR_ETF_MAP.get(sector_name, [])
