"""Mock 数据生成 — 订单、物流、退款规则

运行: python scripts/seed_data.py
生成: data/mock_orders.json, data/mock_tracking.json
"""

import json
from pathlib import Path

DATA_DIR = Path("data")
ORDERS_FILE = DATA_DIR / "mock_orders.json"
TRACKING_FILE = DATA_DIR / "mock_tracking.json"

SAMPLE_ORDERS = [
    {
        "order_id": "ORD-2024-001",
        "customer_name": "Maria Garcia",
        "customer_email": "maria.g@example.com",
        "product": "Wireless Bluetooth Earbuds",
        "product_sku": "EB-PRO-BLK",
        "quantity": 1,
        "price": 39.99,
        "currency": "USD",
        "status": "shipped",
        "tracking_number": "SF-1234567890",
        "carrier": "SF Express",
        "shipped_date": "2024-06-10",
        "estimated_delivery": "2024-06-25",
        "delivery_address": "Calle Mayor 12, Madrid, Spain",
    },
    {
        "order_id": "ORD-2024-002",
        "customer_name": "John Smith",
        "customer_email": "john.s@example.com",
        "product": "Running Shoes Size 42",
        "product_sku": "RS-42-BLU",
        "quantity": 1,
        "price": 89.99,
        "currency": "USD",
        "status": "delivered",
        "tracking_number": "SF-1234567891",
        "carrier": "SF Express",
        "shipped_date": "2024-05-20",
        "delivered_date": "2024-06-05",
        "delivery_address": "123 Oak St, New York, USA",
    },
    {
        "order_id": "ORD-2024-003",
        "customer_name": "Yuki Tanaka",
        "customer_email": "yuki.t@example.com",
        "product": "Smart Watch Series 5",
        "product_sku": "SW-5-SLV",
        "quantity": 1,
        "price": 199.99,
        "currency": "USD",
        "status": "processing",
        "tracking_number": "",
        "carrier": "",
        "shipped_date": "",
        "estimated_delivery": "2024-07-05",
        "delivery_address": "Tokyo, Shibuya-ku, Japan",
    },
    {
        "order_id": "ORD-2024-004",
        "customer_name": "Sophie Laurent",
        "customer_email": "sophie.l@example.com",
        "product": "Winter Down Jacket Size M",
        "product_sku": "WJ-M-BLK",
        "quantity": 1,
        "price": 129.99,
        "currency": "USD",
        "status": "delivered",
        "tracking_number": "SF-1234567893",
        "carrier": "SF Express",
        "shipped_date": "2024-05-01",
        "delivered_date": "2024-05-20",
        "delivery_address": "15 Rue de la Paix, Paris, France",
    },
    {
        "order_id": "ORD-2024-005",
        "customer_name": "Carlos Mendes",
        "customer_email": "carlos.m@example.com",
        "product": "Tablet Stand",
        "product_sku": "TS-ALM-BLK",
        "quantity": 2,
        "price": 25.99,
        "currency": "USD",
        "status": "return_in_progress",
        "tracking_number": "SF-1234567894",
        "carrier": "SF Express",
        "shipped_date": "2024-05-15",
        "delivered_date": "2024-05-30",
        "return_reason": "product_damaged",
        "return_status": "waiting_for_receipt",
        "delivery_address": "Av. Paulista 1000, São Paulo, Brazil",
    },
    {
        "order_id": "ORD-2024-006",
        "customer_name": "Li Wei",
        "customer_email": "liwei@example.com",
        "product": "Portable Charger 20000mAh",
        "product_sku": "PC-20K-BLK",
        "quantity": 1,
        "price": 45.99,
        "currency": "USD",
        "status": "cancelled",
        "tracking_number": "",
        "carrier": "",
        "cancelled_date": "2024-06-01",
        "refund_status": "refunded",
        "refund_amount": 45.99,
        "delivery_address": "Beijing, Chaoyang District, China",
    },
]

