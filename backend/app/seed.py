"""种子数据：为前端各页面提供可展示的真实初始数据。

数据分两类：
1. 业务实体：商品 / 评价 / 降价提醒 / Agent / 投放计划 / 推广任务；
2. 日投放指标（DailyMetric）：数据看板的时间序列、转化漏斗与环比全部由它聚合而来。

`seed_if_empty` 只在库为空时灌入全量种子；`seed_top_up` 针对已存在的库补齐后续新增的
表与字段（幂等，可重复执行），保证老库也能拿到新数据。
"""

import math
from datetime import date, timedelta

from app.database import SessionLocal
from app.models import (
    Agent,
    Campaign,
    DailyMetric,
    PriceAlert,
    Product,
    PromoteTask,
    Review,
)

MOCK_PRODUCTS = [
    {
        "id": "p001",
        "name": "快手精选 无线蓝牙耳机 Pro",
        "image": "https://picsum.photos/seed/earbuds/400/400",
        "price": 199,
        "original_price": 399,
        "category": "数码配件",
        "brand": "快手精选",
        "rating": 4.8,
        "review_count": 12580,
        "sales_count": 85000,
        "specs": {
            "蓝牙版本": "5.3",
            "续航时间": "36小时",
            "降噪": "主动降噪 ANC",
            "防水等级": "IPX5",
            "驱动单元": "13mm",
            "充电接口": "Type-C",
        },
        "tags": ["爆款", "限时折扣", "AI推荐"],
        "shop": "快手精选官方旗舰店",
    },
    {
        "id": "p002",
        "name": "智能手表 Ultra 运动版",
        "image": "https://picsum.photos/seed/watch/400/400",
        "price": 599,
        "original_price": 999,
        "category": "智能穿戴",
        "brand": "科技达人",
        "rating": 4.6,
        "review_count": 8920,
        "sales_count": 45000,
        "specs": {
            "屏幕尺寸": "1.9英寸 AMOLED",
            "续航时间": "14天",
            "防水等级": "IP68",
            "运动模式": "100+",
            "心率监测": "24小时",
            "GPS": "双频五星",
        },
        "tags": ["新品", "运动必备"],
        "shop": "科技达人旗舰店",
    },
    {
        "id": "p003",
        "name": "便携式筋膜枪 Mini",
        "image": "https://picsum.photos/seed/massage/400/400",
        "price": 259,
        "original_price": 459,
        "category": "运动健康",
        "brand": "健康生活",
        "rating": 4.7,
        "review_count": 6340,
        "sales_count": 32000,
        "specs": {
            "档位": "6档",
            "噪音": "<40dB",
            "续航": "6小时",
            "重量": "380g",
            "按摩头": "6个",
            "充电": "Type-C 快充",
        },
        "tags": ["热销", "健身好搭档"],
        "shop": "健康生活专营店",
    },
    {
        "id": "p004",
        "name": "复古机械键盘 87键",
        "image": "https://picsum.photos/seed/keyboard/400/400",
        "price": 329,
        "original_price": 529,
        "category": "电脑外设",
        "brand": "极客工坊",
        "rating": 4.9,
        "review_count": 4210,
        "sales_count": 21000,
        "specs": {
            "轴体": "茶轴",
            "键帽": "PBT 双色",
            "连接": "三模（有线/2.4G/蓝牙）",
            "背光": "RGB",
            "布局": "87键",
            "热插拔": "支持",
        },
        "tags": ["好评如潮", "极客之选"],
        "shop": "极客工坊旗舰店",
    },
    {
        "id": "p005",
        "name": "空气炸锅 5.5L 智能款",
        "image": "https://picsum.photos/seed/fryer/400/400",
        "price": 349,
        "original_price": 599,
        "category": "厨房电器",
        "brand": "美味厨房",
        "rating": 4.5,
        "review_count": 15670,
        "sales_count": 98000,
        "specs": {
            "容量": "5.5L",
            "功率": "1500W",
            "温控": "80-200°C",
            "定时": "60分钟",
            "预设菜单": "8种",
            "清洗": "不粘涂层 可拆洗",
        },
        "tags": ["家庭必备", "销量TOP"],
        "shop": "美味厨房旗舰店",
    },
    {
        "id": "p006",
        "name": "超轻跑步鞋 飞织款",
        "image": "https://picsum.photos/seed/shoes/400/400",
        "price": 279,
        "original_price": 499,
        "category": "运动鞋服",
        "brand": "飞跑",
        "rating": 4.4,
        "review_count": 9870,
        "sales_count": 56000,
        "specs": {
            "鞋面": "飞织透气",
            "鞋底": "EVA + 橡胶",
            "重量": "230g（42码）",
            "适用": "慢跑/日常",
            "尺码": "36-46",
            "颜色": "6色可选",
        },
        "tags": ["轻便舒适", "百搭"],
        "shop": "飞跑运动旗舰店",
    },
]

MOCK_REVIEWS = [
    {
        "id": "r001",
        "product_id": "p001",
        "user_name": "音乐爱好者",
        "avatar": "https://picsum.photos/seed/avatar1/100/100",
        "rating": 5,
        "content": "音质非常棒，降噪效果一流！戴着很舒服，续航也很给力，充一次电能用一周。连接稳定，没有断连过。这个价格买到这个品质，性价比超高！",
        "images": [],
        "created_at": "2024-01-15",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "音质",
                "sentiment": "positive",
                "score": 0.95,
                "detail": "音质清晰，低音浑厚",
            },
            {
                "label": "降噪",
                "sentiment": "positive",
                "score": 0.92,
                "detail": "降噪效果出色",
            },
            {
                "label": "舒适度",
                "sentiment": "positive",
                "score": 0.88,
                "detail": "长时间佩戴无不适",
            },
            {
                "label": "续航",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "续航持久",
            },
            {
                "label": "性价比",
                "sentiment": "positive",
                "score": 0.93,
                "detail": "物超所值",
            },
        ],
    },
    {
        "id": "r002",
        "product_id": "p001",
        "user_name": "通勤达人",
        "avatar": "https://picsum.photos/seed/avatar2/100/100",
        "rating": 4,
        "content": "整体不错，地铁上降噪效果很好。但通话质量一般，对方说有时候声音会断。充电盒有点大，不太方便携带。",
        "images": [],
        "created_at": "2024-01-12",
        "sentiment": "neutral",
        "aspects": [
            {
                "label": "音质",
                "sentiment": "positive",
                "score": 0.85,
                "detail": "音质不错",
            },
            {
                "label": "降噪",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "地铁降噪好",
            },
            {
                "label": "通话",
                "sentiment": "negative",
                "score": 0.45,
                "detail": "通话质量一般",
            },
            {
                "label": "便携性",
                "sentiment": "negative",
                "score": 0.40,
                "detail": "充电盒偏大",
            },
        ],
    },
    {
        "id": "r003",
        "product_id": "p001",
        "user_name": "挑剔买家",
        "avatar": "https://picsum.photos/seed/avatar3/100/100",
        "rating": 2,
        "content": "用了两周左耳就开始有杂音了，联系客服换了一副还是有。蓝牙连接偶尔会断开，游戏体验延迟明显。不太推荐。",
        "images": [],
        "created_at": "2024-01-10",
        "sentiment": "negative",
        "aspects": [
            {
                "label": "质量",
                "sentiment": "negative",
                "score": 0.25,
                "detail": "两周出现杂音",
            },
            {
                "label": "连接",
                "sentiment": "negative",
                "score": 0.35,
                "detail": "偶尔断连",
            },
            {
                "label": "延迟",
                "sentiment": "negative",
                "score": 0.30,
                "detail": "游戏延迟高",
            },
            {
                "label": "售后",
                "sentiment": "neutral",
                "score": 0.55,
                "detail": "客服响应一般",
            },
        ],
    },
    {
        "id": "r004",
        "product_id": "p001",
        "user_name": "数码发烧友",
        "avatar": "https://picsum.photos/seed/avatar4/100/100",
        "rating": 5,
        "content": "低音下潜很足，人声也通透。降噪开到最大在办公室几乎听不到空调声，戴两个小时耳朵不胀。Type-C 快充很实用，充一刻钟能撑两三个小时。",
        "images": [],
        "created_at": "2024-01-19",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "音质",
                "sentiment": "positive",
                "score": 0.93,
                "detail": "低音有力人声通透",
            },
            {
                "label": "降噪",
                "sentiment": "positive",
                "score": 0.94,
                "detail": "办公环境降噪明显",
            },
            {
                "label": "舒适度",
                "sentiment": "positive",
                "score": 0.86,
                "detail": "两小时不胀耳",
            },
            {
                "label": "充电",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "快充实用",
            },
        ],
    },
    {
        "id": "r005",
        "product_id": "p001",
        "user_name": "健身房常客",
        "avatar": "https://picsum.photos/seed/avatar5/100/100",
        "rating": 5,
        "content": "跑步戴着很稳，出汗也没滑落。IPX5 防水淋了雨照样用，续航一周只充一次，很省心。",
        "images": [],
        "created_at": "2024-01-18",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "舒适度",
                "sentiment": "positive",
                "score": 0.91,
                "detail": "运动不滑落",
            },
            {
                "label": "防水",
                "sentiment": "positive",
                "score": 0.89,
                "detail": "运动出汗无压力",
            },
            {
                "label": "续航",
                "sentiment": "positive",
                "score": 0.92,
                "detail": "一周一充",
            },
        ],
    },
    {
        "id": "r006",
        "product_id": "p001",
        "user_name": "学生党小张",
        "avatar": "https://picsum.photos/seed/avatar6/100/100",
        "rating": 5,
        "content": "同价位里音质算顶的了，自习室戴着降噪能安静看书。白色颜值高，耳机盒放口袋刚好。",
        "images": [],
        "created_at": "2024-01-17",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "音质",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "同价位优秀",
            },
            {
                "label": "降噪",
                "sentiment": "positive",
                "score": 0.87,
                "detail": "自习室够用",
            },
            {
                "label": "外观",
                "sentiment": "positive",
                "score": 0.88,
                "detail": "颜值高便携",
            },
        ],
    },
    {
        "id": "r007",
        "product_id": "p001",
        "user_name": "出差达人",
        "avatar": "https://picsum.photos/seed/avatar7/100/100",
        "rating": 5,
        "content": "飞机上开降噪效果很好，发动机噪音基本听不到。连接双设备切换很快，手机和电脑无缝跳。",
        "images": [],
        "created_at": "2024-01-16",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "降噪",
                "sentiment": "positive",
                "score": 0.95,
                "detail": "飞机噪音压制好",
            },
            {
                "label": "连接",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "双设备切换快",
            },
            {
                "label": "音质",
                "sentiment": "positive",
                "score": 0.88,
                "detail": "人声清晰",
            },
        ],
    },
    {
        "id": "r008",
        "product_id": "p001",
        "user_name": "夜跑爱好者",
        "avatar": "https://picsum.photos/seed/avatar8/100/100",
        "rating": 5,
        "content": "戴了半个月，音质稳定，蓝牙没掉线。充电盒小，口袋能塞。客服答疑很快，有问题秒回。",
        "images": [],
        "created_at": "2024-01-15",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "音质",
                "sentiment": "positive",
                "score": 0.89,
                "detail": "半个月稳定",
            },
            {
                "label": "连接",
                "sentiment": "positive",
                "score": 0.91,
                "detail": "蓝牙稳定不掉线",
            },
            {
                "label": "售后",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "客服响应快",
            },
        ],
    },
    {
        "id": "r009",
        "product_id": "p001",
        "user_name": "退休王阿姨",
        "avatar": "https://picsum.photos/seed/avatar9/100/100",
        "rating": 5,
        "content": "给孙子买的，他说好用。我看着颜色好看，操作也简单，连上手机就能放歌。价格实惠。",
        "images": [],
        "created_at": "2024-01-14",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "易用性",
                "sentiment": "positive",
                "score": 0.86,
                "detail": "操作简单",
            },
            {
                "label": "性价比",
                "sentiment": "positive",
                "score": 0.92,
                "detail": "价格实惠",
            },
            {
                "label": "外观",
                "sentiment": "positive",
                "score": 0.85,
                "detail": "颜色好看",
            },
        ],
    },
    {
        "id": "r010",
        "product_id": "p001",
        "user_name": "程序员小李",
        "avatar": "https://picsum.photos/seed/avatar10/100/100",
        "rating": 5,
        "content": "开视频会议麦克风拾音清楚，同事说比之前那副好太多。续航开会一整天还剩不少电。",
        "images": [],
        "created_at": "2024-01-13",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "通话",
                "sentiment": "positive",
                "score": 0.88,
                "detail": "拾音清晰",
            },
            {
                "label": "续航",
                "sentiment": "positive",
                "score": 0.91,
                "detail": "一整天够用",
            },
            {
                "label": "音质",
                "sentiment": "positive",
                "score": 0.87,
                "detail": "会议表现好",
            },
        ],
    },
    {
        "id": "r011",
        "product_id": "p001",
        "user_name": "通勤族小白",
        "avatar": "https://picsum.photos/seed/avatar11/100/100",
        "rating": 3,
        "content": "降噪和音质都还行，就是戴久了耳压有点明显，需要摘下来歇一会。整体还能接受。",
        "images": [],
        "created_at": "2024-01-12",
        "sentiment": "neutral",
        "aspects": [
            {
                "label": "降噪",
                "sentiment": "positive",
                "score": 0.82,
                "detail": "降噪尚可",
            },
            {
                "label": "舒适度",
                "sentiment": "negative",
                "score": 0.48,
                "detail": "久戴耳压明显",
            },
            {
                "label": "音质",
                "sentiment": "positive",
                "score": 0.80,
                "detail": "音质一般偏好",
            },
        ],
    },
    {
        "id": "r012",
        "product_id": "p001",
        "user_name": "理性消费者",
        "avatar": "https://picsum.photos/seed/avatar12/100/100",
        "rating": 2,
        "content": "用了十几天右耳声音变小了，重启也恢复不了。售后让寄回去换，等了挺久才拿到。屏幕提示偶尔乱闪。",
        "images": [],
        "created_at": "2024-01-11",
        "sentiment": "negative",
        "aspects": [
            {
                "label": "质量",
                "sentiment": "negative",
                "score": 0.28,
                "detail": "十几天右耳变小",
            },
            {
                "label": "售后",
                "sentiment": "negative",
                "score": 0.35,
                "detail": "换货等待久",
            },
            {
                "label": "连接",
                "sentiment": "negative",
                "score": 0.42,
                "detail": "提示乱闪",
            },
        ],
    },
    {
        "id": "r013",
        "product_id": "p002",
        "user_name": "马拉松跑者",
        "avatar": "https://picsum.photos/seed/avatar13/100/100",
        "rating": 5,
        "content": "定位很快，跑完 20 公里轨迹基本没漂。心率实时刷新，续航半个月才充一次，很强。",
        "images": [],
        "created_at": "2024-01-19",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "定位",
                "sentiment": "positive",
                "score": 0.93,
                "detail": "轨迹精准不漂",
            },
            {
                "label": "心率",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "实时刷新准",
            },
            {
                "label": "续航",
                "sentiment": "positive",
                "score": 0.94,
                "detail": "半月一充",
            },
        ],
    },
    {
        "id": "r014",
        "product_id": "p002",
        "user_name": "数码测评师",
        "avatar": "https://picsum.photos/seed/avatar14/100/100",
        "rating": 5,
        "content": "1.9 英寸 AMOLED 屏幕在太阳下也看得清，运动模式覆盖得全，游泳记录也没问题。",
        "images": [],
        "created_at": "2024-01-18",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "屏幕",
                "sentiment": "positive",
                "score": 0.92,
                "detail": "户外可视性好",
            },
            {
                "label": "运动模式",
                "sentiment": "positive",
                "score": 0.91,
                "detail": "覆盖全面",
            },
            {
                "label": "防水",
                "sentiment": "positive",
                "score": 0.89,
                "detail": "游泳可用",
            },
        ],
    },
    {
        "id": "r015",
        "product_id": "p002",
        "user_name": "上班族小陈",
        "avatar": "https://picsum.photos/seed/avatar15/100/100",
        "rating": 5,
        "content": "上班开会消息提醒很及时，表带戴着也舒服。表盘可以换，商务运动两不误。",
        "images": [],
        "created_at": "2024-01-17",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "提醒",
                "sentiment": "positive",
                "score": 0.88,
                "detail": "消息及时",
            },
            {
                "label": "舒适度",
                "sentiment": "positive",
                "score": 0.87,
                "detail": "表带舒适",
            },
            {
                "label": "外观",
                "sentiment": "positive",
                "score": 0.86,
                "detail": "表盘可换",
            },
        ],
    },
    {
        "id": "r016",
        "product_id": "p002",
        "user_name": "健康管理控",
        "avatar": "https://picsum.photos/seed/avatar16/100/100",
        "rating": 5,
        "content": "睡眠监测和血氧数据看着挺专业，和医院体检的静息心率对得上，健康数据可用。",
        "images": [],
        "created_at": "2024-01-16",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "健康监测",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "数据专业可靠",
            },
            {
                "label": "心率",
                "sentiment": "positive",
                "score": 0.88,
                "detail": "与体检一致",
            },
        ],
    },
    {
        "id": "r017",
        "product_id": "p002",
        "user_name": "通勤族小刘",
        "avatar": "https://picsum.photos/seed/avatar17/100/100",
        "rating": 3,
        "content": "功能没问题，就是抬腕亮屏偶尔不灵，要按一下才亮。APP 里数据同步有延迟。整体一般。",
        "images": [],
        "created_at": "2024-01-15",
        "sentiment": "neutral",
        "aspects": [
            {
                "label": "屏幕",
                "sentiment": "negative",
                "score": 0.50,
                "detail": "抬腕亮屏不稳",
            },
            {
                "label": "连接",
                "sentiment": "negative",
                "score": 0.48,
                "detail": "同步有延迟",
            },
            {
                "label": "运动模式",
                "sentiment": "positive",
                "score": 0.78,
                "detail": "功能齐全",
            },
        ],
    },
    {
        "id": "r018",
        "product_id": "p002",
        "user_name": "挑剔买家甲",
        "avatar": "https://picsum.photos/seed/avatar18/100/100",
        "rating": 2,
        "content": "戴了十天表带接口处就有点松动，运动时屏幕还误触。塑料感偏强，和价格不太匹配。",
        "images": [],
        "created_at": "2024-01-14",
        "sentiment": "negative",
        "aspects": [
            {
                "label": "耐用性",
                "sentiment": "negative",
                "score": 0.32,
                "detail": "表带接口松动",
            },
            {
                "label": "屏幕",
                "sentiment": "negative",
                "score": 0.38,
                "detail": "运动误触",
            },
            {
                "label": "品质",
                "sentiment": "negative",
                "score": 0.35,
                "detail": "塑料感强",
            },
        ],
    },
    {
        "id": "r019",
        "product_id": "p005",
        "user_name": "美食博主",
        "avatar": "https://picsum.photos/seed/avatar19/100/100",
        "rating": 5,
        "content": "烤鸡翅外酥里嫩，基本不用翻面。5.5L 一次能做全家份，预设菜单按一下就行，很省事。",
        "images": [],
        "created_at": "2024-01-19",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "容量",
                "sentiment": "positive",
                "score": 0.92,
                "detail": "5.5L 够全家",
            },
            {
                "label": "易用性",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "预设菜单省事",
            },
            {
                "label": "口感",
                "sentiment": "positive",
                "score": 0.91,
                "detail": "外酥里嫩",
            },
        ],
    },
    {
        "id": "r020",
        "product_id": "p005",
        "user_name": "厨房小白",
        "avatar": "https://picsum.photos/seed/avatar20/100/100",
        "rating": 5,
        "content": "内胆可拆洗，一冲就干净，这点比朋友家的老款好太多。就是工作时候声音有点大。",
        "images": [],
        "created_at": "2024-01-18",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "清洗",
                "sentiment": "positive",
                "score": 0.93,
                "detail": "可拆洗一冲即净",
            },
            {
                "label": "噪音",
                "sentiment": "negative",
                "score": 0.45,
                "detail": "工作声音偏大",
            },
            {
                "label": "容量",
                "sentiment": "positive",
                "score": 0.88,
                "detail": "容量合适",
            },
        ],
    },
    {
        "id": "r021",
        "product_id": "p005",
        "user_name": "健身增肌党",
        "avatar": "https://picsum.photos/seed/avatar21/100/100",
        "rating": 5,
        "content": "烤鸡胸不用油也不柴，控温很准，1500W 上温很快。八种预设基本覆盖日常。",
        "images": [],
        "created_at": "2024-01-17",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "温控",
                "sentiment": "positive",
                "score": 0.91,
                "detail": "控温准确",
            },
            {
                "label": "效率",
                "sentiment": "positive",
                "score": 0.89,
                "detail": "升温快",
            },
            {
                "label": "口味",
                "sentiment": "positive",
                "score": 0.87,
                "detail": "无油不柴",
            },
        ],
    },
    {
        "id": "r022",
        "product_id": "p005",
        "user_name": "三口之家",
        "avatar": "https://picsum.photos/seed/avatar22/100/100",
        "rating": 5,
        "content": "买来替代油炸，孩子吃的更放心。定时精准，到点自动停，不会烤糊。整体很值。",
        "images": [],
        "created_at": "2024-01-16",
        "sentiment": "positive",
        "aspects": [
            {
                "label": "健康",
                "sentiment": "positive",
                "score": 0.90,
                "detail": "少油更健康",
            },
            {
                "label": "定时",
                "sentiment": "positive",
                "score": 0.92,
                "detail": "精准自动停",
            },
            {
                "label": "性价比",
                "sentiment": "positive",
                "score": 0.89,
                "detail": "很值",
            },
        ],
    },
    {
        "id": "r023",
        "product_id": "p005",
        "user_name": "宿舍党小王",
        "avatar": "https://picsum.photos/seed/avatar23/100/100",
        "rating": 3,
        "content": "炸物效果不错，就是占地有点大，宿舍桌面放着略显拥挤。功率高要注意插座别跳闸。",
        "images": [],
        "created_at": "2024-01-15",
        "sentiment": "neutral",
        "aspects": [
            {
                "label": "口感",
                "sentiment": "positive",
                "score": 0.82,
                "detail": "炸物效果好",
            },
            {
                "label": "体积",
                "sentiment": "negative",
                "score": 0.45,
                "detail": "占地偏大",
            },
            {
                "label": "功率",
                "sentiment": "negative",
                "score": 0.48,
                "detail": "高功率注意插座",
            },
        ],
    },
    {
        "id": "r024",
        "product_id": "p005",
        "user_name": "售后维权人",
        "avatar": "https://picsum.photos/seed/avatar24/100/100",
        "rating": 2,
        "content": "用了半个月内胆涂层开始起泡脱落，洗的时候还刮手。找售后只给换不退款，来回折腾挺烦。",
        "images": [],
        "created_at": "2024-01-14",
        "sentiment": "negative",
        "aspects": [
            {
                "label": "质量",
                "sentiment": "negative",
                "score": 0.30,
                "detail": "涂层起泡脱落",
            },
            {
                "label": "售后",
                "sentiment": "negative",
                "score": 0.36,
                "detail": "只换不退流程烦",
            },
            {
                "label": "耐用性",
                "sentiment": "negative",
                "score": 0.33,
                "detail": "内胆边缘刮手",
            },
        ],
    },
]