SAMPLE_TRACKING = {
    "SF-1234567890": [
        {"status": "picked_up", "location": "Shenzhen, China", "time": "2024-06-10 14:30", "description": "包裹已揽收"},
        {"status": "customs_clearance", "location": "Guangzhou, China", "time": "2024-06-11 09:15", "description": "出口海关清关中"},
        {"status": "customs_passed", "location": "Guangzhou, China", "time": "2024-06-13 11:00", "description": "海关放行，已出关"},
        {"status": "in_transit", "location": "In transit to destination", "time": "2024-06-14 22:00", "description": "航班抵达中转港"},
        {"status": "in_transit", "location": "Madrid, Spain", "time": "2024-06-16 08:45", "description": "抵达目的国，清关中"},
    ],
    "SF-1234567891": [
        {"status": "picked_up", "location": "Yiwu, China", "time": "2024-05-20 10:00", "description": "包裹已揽收"},
        {"status": "customs_passed", "location": "Shanghai, China", "time": "2024-05-22 14:20", "description": "海关放行"},
        {"status": "in_transit", "location": "Pacific Ocean", "time": "2024-05-25 06:00", "description": "国际运输中"},
        {"status": "customs_clearance", "location": "New York, USA", "time": "2024-05-28 11:30", "description": "进口海关清关中"},
        {"status": "customs_passed", "location": "New York, USA", "time": "2024-05-30 16:00", "description": "海关放行"},
        {"status": "out_for_delivery", "location": "New York, USA", "time": "2024-06-05 08:00", "description": "快递员派送中"},
        {"status": "delivered", "location": "New York, USA", "time": "2024-06-05 14:30", "description": "已签收"},
    ],
    "SF-1234567893": [
        {"status": "picked_up", "location": "Ningbo, China", "time": "2024-05-01 16:00", "description": "包裹已揽收"},
        {"status": "customs_passed", "location": "Ningbo, China", "time": "2024-05-03 10:00", "description": "海关放行"},
        {"status": "in_transit", "location": "Atlantic Ocean", "time": "2024-05-08 12:00", "description": "国际运输中"},
        {"status": "out_for_delivery", "location": "Paris, France", "time": "2024-05-20 09:00", "description": "快递员派送中"},
        {"status": "delivered", "location": "Paris, France", "time": "2024-05-20 16:45", "description": "已签收"},
    ],
    "SF-1234567894": [
        {"status": "picked_up", "location": "Shenzhen, China", "time": "2024-05-15 11:00", "description": "包裹已揽收"},
        {"status": "customs_passed", "location": "Shenzhen, China", "time": "2024-05-17 09:30", "description": "海关放行"},
        {"status": "in_transit", "location": "In transit", "time": "2024-05-20 14:00", "description": "国际运输中"},
        {"status": "out_for_delivery", "location": "São Paulo, Brazil", "time": "2024-05-30 08:00", "description": "快递员派送中"},
        {"status": "delivered", "location": "São Paulo, Brazil", "time": "2024-05-30 11:20", "description": "已签收"},
    ],
}


def generate_mock_data():
    """生成并写入 Mock 数据文件"""
    DATA_DIR.mkdir(exist_ok=True)

    with open(ORDERS_FILE, "w", encoding="utf-8") as f:
        json.dump(SAMPLE_ORDERS, f, ensure_ascii=False, indent=2)
    print(f"[种子数据] 已生成 {len(SAMPLE_ORDERS)} 条订单 → {ORDERS_FILE}")

    with open(TRACKING_FILE, "w", encoding="utf-8") as f:
        json.dump(SAMPLE_TRACKING, f, ensure_ascii=False, indent=2)
    print(f"[种子数据] 已生成 {len(SAMPLE_TRACKING)} 条物流轨迹 → {TRACKING_FILE}")


if __name__ == "__main__":
    generate_mock_data()