MOCK_PRICE_ALERTS = [
    {
        "id": "pa001",
        "product_id": "p001",
        "product_name": "快手精选 无线蓝牙耳机 Pro",
        "product_image": "https://picsum.photos/seed/earbuds/200/200",
        "current_price": 199,
        "target_price": 179,
        "lowest_price": 169,
        "history_prices": [
            {"date": "2024-01-01", "price": 399},
            {"date": "2024-01-05", "price": 349},
            {"date": "2024-01-10", "price": 299},
            {"date": "2024-01-15", "price": 249},
            {"date": "2024-01-20", "price": 199},
        ],
        "status": "active",
        "created_at": "2024-01-10",
    },
    {
        "id": "pa002",
        "product_id": "p005",
        "product_name": "空气炸锅 5.5L 智能款",
        "product_image": "https://picsum.photos/seed/fryer/200/200",
        "current_price": 349,
        "target_price": 299,
        "lowest_price": 279,
        "history_prices": [
            {"date": "2024-01-01", "price": 599},
            {"date": "2024-01-08", "price": 499},
            {"date": "2024-01-15", "price": 399},
            {"date": "2024-01-20", "price": 349},
        ],
        "status": "triggered",
        "created_at": "2024-01-08",
    },
]

MOCK_AGENTS = [
    {
        "id": "agent-001",
        "name": "用户兴趣推理 Agent",
        "type": "interest",
        "status": "running",
        "description": "基于用户行为数据和画像，推理目标受众的兴趣偏好与消费意图",
        "icon": "brain",
        "metrics": [
            {"label": "分析用户数", "value": "128,456", "trend": "up", "change": 12.5},
            {"label": "兴趣标签", "value": "2,340", "trend": "up", "change": 8.3},
            {"label": "推理准确率", "value": "94.2%", "trend": "up", "change": 2.1},
            {"label": "响应时间", "value": "120ms", "trend": "down", "change": -15},
        ],
        "logs": [
            {
                "id": "l1",
                "timestamp": "2024-01-20 10:30:15",
                "level": "success",
                "message": "完成批次 #2847 用户兴趣分析",
            },
            {
                "id": "l2",
                "timestamp": "2024-01-20 10:29:58",
                "level": "info",
                "message": "正在分析用户群体特征...",
            },
            {
                "id": "l3",
                "timestamp": "2024-01-20 10:29:30",
                "level": "info",
                "message": "接收到新的用户行为数据流",
            },
        ],
    },
    {
        "id": "agent-002",
        "name": "创意 Agent",
        "type": "creative",
        "status": "running",
        "description": "自动生成广告创意素材，包括标题、文案、封面图建议",
        "icon": "palette",
        "metrics": [
            {"label": "生成创意数", "value": "1,256", "trend": "up", "change": 23.7},
            {"label": "点击率提升", "value": "+35%", "trend": "up", "change": 5.2},
            {"label": "素材通过率", "value": "96.8%", "trend": "stable", "change": 0},
            {"label": "平均生成时间", "value": "3.2s", "trend": "down", "change": -20},
        ],
        "logs": [
            {
                "id": "l4",
                "timestamp": "2024-01-20 10:30:12",
                "level": "success",
                "message": "生成 12 组新创意素材",
            },
            {
                "id": "l5",
                "timestamp": "2024-01-20 10:29:45",
                "level": "info",
                "message": "正在优化标题文案...",
            },
            {
                "id": "l6",
                "timestamp": "2024-01-20 10:29:20",
                "level": "warn",
                "message": "素材 #892 尺寸不符合规范，已自动调整",
            },
        ],
    },
    {
        "id": "agent-003",
        "name": "选品 Agent",
        "type": "product",
        "status": "idle",
        "description": "基于市场趋势和库存数据，智能推荐最优投放商品组合",
        "icon": "package",
        "metrics": [
            {"label": "推荐商品数", "value": "456", "trend": "up", "change": 15.3},
            {"label": "爆品命中率", "value": "78.5%", "trend": "up", "change": 3.8},
            {"label": "库存匹配率", "value": "99.2%", "trend": "stable", "change": 0.1},
            {"label": "品类覆盖", "value": "23", "trend": "up", "change": 2},
        ],
        "logs": [
            {
                "id": "l7",
                "timestamp": "2024-01-20 10:28:00",
                "level": "info",
                "message": "选品分析完成，等待下一轮调度",
            },
            {
                "id": "l8",
                "timestamp": "2024-01-20 10:25:30",
                "level": "success",
                "message": "推荐商品组合 ROI 预估: 3.8",
            },
        ],
    },
    {
        "id": "agent-004",
        "name": "出价决策 Agent",
        "type": "bidding",
        "status": "running",
        "description": "实时竞价决策，动态调整出价策略以最大化 ROI",
        "icon": "trending-up",
        "metrics": [
            {"label": "决策次数/分", "value": "2,400", "trend": "up", "change": 18.6},
            {"label": "平均 ROI", "value": "4.2", "trend": "up", "change": 8.5},
            {"label": "预算利用率", "value": "92.3%", "trend": "stable", "change": 1.2},
            {"label": "竞价胜率", "value": "67.8%", "trend": "up", "change": 3.4},
        ],
        "logs": [
            {
                "id": "l9",
                "timestamp": "2024-01-20 10:30:18",
                "level": "info",
                "message": "调整出价策略：时段权重 +15%",
            },
            {
                "id": "l10",
                "timestamp": "2024-01-20 10:30:05",
                "level": "success",
                "message": "竞价成功，CPM: ¥12.5",
            },
            {
                "id": "l11",
                "timestamp": "2024-01-20 10:29:50",
                "level": "warn",
                "message": "预算消耗达 80%，启动保守策略",
            },
        ],
    },
]


def _product_public(pid: str) -> dict:
    """将种子商品转换为前端展示结构（驼峰字段）。"""
    p = next(x for x in MOCK_PRODUCTS if x["id"] == pid)
    return {
        "id": p["id"],
        "name": p["name"],
        "image": p["image"],
        "price": p["price"],
        "originalPrice": p["original_price"],
        "category": p["category"],
        "brand": p["brand"],
        "rating": p["rating"],
        "reviewCount": p["review_count"],
        "salesCount": p["sales_count"],
        "specs": p["specs"],
        "tags": p["tags"],
        "shop": p["shop"],
    }


MOCK_CAMPAIGNS = [
    {
        "id": "c001",
        "name": "年货节数码专场",
        "status": "running",
        "budget": 50000,
        "spent": 23450,
        "start_date": "2024-01-15",
        "end_date": "2024-01-25",
        "target_audience": {
            "ageRange": [18, 35],
            "gender": "all",
            "regions": ["全国"],
            "interests": ["数码", "科技", "游戏"],
            "estimatedReach": 2500000,
            "ageBreakdown": [
                {"range": "18-24", "percent": 34},
                {"range": "25-34", "percent": 46},
                {"range": "35-44", "percent": 14},
                {"range": "45+", "percent": 6},
            ],
            "genderRatio": {"male": 62, "female": 38},
        },
        "products": [
            _product_public("p001"),
            _product_public("p002"),
            _product_public("p004"),
        ],
        "metrics": {
            "impressions": 1250000,
            "clicks": 87500,
            "ctr": 7.0,
            "conversions": 4375,
            "cvr": 5.0,
            "roi": 4.2,
            "gmv": 98750,
        },
        "agent_results": [
            {
                "agentType": "interest",
                "status": "completed",
                "output": {"segments": 12},
                "confidence": 0.94,
                "executionTime": 2300,
            },
            {
                "agentType": "creative",
                "status": "completed",
                "output": {"creatives": 24},
                "confidence": 0.91,
                "executionTime": 5600,
            },
            {
                "agentType": "product",
                "status": "completed",
                "output": {"selected": 3},
                "confidence": 0.88,
                "executionTime": 1800,
            },
            {
                "agentType": "bidding",
                "status": "running",
                "output": {"avgCpm": 12.5},
                "confidence": 0.85,
                "executionTime": 0,
            },
        ],
    },
    {
        "id": "c002",
        "name": "家居生活好物推荐",
        "status": "paused",
        "budget": 30000,
        "spent": 12800,
        "start_date": "2024-01-10",
        "end_date": "2024-01-20",
        "target_audience": {
            "ageRange": [25, 45],
            "gender": "female",
            "regions": ["一线", "新一线"],
            "interests": ["家居", "美食", "生活"],
            "estimatedReach": 1800000,
            "ageBreakdown": [
                {"range": "18-24", "percent": 18},
                {"range": "25-34", "percent": 38},
                {"range": "35-44", "percent": 30},
                {"range": "45+", "percent": 14},
            ],
            "genderRatio": {"male": 22, "female": 78},
        },
        "products": [_product_public("p005")],
        "metrics": {
            "impressions": 890000,
            "clicks": 53400,
            "ctr": 6.0,
            "conversions": 2670,
            "cvr": 5.0,
            "roi": 3.5,
            "gmv": 44800,
        },
        "agent_results": [
            {
                "agentType": "interest",
                "status": "completed",
                "output": {"segments": 8},
                "confidence": 0.92,
                "executionTime": 1900,
            },
            {
                "agentType": "creative",
                "status": "completed",
                "output": {"creatives": 16},
                "confidence": 0.89,
                "executionTime": 4200,
            },
            {
                "agentType": "product",
                "status": "completed",
                "output": {"selected": 1},
                "confidence": 0.95,
                "executionTime": 800,
            },
            {
                "agentType": "bidding",
                "status": "completed",
                "output": {"avgCpm": 14.3},
                "confidence": 0.82,
                "executionTime": 0,
            },
        ],
    },
]

MOCK_PROMOTE_TASKS = [
    {
        "id": "pt001",
        "status": "completed",
        "current_step": 5,
        "total_steps": 5,
        "steps": [
            {
                "id": 1,
                "name": "商品分析",
                "description": "AI 分析商品特征、卖点与目标人群",
                "status": "completed",
                "result": "识别到 3 个核心卖点",
                "duration": 2300,
            },
            {
                "id": 2,
                "name": "受众定位",
                "description": "推理最佳目标受众画像",
                "status": "completed",
                "result": "锁定 18-35 岁数码爱好者",
                "duration": 1800,
            },
            {
                "id": 3,
                "name": "创意生成",
                "description": "自动生成广告标题与素材",
                "status": "completed",
                "result": "生成 8 组创意方案",
                "duration": 4500,
            },
            {
                "id": 4,
                "name": "出价策略",
                "description": "制定最优出价与预算分配",
                "status": "completed",
                "result": "建议 CPM ¥12, 日预算 ¥2000",
                "duration": 1200,
            },
            {
                "id": 5,
                "name": "投放启动",
                "description": "一键启动广告投放",
                "status": "completed",
                "result": "投放已成功启动",
                "duration": 800,
            },
        ],
        "result": None,
        "created_at": "2024-01-20 09:00:00",
    },
]


def _weight_curve(days: int, phase: float) -> list:
    """确定性波动的每日权重曲线（不用随机数，保证测试可复现）。"""
    return [
        (0.9 + 0.035 * i) * (1 + 0.16 * math.sin(0.9 * i + phase)) for i in range(days)
    ]


def _split(total: int, weights: list) -> list:
    """按权重把整数总量分摊到各日，最后一天吸收舍入误差。"""
    s = sum(weights) or 1.0
    out = [int(round(total * w / s)) for w in weights]
    out[-1] = max(0, int(total) - sum(out[:-1]))
    return out


def _split_float(total: float, weights: list, digits: int = 2) -> list:
    """按权重分摊浮点总量，最后一天吸收舍入误差。"""
    s = sum(weights) or 1.0
    out = [round(total * w / s, digits) for w in weights]
    out[-1] = round(max(0.0, float(total) - sum(out[:-1])), digits)
    return out


def _build_daily_metrics() -> list:
    """把每个投放计划的真实汇总指标拆成逐日指标（曝光/点击/加购/下单/花费/GMV）。"""
    rows = []
    for c in MOCK_CAMPAIGNS:
        start = date.fromisoformat(c["start_date"])
        end = date.fromisoformat(c["end_date"])
        days = (end - start).days + 1
        m = c["metrics"]
        # 各指标使用不同相位的权重曲线，使 CTR / CVR 逐日自然波动
        impressions = _split(m["impressions"], _weight_curve(days, 0.0))
        clicks = _split(m["clicks"], _weight_curve(days, 1.3))
        add_to_cart = _split(int(round(m["clicks"] * 0.2)), _weight_curve(days, 0.6))
        conversions = _split(m["conversions"], _weight_curve(days, 2.6))
        cost = _split_float(float(c["spent"]), _weight_curve(days, 0.4))
        gmv = _split_float(float(m["gmv"]), _weight_curve(days, 2.6))
        for i in range(days):
            d = start + timedelta(days=i)
            rows.append(
                {
                    "id": f"{c['id']}-{d.isoformat()}",
                    "campaign_id": c["id"],
                    "date": d.isoformat(),
                    "impressions": impressions[i],
                    "clicks": clicks[i],
                    "add_to_cart": add_to_cart[i],
                    "conversions": conversions[i],
                    "cost": cost[i],
                    "gmv": gmv[i],
                }
            )
    return rows


# 逐日投放指标：看板的时间序列 / 漏斗 / 环比全部由这里聚合，不再有写死的标量
MOCK_DAILY_METRICS = _build_daily_metrics()


def seed_top_up(db) -> int:
    """对已存在的库补齐后续新增的表与字段（幂等，可重复执行）。

    处理三类升级：日投放指标表、投放计划的受众细分字段、以及新增的评价记录。
    返回本次补入的日指标条数。
    """
    added = 0

    if db.query(DailyMetric).count() == 0:
        for row in MOCK_DAILY_METRICS:
            db.add(DailyMetric(**row))
        added = len(MOCK_DAILY_METRICS)

    for c in MOCK_CAMPAIGNS:
        row = db.get(Campaign, c["id"])
        if row is None:
            continue
        audience = dict(row.target_audience or {})
        changed = False
        for key in ("ageBreakdown", "genderRatio"):
            if key not in audience and key in c["target_audience"]:
                audience[key] = c["target_audience"][key]
                changed = True
        if changed:
            row.target_audience = audience

    existing_reviews = {rid for (rid,) in db.query(Review.id).all()}
    for r in MOCK_REVIEWS:
        if r["id"] not in existing_reviews:
            db.add(Review(**r))

    db.commit()
    return added


def seed_if_empty(db) -> int:
    """空库灌入全量种子；已有数据时仅做幂等补齐。返回灌入的商品数。"""
    if db.query(Product).count() > 0:
        seed_top_up(db)
        return 0

    for p in MOCK_PRODUCTS:
        db.add(Product(**p))
    for r in MOCK_REVIEWS:
        db.add(Review(**r))
    for pa in MOCK_PRICE_ALERTS:
        db.add(PriceAlert(**pa))
    for a in MOCK_AGENTS:
        db.add(Agent(**a))
    for c in MOCK_CAMPAIGNS:
        db.add(Campaign(**c))
    for t in MOCK_PROMOTE_TASKS:
        db.add(PromoteTask(**t))

    db.commit()
    seed_top_up(db)
    return len(MOCK_PRODUCTS)


def run_seed() -> None:
    """独立执行入口：python -m app.seed"""
    db = SessionLocal()
    try:
        count = seed_if_empty(db)
        print("种子数据已灌入。" if count else "数据已存在，跳过灌入。")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
